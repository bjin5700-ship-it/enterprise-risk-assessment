# -*- coding: utf-8 -*-
"""因子化相关矩阵（v2.11）——把维度相关从「启发式打分」升级到「因子模型」。

方法论（行业标准的因子模型做法）：
- 六个隐因子：credit 信用与偿债 / liquidity 流动性与现金流 / operations 运营与交付 /
  compliance 合规与法律 / market 市场与行业 / people 人员与治理
- 每个维度对各因子有载荷 l_ik（主因子 + 次因子，手工标定并明示）
- 因子间相关矩阵 FACTOR_CORR（先验标定，对角=1，PSD 在测试中校验）
- 维度相关：ρ_ij = (l_iᵀ Σ l_j) / √((l_iᵀ Σ l_i)(l_jᵀ Σ l_j))
  ——即「ρ-度量下的余弦」，自相关恒为 1，取值天然 ≤1
- 载荷未覆盖的维度对回退启发式（评分邻近+文本共现+行业先验），逐格标注来源

诚实边界：
- 载荷与因子相关均为专家先验标定，非统计估计；回测积累后应做因子载荷拟合
- 因子模型只描述「共同运动」的合理上界，不构成因果传导（传导见集团图谱/报表传导）
"""
from __future__ import annotations

import math
from typing import Dict, List, Tuple

MODEL_ID = "factor-corr-v1"
MODEL_VERSION = "2026.12.14"

FACTORS = ("credit", "liquidity", "operations", "compliance", "market", "people")
FACTOR_LABEL = {
    "credit": "信用与偿债",
    "liquidity": "流动性与现金流",
    "operations": "运营与交付",
    "compliance": "合规与法律",
    "market": "市场与行业",
    "people": "人员与治理",
}

# 因子相关先验（上三角；对角=1；对称展开）
FACTOR_CORR_UPPER: List[Tuple[str, str, float]] = [
    ("credit", "liquidity", 0.70),
    ("credit", "operations", 0.25),
    ("credit", "compliance", 0.30),
    ("credit", "market", 0.35),
    ("credit", "people", 0.15),
    ("liquidity", "operations", 0.35),
    ("liquidity", "compliance", 0.20),
    ("liquidity", "market", 0.40),
    ("liquidity", "people", 0.15),
    ("operations", "compliance", 0.20),
    ("operations", "market", 0.45),
    ("operations", "people", 0.30),
    ("compliance", "market", 0.25),
    ("compliance", "people", 0.35),
    ("market", "people", 0.20),
]

# 维度 → 因子载荷（主因子为主，次因子 ≤0.5；未列维度走启发式回退）
DIM_LOADINGS: Dict[str, Dict[str, float]] = {
    "财务风险": {"credit": 0.8, "liquidity": 0.7},
    "负债与偿债风险": {"credit": 0.9, "liquidity": 0.5},
    "信用风险": {"credit": 0.9, "market": 0.3},
    "法律与合规风险": {"compliance": 0.9, "credit": 0.2},
    "税务风险": {"compliance": 0.8, "credit": 0.3},
    "反贿赂道德合规风险": {"compliance": 0.85, "people": 0.4},
    "数据隐私合规风险": {"compliance": 0.8, "operations": 0.3},
    "供应链风险": {"operations": 0.9, "market": 0.3},
    "生产运营风险": {"operations": 0.85, "people": 0.3},
    "安全生产风险": {"operations": 0.6, "compliance": 0.4, "people": 0.4},
    "业务连续性风险": {"operations": 0.7, "liquidity": 0.3},
    "技术与信息安全风险": {"operations": 0.6, "compliance": 0.3},
    "环境风险": {"compliance": 0.6, "operations": 0.4},
    "人力资源风险": {"people": 0.9},
    "公司治理风险": {"people": 0.7, "compliance": 0.4},
    "关联方与集团风险": {"credit": 0.5, "compliance": 0.3, "people": 0.3},
    "行业与市场风险": {"market": 0.9},
    "经营风险": {"market": 0.6, "liquidity": 0.5, "operations": 0.4},
    "战略与声誉风险": {"market": 0.6, "people": 0.4},
    "ESG与可持续发展风险": {"compliance": 0.5, "market": 0.4, "people": 0.3},
    "项目投资风险": {"liquidity": 0.5, "market": 0.5},
}

_CORR_CACHE = None


def factor_correlation_matrix() -> Dict[str, Dict[str, float]]:
    """展开对称因子相关矩阵（缓存）。"""
    global _CORR_CACHE
    if _CORR_CACHE is not None:
        return _CORR_CACHE
    m = {a: {b: 1.0 for b in FACTORS} for a in FACTORS}
    for a, b, v in FACTOR_CORR_UPPER:
        m[a][b] = v
        m[b][a] = v
    _CORR_CACHE = m
    return m


def _quad(l: Dict[str, float], sigma: Dict[str, Dict[str, float]]) -> float:
    """lᵀ Σ l（载荷向量在 ρ 度量下的二次型）。"""
    s = 0.0
    for fa in FACTORS:
        for fb in FACTORS:
            la, lb = l.get(fa, 0.0), l.get(fb, 0.0)
            if la and lb:
                s += la * sigma[fa][fb] * lb
    return max(s, 1e-9)


def factor_pair_correlation(name_a: str, name_b: str) -> float:
    """ρ_ij = (l_iᵀ Σ l_j) / √((l_iᵀ Σ l_i)(l_jᵀ Σ l_j))，截断 [0.05, 0.98]。"""
    sigma = factor_correlation_matrix()
    la, lb = DIM_LOADINGS.get(name_a), DIM_LOADINGS.get(name_b)
    if not la or not lb:
        return 0.0
    if name_a == name_b:
        return 1.0
    cross = _bilinear(la, lb, sigma)
    denom = math.sqrt(_quad(la, sigma) * _quad(lb, sigma))
    rho = cross / max(denom, 1e-9)
    return round(min(0.98, max(0.05, rho)), 2)


def _bilinear(la: Dict[str, float], lb: Dict[str, float], sigma) -> float:
    s = 0.0
    for fa in FACTORS:
        x = la.get(fa, 0.0)
        if not x:
            continue
        for fb in FACTORS:
            y = lb.get(fb, 0.0)
            if y:
                s += x * sigma[fa][fb] * y
    return s


def model_info() -> dict:
    return {
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "factors": [{"key": f, "label": FACTOR_LABEL[f]} for f in FACTORS],
        "factor_corr": {f: {FACTOR_LABEL[b]: v for b, v in row.items()}
                        for f, row in factor_correlation_matrix().items()},
        "covered_dimensions": sorted(DIM_LOADINGS.keys()),
        "methodology": "六隐因子载荷双线性型（ρ-度量余弦归一）；未覆盖维度回退启发式",
        "caveats": [
            "载荷与因子相关为专家先验标定，非统计估计；回测积累后应做载荷拟合",
            "因子相关描述共同运动上界，不构成因果传导",
        ],
    }
