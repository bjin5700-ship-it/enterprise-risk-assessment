# -*- coding: utf-8 -*-
"""证据似然比 + 真贝叶斯更新（v2.10）——把外部证据从「参考文案」升级到「概率推断」。

方法论（odds-form Bayes，假设明示）：
- 证据流 i（在审诉讼 k1 / 失信被执行 k2 / 行政处罚 k3）为泊松计数
- 两个世界假设：H-（典型企业，λ_lo）vs H+（法律合规风险抬升企业，λ_hi）
- 似然比 LR_i = P(k_i|H+)/P(k_i|H-) = (λ_hi/λ_lo)^k · exp(λ_lo-λ_hi)（如实报告，不裁剪）
- 流间条件独立（naive Bayes）：LR_total = ∏ LR_i
- 稳健性：总对数几率漂移 ln(LR_total) 封顶 ±LOG_ODDS_CAP=8（恰对应 1–5 全量程），
  防止海量琐碎诉讼或三流全零把后验打到饱和失真
- 先验：规则引擎维度分 s → logistic 映射 p_prior = σ((s-2.5)/T)，T=0.55 温度
- 更新：posterior_odds = prior_odds × LR_total；后验参考分 s' = 2.5 + T·logit(p')
- 【铁律】输出仅为「参考分」，does_not_score=true；写入表单必须人工勾选确认，
  引擎分数只在用户重新评估时按表单重算，本模块永远不改写历史/引擎分。

诚实边界：
- λ_lo/λ_hi 为行业先验（公开监管处罚/诉讼率量级整理），非企业实测；回测校准接入后应迭代
- 条件独立假设在诉讼与处罚高度相关时会高估联合证据强度——输出中明示
- 未查证（None）与确认零命中（0）严格区分：空结果不得当利好证据
"""
from __future__ import annotations

from math import comb, exp, log
from typing import Any, Dict, List, Optional

MODEL_ID = "evidence-lr-v1"
MODEL_VERSION = "2026.12.14"

# 温度 T：分数 → 概率的映射尺度。0.55 表示 1 分约等于 logit 上 ±1.8。
TEMPERATURE = 0.55
# 总对数几率漂移封顶：ln(LR_total) ∈ [-CAP, +CAP]，CAP=8 ≈ 1–5 分全量程
LOG_ODDS_CAP = 8.0
# 单年证据窗口（与查询返回的「近三年」口径对齐时由调用方折算，默认按 1 年率）
LAMBDA_TABLE: Dict[str, Dict[str, float]] = {
    #        λ_lo（典型企业/年）  λ_hi（抬升企业/年）
    "lawsuit":    {"lo": 2.0, "hi": 9.0},
    "dishonest":  {"lo": 0.04, "hi": 1.2},
    "penalty":    {"lo": 0.18, "hi": 1.6},
}
STREAM_LABEL = {"lawsuit": "在审诉讼", "dishonest": "失信被执行", "penalty": "行政处罚"}

# 行业乘数：高诉讼/强监管行业证据的判别力上调（λ 同乘，LR 由比值决定但计数分布变）
_INDUSTRY_MULT = {
    "金融": 1.6, "建筑": 1.5, "医药": 1.4, "房地产": 1.5, "能源": 1.3,
    "制造": 1.2, "化工": 1.3, "互联网": 1.2, "零售": 1.0, "农业": 0.8,
}
DEFAULT_INDUSTRY_MULT = 1.0


def _poisson_lr(k: int, lam_lo: float, lam_hi: float) -> float:
    """LR = Poisson(k; λ_hi) / Poisson(k; λ_lo)，对数空间计算防溢出。"""
    k = max(0, int(k))
    if lam_lo <= 0 or lam_hi <= 0:
        return 1.0
    log_lr = k * log(lam_hi / lam_lo) + (lam_lo - lam_hi)
    return exp(min(log_lr, 700.0))


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = exp(-x)
        return 1.0 / (1.0 + z)
    z = exp(x)
    return z / (1.0 + z)


def score_to_prior_prob(score: float) -> float:
    """引擎分（1-5）→「法律合规风险抬升」先验概率（logistic，T=0.55）。"""
    return _sigmoid((float(score) - 2.5) / TEMPERATURE)


def prob_to_score(p: float) -> float:
    """后验概率 → 参考分（映射的逆，截断 1-5）。"""
    p = min(max(p, 1e-6), 1 - 1e-6)
    return min(5.0, max(1.0, 2.5 + TEMPERATURE * log(p / (1 - p))))


