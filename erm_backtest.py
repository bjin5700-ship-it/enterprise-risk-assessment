# -*- coding: utf-8 -*-
"""回测框架（v2.10）——让评估模型第一次接受「事后检验」。

方法论：
- 结果登记（outcome registry）：企业真实风险事件（事故/处罚/违约/重大损失…）
  人工登记落盘 outcomes.json（原子写；量少事件用 JSON，不动 PG 主存）
- 判别力：AUC（tie-aware Mann-Whitney）——高分企业是否真的更常出事
- 校准：Brier / log-loss / 分数带校准表（预测概率 vs 实际发生率）/ ECE
- 匹配规则：评估日 ≤ 事件日 ≤ 评估日 + 观察窗（默认 365 天），按企业名精确匹配
- 概率映射：p = σ((score-2.5)/0.7)，v1 占位校准——回测的意义就是校准它自己

诚实边界：
- 样本 < 30 时判定「样本不足」，指标仅供参考，不得用于对外宣传
- 未登记坏结果（null 不等于「没出事」）——只统计有结果登记的评估
- 企业名精确匹配：名称变更会漏配，属已知限制
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

MODEL_ID = "backtest-v1"
MODEL_VERSION = "2026.12.14"

# 综合分 → 事件概率映射（v1 占位校准；温度 0.7）
PROB_TEMPERATURE = 0.7
SCORE_BINS = [(1.0, 2.0), (2.0, 2.5), (2.5, 3.0), (3.0, 3.5), (3.5, 5.01)]
MIN_SAMPLE = 30


def outcomes_path(data_root: str) -> str:
    return os.path.join(data_root, "outcomes.json")


def _load_outcomes(path: str) -> List[dict]:
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _save_outcomes(path: str, rows: List[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def record_outcome(data_root: str, payload: Dict[str, Any], actor: str = "") -> Dict[str, Any]:
    """登记一次真实风险事件结果。occurred=False 表示「评估后观察期内未出事」——同样宝贵。"""
    company = str(payload.get("company_name") or "").strip()
    if not company:
        raise ValueError("company_name 必填")
    occurred_raw = payload.get("occurred")
    if occurred_raw is None:
        raise ValueError("occurred 必填（true=出事 / false=未出事）")
    occurred = bool(occurred_raw)

    occurred_at = str(payload.get("occurred_at") or "").strip()
    if occurred and not occurred_at:
        raise ValueError("occurred=true 时 occurred_at 必填")

    loss_wan = payload.get("loss_wan")
    try:
        loss_wan = float(loss_wan) if loss_wan not in (None, "") else None
    except (TypeError, ValueError):
        loss_wan = None

    path = outcomes_path(data_root)
    rows = _load_outcomes(path)
    entry = {
        "id": "oc-" + os.urandom(8).hex(),
        "company_name": company,
        "record_id": str(payload.get("record_id") or "").strip(),
        "occurred": occurred,
        "category": str(payload.get("category") or "general").strip(),
        "loss_wan": loss_wan,
        "occurred_at": occurred_at,
        "note": str(payload.get("note") or "").strip()[:300],
        "created_by": actor,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    rows.append(entry)
    _save_outcomes(path, rows)
    return entry


def list_outcomes(data_root: str) -> List[dict]:
    return _load_outcomes(outcomes_path(data_root))


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def score_to_prob(score: float) -> float:
    return _sigmoid((float(score) - 2.5) / PROB_TEMPERATURE)


def _parse_iso(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        s = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _auc(pairs: List[tuple]) -> Optional[float]:
    """tie-aware AUC（Mann-Whitney U / 秩和法）。正负类齐全才返回数值。"""
    pos = [p for y, p in pairs if y == 1]
    neg = [p for y, p in pairs if y == 0]
    if not pos or not neg:
        return None
    concordant = 0.0
    for pp in pos:
        for pn in neg:
            if pp > pn:
                concordant += 1.0
            elif pp == pn:
                concordant += 0.5
    return concordant / (len(pos) * len(neg))


def compute_backtest_metrics(
    history: List[dict],
    outcomes: List[dict],
    horizon_days: int = 365,
    data_root: str = "",
) -> Dict[str, Any]:
    """历史评估 × 真实结果 → 判别与校准指标。"""
    # 事件索引：企业名 → [(occurred_at_dt, loss)]
    events: Dict[str, List[datetime]] = {}
    for o in outcomes:
        if not o.get("occurred"):
            continue
        dt = _parse_iso(o.get("occurred_at"))
        name = str(o.get("company_name") or "").strip()
        if dt and name:
            events.setdefault(name, []).append(dt)

    pairs: List[tuple] = []  # (y, p_pred)
    used: List[dict] = []
    unmatched_no_outcome = 0
    for rec in history:
        company = str(rec.get("company_name") or "").strip()
        score = rec.get("overall_score")
        assessed = _parse_iso(rec.get("assessed_at"))
        if not company or score is None or assessed is None:
            continue
        try:
            score = float(score)
        except (TypeError, ValueError):
            continue
        obs = events.get(company, [])
        if not obs:
            # 只有明示「未出事」登记（occurred=false 且评估后）才计 y=0
            y = None
            for o in outcomes:
                if str(o.get("company_name") or "").strip() == company and not o.get("occurred"):
                    odt = _parse_iso(o.get("created_at")) or _parse_iso(o.get("occurred_at"))
                    if odt and odt >= assessed:
                        y = 0
                        break
            if y is None:
                unmatched_no_outcome += 1
                continue
        else:
            horizon_end = assessed + timedelta(days=horizon_days)
            y = 1 if any(assessed <= e <= horizon_end for e in obs) else 0
        p = score_to_prob(score)
        pairs.append((y, p))
        used.append({"record_id": rec.get("id"), "company": company,
                     "score": round(score, 2), "p_pred": round(p, 4), "y": y})

    n = len(pairs)
    auc = _auc(pairs)
    brier = sum((p - y) ** 2 for y, p in pairs) / n if n else None
    eps = 1e-9
    logloss = (sum(-(y * math.log(max(p, eps)) + (1 - y) * math.log(max(1 - p, eps)))
                   for y, p in pairs) / n) if n else None

    calib_rows = []
    ece = 0.0
    if n:
        for lo, hi in SCORE_BINS:
            sub = [(y, p) for y, p in pairs if lo <= p < hi]
            if not sub:
                calib_rows.append({"band": f"{lo:g}–{hi:g}", "n": 0})
                continue
            mean_p = sum(p for _, p in sub) / len(sub)
            obs_rate = sum(y for y, _ in sub) / len(sub)
            ece += len(sub) / n * abs(mean_p - obs_rate)
            calib_rows.append({"band": f"{lo:g}–{hi:g}", "n": len(sub),
                               "mean_pred_prob": round(mean_p, 3),
                               "observed_rate": round(obs_rate, 3)})

    sufficient = n >= MIN_SAMPLE
    verdict = ("样本充足，指标可参考" if sufficient and auc is not None and auc >= 0.65
               else "样本充足但判别力偏弱（AUC<0.65），需复盘权重与先验" if sufficient
               else f"样本不足（{n}<{MIN_SAMPLE}），指标仅供参考，不得对外引用")

    result = {
        "ok": True,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "n_assessments_used": n,
        "n_outcomes_registered": sum(1 for o in outcomes if o.get("occurred")),
        "n_assessments_unmatched": unmatched_no_outcome,
        "horizon_days": horizon_days,
        "prob_mapping": f"σ((score-2.5)/{PROB_TEMPERATURE})，v1 占位校准",
        "auc": round(auc, 3) if auc is not None else None,
        "brier": round(brier, 4) if brier is not None else None,
        "log_loss": round(logloss, 4) if logloss is not None else None,
        "ece": round(ece, 4) if n else None,
        "calibration_table": calib_rows,
        "min_sample_required": MIN_SAMPLE,
        "verdict": verdict,
        "caveats": [
            "只统计有结果登记的评估：未登记 ≠ 没出事，选择偏差需注意",
            "企业名精确匹配，名称变更会漏配",
            "概率映射为 v1 占位，样本充足后应改用分段/isotonic 校准",
        ],
    }
    if data_root:
        try:
            path = os.path.join(data_root, "backtest_latest.json")
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
        except OSError:
            pass
    return result
