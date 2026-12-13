# -*- coding: utf-8 -*-
from risk_engine import AssessmentResult, RiskDimension, RiskLevel
from erm_emerging_risks import build_emerging_risks_package, assess_geopolitical_risk


def _result():
    dim = RiskDimension("供应链风险", weight=0.12, score=3.2, level=RiskLevel.HIGH, key_risks=[], findings=[])
    return AssessmentResult(
        company_name="测试跨境制造",
        overall_score=2.9,
        overall_level=RiskLevel.MEDIUM,
        report_date="2026-10-16",
        dimensions={"供应链风险": dim},
        all_raw_data={
            "企业基本信息": {"企业名称": "测试跨境制造", "企业地址": "广东省深圳市", "所属行业": "制造"},
            "供应链风险": {
                "进口依赖度(%)": 55,
                "进口来源国": "美国, 德国",
                "出口目的地国": "乌克兰",
                "关税影响程度": "影响大",
                "物流中断风险": "高",
            },
            "环境风险": {"环境风险等级": "较大", "环境应急预案": "未编制"},
            "业务连续性风险": {"业务连续性计划BCP": "无", "灾备中心等级": "无"},
        },
    )


def test_geopolitical_elevated_country():
    geo = assess_geopolitical_risk(_result().all_raw_data, {"供应链风险": 3.2})
    assert geo["score"] >= 2.2
    assert any("乌克兰" in d for d in geo["drivers"])


def test_emerging_package_structure():
    pkg = build_emerging_risks_package(_result())
    assert pkg["geopolitical"]["domain"] == "geopolitical"
    assert pkg["climate_physical"]["hazards"]
    assert pkg["suggested_register_items"]
    assert "TCFD" in " ".join(pkg.get("standards") or [])