def compute_evidence_posterior(
    counts: Dict[str, Any],
    prior_score: float,
    industry: str = "",
    window_years: float = 1.0,
) -> Dict[str, Any]:
    """把外部证据计数经似然比更新为先验分之后的后验参考分。

    counts: {"lawsuit": k, "dishonest": k, "penalty": k}
      - 值为 None / 缺失 = 「未查证」→ LR=1（不参与更新）；
        「查不到」与「确认为零」是两回事，配额耗尽的空结果不得当利好证据
      - 值为数字 = 「已确认计数」→ 泊松似然比（0 也是合法证据：确认零命中）
    prior_score: 规则引擎该维度现分（1-5）
    返回：逐流 LR、总 LR、先验/后验概率与参考分、假设与免责声明。
    """
    mult = _INDUSTRY_MULT.get(str(industry).strip(), DEFAULT_INDUSTRY_MULT)
    w = max(0.1, float(window_years or 1.0))

    streams: List[Dict[str, Any]] = []
    total_log_lr = 0.0
    for key, lam in LAMBDA_TABLE.items():
        raw = counts.get(key)
        observed = raw is not None and raw != ""
        k = 0
        if observed:
            try:
                k = int(float(raw))
            except (TypeError, ValueError):
                observed = False
        if observed:
            lr = _poisson_lr(k, lam["lo"] * mult * w, lam["hi"] * mult * w)
            total_log_lr += log(max(lr, 1e-300)) if lr > 0 else -700.0
        else:
            lr = 1.0
        streams.append({
            "stream": key,
            "label": STREAM_LABEL[key],
            "count": k if observed else None,
            "observed": observed,
            "lambda_typical": round(lam["lo"] * mult * w, 3),
            "lambda_elevated": round(lam["hi"] * mult * w, 3),
            "likelihood_ratio": round(lr, 3),
        })

    # 总漂移封顶（稳健性）：单流如实，聚合后限幅
    log_lr_capped = min(max(total_log_lr, -LOG_ODDS_CAP), LOG_ODDS_CAP)
    cap_applied = abs(log_lr_capped - total_log_lr) > 1e-9
    total_lr = exp(log_lr_capped)

    p_prior = score_to_prior_prob(prior_score)
    prior_odds = p_prior / max(1e-9, 1 - p_prior)
    posterior_odds = prior_odds * total_lr
    p_post = posterior_odds / (1 + posterior_odds)
    ref_score = prob_to_score(p_post)

    shift = ref_score - float(prior_score)
    if total_lr > 1.5:
        direction = "证据抬升"
    elif total_lr < 1 / 1.5:
        direction = "证据缓和"
    else:
        direction = "证据大体中性"

    return {
        "ok": True,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "target_dimension": "法律与合规风险",
        "industry_multiplier": mult,
        "prior_score": round(float(prior_score), 2),
        "prior_prob_elevated": round(p_prior, 4),
        "streams": streams,
        "total_likelihood_ratio": round(total_lr, 3),
        "log_odds_cap_applied": cap_applied,
        "log_odds_cap": LOG_ODDS_CAP,
        "posterior_prob_elevated": round(p_post, 4),
        "reference_score": round(ref_score, 2),
        "score_shift": round(shift, 2),
        "direction": direction,
        # —— 铁律：外部证据不得直接改写引擎分数 ——
        "does_not_score": True,
        "requires_human_confirm": True,
        "reference_only": "本结果为概率推断参考分，须人工勾选确认并写入表单后重新评估才生效",
        "assumptions": [
            "各证据流为泊松计数；流间按条件独立合并（naive Bayes）",
            f"行业乘数 ×{mult}（{industry or '全国默认'}）；证据窗口 {w:g} 年",
            f"先验映射：logistic((s-2.5)/{TEMPERATURE})；总对数几率漂移封顶 ±{LOG_ODDS_CAP:g}",
            "None=未查证（LR=1，不参与更新）；0=确认为零命中（合法利好证据）",
        ],
        "caveats": [
            "λ_lo/λ_hi 为行业先验假设，回测校准（/api/backtest/metrics）上线后应迭代",
            "诉讼与行政处罚真实相关，独立性假设会高估联合证据强度",
        ],
    }


def summarize_external_evidence(
    evidence: List[Dict[str, Any]],
    prior_score: float,
    industry: str = "",
    window_years: float = 1.0,
) -> Dict[str, Any]:
    """便捷入口：直接吃 /api/external-risk 的 evidence 列表。

    仅在查询成功（无 provider error）后调用：缺类别的空结果按「确认零命中」
    计（值为 0）；未查证场景请直接用 compute_evidence_posterior 传 None。
    """
    counts = {"lawsuit": 0, "dishonest": 0, "penalty": 0}
    for item in evidence or []:
        cat = str((item or {}).get("category") or "").lower()
        if cat in counts:
            counts[cat] += 1
    return compute_evidence_posterior(counts, prior_score, industry, window_years)


def flat_priors_sanity() -> Dict[str, Any]:
    """自检：未查证（None）时后验应等于先验（LR=1）。"""
    out = compute_evidence_posterior({"lawsuit": None, "dishonest": None, "penalty": None}, 2.5)
    return {"lr_is_one": abs(out["total_likelihood_ratio"] - 1.0) < 1e-9,
            "ref_equals_prior": abs(out["reference_score"] - 2.5) < 0.05}
