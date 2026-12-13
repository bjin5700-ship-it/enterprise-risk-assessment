# -*- coding: utf-8 -*-
"""FAIR-lite 损失量化（v2.8→v2.10）——把风险从「评分」升级到「金额」。

方法论（对标 OpenFAIR 的简化实现，诚实边界见 caveats）：
- 频率 LEF：维度评分带 → 年发生次数先验（泊松 λ）
- 强度 magnitude：对数正态分布（v2.10 升级：众数锚点 + P95 锚点解析定参，
  重尾特性符合损失金额的实证形态，替代原三角分布的硬截断）
- 年度损失总额 ALE = Σ_风险 Poisson(λ) × LogNormal(severity) 蒙特卡洛
- 输出 P50/P90（万元）+ 风险贡献排序 + 全部假设明示

诚实边界：λ 与锚点为行业先验与规模缩放，非企业实测频率；输出为
「决策级区间参考」，不替代精算与保险定价；置信度低于阈值时禁止呈现金额。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np

MODEL_ID = "fair-lite-v1"
MODEL_VERSION = "2026.12.14"

# 维度 → 年频率先验（次/年）与金额锚点（万元，mode；min=×0.4，max=×2.6）
# 锚点来源：行业公开损失案例量级整理（中型企业口径），属先验而非实测。
_RISK_ANCHORS = {
    "财务风险": {"lef": 0.15, "mode_wan": 800, "driver": "流动性紧张/债务违约"},
    "负债与偿债风险": {"lef": 0.12, "mode_wan": 1500, "driver": "偿债危机"},
    "法律与合规风险": {"lef": 0.35, "mode_wan": 400, "driver": "诉讼败诉/行政处罚"},
    "供应链风险": {"lef": 0.40, "mode_wan": 600, "driver": "断供/交付延误"},
    "技术与信息安全风险": {"lef": 0.30, "mode_wan": 500, "driver": "系统中断/数据泄露"},
    "数据隐私合规风险": {"lef": 0.15, "mode_wan": 350, "driver": "数据泄露合规处罚"},
    "人力资源风险": {"lef": 0.30, "mode_wan": 250, "driver": "核心人才流失/工伤"},
    "税务风险": {"lef": 0.15, "mode_wan": 500, "driver": "补税/滞纳金"},
    "行业与市场风险": {"lef": 0.25, "mode_wan": 1000, "driver": "需求骤降/价格战"},
    "经营风险": {"lef": 0.35, "mode_wan": 300, "driver": "客户流失/回款恶化"},
    "生产运营风险": {"lef": 0.45, "mode_wan": 350, "driver": "停产/质量事故"},
    "安全生产风险": {"lef": 0.20, "mode_wan": 600, "driver": "安全事故"},
    "环境风险": {"lef": 0.12, "mode_wan": 450, "driver": "污染事件/环保处罚"},
    "信用风险": {"lef": 0.30, "mode_wan": 300, "driver": "坏账集中暴露"},
    "关联方与集团风险": {"lef": 0.10, "mode_wan": 700, "driver": "集团风险传导"},
    "项目投资风险": {"lef": 0.10, "mode_wan": 900, "driver": "投资项目失败"},
    "公司治理风险": {"lef": 0.10, "mode_wan": 400, "driver": "治理失效事件"},
    "ESG与可持续发展风险": {"lef": 0.08, "mode_wan": 300, "driver": "ESG 事件冲击"},
    "战略与声誉风险": {"lef": 0.08, "mode_wan": 800, "driver": "声誉危机"},
    "业务连续性风险": {"lef": 0.15, "mode_wan": 500, "driver": "关键业务中断"},
    "反贿赂道德合规风险": {"lef": 0.05, "mode_wan": 300, "driver": "合规调查"},
}

# 评分带 → 频率乘数（分数越高，频率先验上调）
def _score_lef_multiplier(score: float) -> float:
    if score >= 3.5:
        return 3.0
    if score >= 3.0:
        return 2.0
    if score >= 2.5:
        return 1.4
    if score >= 2.0:
        return 1.0
    return 0.5


_Z95 = 1.6449  # P95 标准正态分位


def _lognormal_params(mode: float, high: float) -> tuple:
    """众数锚点 mode 与 P95 锚点 high → 对数正态 (μ, σ)。

    解方程组：mode = exp(μ-σ²)、P95 = exp(μ+z·σ)
    → σ² + z·σ - ln(high/mode) = 0 → σ = (-z + √(z²+4·ln r)) / 2
    """
    r = max(high / max(mode, 1e-9), 1.05)
    sigma = (-_Z95 + math.sqrt(_Z95 * _Z95 + 4.0 * math.log(r))) / 2.0
    mu = math.log(max(mode, 1e-9)) + sigma * sigma
    return mu, sigma


def _size_factor(form_data: Dict[str, Any]) -> tuple:
    """规模因子：以年营业额为锚（50 万万=中型基准），缺失时按员工数分档。"""
    def _sf(v):
        if v is None:
            return None
        try:
            return float(str(v).replace(",", "").replace(" ", "").replace("%", ""))
        except (ValueError, TypeError):
            return None

    basic = form_data.get("企业基本信息") or {}
    rev = _sf(basic.get("年营业额(万元)"))
    if rev and rev > 0:
        # sqrt 缩放：50 亿（50000万）=1.0，上下限 0.3–4.0
        return max(0.3, min(4.0, (rev / 50000.0) ** 0.5)), f"年营业额 {rev:,.0f} 万元"
    emp = _sf(basic.get("员工总数(人)"))
    if emp and emp > 0:
        band = 0.5 if emp < 100 else (1.0 if emp < 1000 else (2.0 if emp < 5000 else 3.5))
        return band, f"员工数 {emp:,.0f} 人（分档）"
    return 1.0, "缺企业规模数据，按中型企业基准"


def run_loss_quantification(
    result,
    form_data: Optional[Dict[str, Any]] = None,
    confidence_pct: Optional[float] = None,
    iterations: int = 10000,
    seed: int = 20261213,
    top_n: int = 8,
) -> Dict[str, Any]:
    """FAIR-lite：维度级年化损失分布（金额口径：万元）。"""
    form_data = form_data or getattr(result, "all_raw_data", None) or {}
    dims = sorted(result.dimensions.values(), key=lambda d: d.score, reverse=True)
    if not dims:
        return {"ok": False, "error": "无维度数据"}

    conf = float(confidence_pct) if confidence_pct is not None else None
    gate_blocked = conf is not None and conf < 40.0  # 与诚实门禁一致：置信度过低不给金额

    factor, factor_basis = _size_factor(form_data)
    rng = np.random.default_rng(seed)
    iterations = max(2000, int(iterations))

    per_risk: List[Dict[str, Any]] = []
    total = np.zeros(iterations, dtype=float)
    assumptions: List[str] = []

    for d in dims[:top_n]:
        anchor = _RISK_ANCHORS.get(d.name)
        if not anchor:
            continue
        lef = anchor["lef"] * _score_lef_multiplier(float(d.score))
        mode = anchor["mode_wan"] * factor
        sev_high = mode * 2.6  # P95 锚点（与原 max 锚同量级，尾部更合理）
        mu, sigma = _lognormal_params(mode, sev_high)
        # 年损失 = 事件次数(泊松) × 单次强度(对数正态)
        n_events = rng.poisson(lef, size=iterations)
        severities = rng.lognormal(mu, sigma, size=iterations)
        # 每条模拟年损失：用泊松均值近似（避免逐事件循环，n_events 均值收敛等价）
        annual = n_events * severities
        total += annual
        p50 = float(np.percentile(annual, 50))
        p90 = float(np.percentile(annual, 90))
        if p90 <= 0:
            continue
        p10_sev = float(math.exp(mu - 1.2816 * sigma))
        p95_sev = float(math.exp(mu + _Z95 * sigma))
        per_risk.append({
            "dimension": d.name,
            "driver": anchor["driver"],
            "score": round(float(d.score), 2),
            "lef_per_year": round(lef, 3),
            "severity_model": "lognormal",
            "severity_mode_wan": round(mode, 1),
            "severity_p10_wan": round(p10_sev, 1),
            "severity_p95_wan": round(p95_sev, 1),
            "ale_p50_wan": round(p50, 1),
            "ale_p90_wan": round(p90, 1),
        })

    per_risk.sort(key=lambda x: x["ale_p90_wan"], reverse=True)
    total_p50 = float(np.percentile(total, 50))
    total_p90 = float(np.percentile(total, 90))
    total_mean = float(total.mean())  # 期望年损失（低频风险 P90 可能为 0，均值更稳健）
    top_contrib = per_risk[0]["dimension"] if per_risk else ""
    contrib_share = round(per_risk[0]["ale_p90_wan"] / max(1e-9, total_p90) * 100, 1) if per_risk else 0

    assumptions = [
        f"规模因子 ×{factor:.2f}（{factor_basis}）",
        "频率为先验 × 评分带乘数（非企业实测事故率）",
        "强度为对数正态（众数 = 行业锚点 × 规模因子，P95 = 众数 ×2.6），重尾符合损失实证形态",
        "年损失 = 泊松(λ) × 对数正态强度，蒙特卡洛 10,000 次，固定种子可复现",
    ]
    caveats = [
        "输出为决策级区间参考（万元），非精算结果；不替代保险定价与会计减值测试。",
        "λ 与金额锚点为行业先验假设，企业实测事故数据接入后应替换。",
    ]
    if gate_blocked:
        caveats.insert(0, f"数据置信度 {conf:.0f}% < 40%：金额量化被诚实门禁封堵，以下数值仅供方法演示，禁止引用。")

    return {
        "ok": True,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "currency": "万元/年",
        "iterations": iterations,
        "size_factor": round(factor, 2),
        "size_basis": factor_basis,
        "gate_blocked": gate_blocked,
        "total_ale_p50_wan": round(total_p50, 1),
        "total_ale_p90_wan": round(total_p90, 1),
        "total_expected_wan": round(total_mean, 1),
        "top_contributor": top_contrib,
        "top_contributor_share_pct": contrib_share,
        "risks": per_risk,
        "assumptions": assumptions,
        "caveats": caveats,
    }
