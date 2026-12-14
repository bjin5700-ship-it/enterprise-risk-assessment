# -*- coding: utf-8 -*-
"""v2.11 回归：因子化相关矩阵 · 资产负债表传导 · 相关矩阵集成。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))


# ---------- 因子模型 ----------

def test_factor_corr_matrix_is_valid_psd():
    """因子相关矩阵：对角=1、对称、半正定（特征值 ≥ -1e-9）。"""
    import numpy as np
    from erm_factor_model import FACTORS, factor_correlation_matrix

    m = factor_correlation_matrix()
    for a in FACTORS:
        assert abs(m[a][a] - 1.0) < 1e-12
        for b in FACTORS:
            assert abs(m[a][b] - m[b][a]) < 1e-12
    arr = np.array([[m[a][b] for b in FACTORS] for a in FACTORS])
    eig = np.linalg.eigvalsh(arr)
    assert float(eig.min()) >= -1e-9, f"非半正定：min eig={eig.min()}"


def test_factor_pair_correlation_properties():
    from erm_factor_model import DIM_LOADINGS, factor_pair_correlation

    # 自相关恒 1；对称；取值在 (0, 1]
    assert factor_pair_correlation("财务风险", "财务风险") == 1.0
    ab = factor_pair_correlation("财务风险", "负债与偿债风险")
    ba = factor_pair_correlation("负债与偿债风险", "财务风险")
    assert ab == ba and 0.0 < ab <= 1.0
    # 同因子主导的维度对应高相关：财务-负债（同 credit 主导）> 财务-法律
    fin_debt = factor_pair_correlation("财务风险", "负债与偿债风险")
    fin_legal = factor_pair_correlation("财务风险", "法律与合规风险")
    assert fin_debt > fin_legal
    # 未覆盖维度返回 0（调用方回退启发式）
    assert factor_pair_correlation("不存在的维度", "财务风险") == 0.0
    # 覆盖面：核心 21 维度全部在载荷表
    for d in ("财务风险", "供应链风险", "法律与合规风险", "行业与市场风险", "人力资源风险"):
        assert d in DIM_LOADINGS


# ---------- 相关矩阵集成 ----------

def test_correlation_matrix_uses_factor_model_with_fallback():
    from risk_correlation import build_correlation_matrix
    from risk_engine import RiskDimension, RiskLevel

    class R:
        dimensions = {
            "财务风险": RiskDimension("财务风险", weight=18, score=3.2, level=RiskLevel.HIGH,
                                      findings=[], key_risks=[], raw_data={}),
            "负债与偿债风险": RiskDimension("负债与偿债风险", weight=12, score=2.8, level=RiskLevel.MEDIUM,
                                              findings=[], key_risks=[], raw_data={}),
            "法律与合规风险": RiskDimension("法律与合规风险", weight=10, score=2.4, level=RiskLevel.MEDIUM,
                                              findings=[], key_risks=[], raw_data={}),
            "神秘自定义维度": RiskDimension("神秘自定义维度", weight=5, score=2.0, level=RiskLevel.MEDIUM,
                                              findings=[], key_risks=[], raw_data={}),
        }

    out = build_correlation_matrix(R())
    assert out["matrix"] and len(out["matrix"]) == 4
    assert len(out["matrix"][0]) == 4
    # 因子格与启发式格逐格标注来源
    assert out["sources"][0][1] == "factor"      # 财务 × 负债
    assert out["sources"][0][3] == "heuristic"   # 财务 × 自定义维度（未覆盖）
    assert "因子模型" in out["methodology"] and "启发式回退" in out["methodology"]
    # 因子格数值与直接调用一致
    from erm_factor_model import factor_pair_correlation
    assert out["matrix"][0][1] == factor_pair_correlation("财务风险", "负债与偿债风险")


# ---------- 资产负债表传导 ----------

def _fin_form(**overrides):
    lines = {
        "资产总额": 50000, "负债总额": 30000, "所有者权益": 20000,
        "流动资产": 20000, "流动负债": 15000, "货币资金": 6000,
        "营业收入": 60000, "净利润": 3000,
    }
    lines.update(overrides)
    return {"财务数据": lines}


def test_financial_impact_full_chain():
    from erm_financial_impact import run_financial_impact

    out = run_financial_impact(_fin_form(), loss_wan=2000, loss_basis="FAIR P90 测试")
    assert out["ok"] is True
    assert out["does_not_score"] is True and out["requires_human_confirm"] is True
    assert len(out["transmission_chain"]) == 5
    # 税后冲击：净利润 3000 - 2000*0.75 = 1500 → 净利率 5.0% → 2.5%
    ratios = {r["ratio"]: r for r in out["ratio_table"]}
    assert abs(ratios["净利率(%)"]["before"] - 5.0) < 0.01
    assert abs(ratios["净利率(%)"]["after"] - 2.5) < 0.01
    assert ratios["净利率(%)"]["worse"] is True
    # 资产负债率上升：30000/48000 → 62.5%
    assert ratios["资产负债率(%)"]["after"] > ratios["资产负债率(%)"]["before"]
    assert ratios["资产负债率(%)"]["worse"] is True
    # 维度参考漂移非空且只含恶化方向
    shifts = out["dimension_reference_shifts"]
    assert shifts and all(v > 0 for v in shifts.values())
    assert "负债与偿债风险" in shifts


def test_financial_impact_monotonic_in_loss():
    from erm_financial_impact import run_financial_impact

    small = run_financial_impact(_fin_form(), loss_wan=200)["dimension_reference_shifts"]
    big = run_financial_impact(_fin_form(), loss_wan=8000)["dimension_reference_shifts"]
    for dim in ("负债与偿债风险", "财务风险"):
        assert dim in small and dim in big
        assert big[dim] >= small[dim] > 0


def test_financial_impact_missing_balance_sheet_rejects():
    from erm_financial_impact import run_financial_impact

    out = run_financial_impact({"财务数据": {"营业收入": 100}}, loss_wan=100)
    assert out["ok"] is False
    assert "资产总额" in (out.get("data_gaps") or [])
    assert out["does_not_score"] is True

    out2 = run_financial_impact(_fin_form(), loss_wan=None)
    assert out2["ok"] is False and "冲击金额" in out2["error"]


def test_financial_impact_cross_sheet_alias_extraction():
    """科目散落在不同 sheet 也能按别名提取。"""
    from erm_financial_impact import extract_lines

    form = {
        "企业基本信息": {"总资产(万元)": 80000},
        "财务数据": {"负债合计": 45000, "销售收入": 70000, "纯利润": 2100},
    }
    lines = extract_lines(form)
    assert lines.get("资产总额") == 80000
    assert lines.get("负债总额") == 45000
    assert lines.get("营业收入") == 70000
    assert lines.get("净利润") == 2100


def test_financial_impact_derives_lines_from_ratios():
    """只有资产总额 + 资产负债率 + ROE 时应反推科目并明示推导。"""
    from erm_financial_impact import run_financial_impact

    form = {
        "企业基本信息": {"资产总额(万元)": 124000, "年营业额(万元)": 38000},
        "财务风险": {"资产负债率(%)": 71, "净资产收益率ROE(%)": 4.2},
    }
    out = run_financial_impact(form, loss_wan=3000, loss_basis="FAIR P90")
    assert out["ok"] is True
    # 反推：负债 = 124000×0.71 = 88040；权益 = 35960；净利润 = 35960×4.2% ≈ 1510.3
    assert abs(out["lines_before"]["负债总额"] - 88040.0) < 1
    assert len(out["derived_lines"]) == 3
    # 缺流动科目 → 流动比率一行 gap 显示，其余比率照算
    ratios = {r["ratio"]: r for r in out["ratio_table"]}
    assert ratios["流动比率"]["before"] is None
    assert ratios["资产负债率(%)"]["worse"] is True
    assert out["dimension_reference_shifts"]
