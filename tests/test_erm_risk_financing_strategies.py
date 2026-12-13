# -*- coding: utf-8 -*-
from erm_risk_financing import STRATEGY_IDS, build_risk_financing_strategies


def _rec():
    return {
        "id": "s1",
        "company_name": "测试",
        "record_class": "demo",
        "assessment": {
            "dimensions": [
                {
                    "name": "财务风险",
                    "score": 3.7,
                    "findings": ["杠杆偏高"],
                },
            ],
        },
    }


def test_four_strategies_present():
    out = build_risk_financing_strategies(_rec(), risk_id="s1__financial", dim_slug="financial")
    ids = {s["strategy_id"] for s in out["strategies"]}
    assert ids == set(STRATEGY_IDS)


def test_insurance_never_applicable_from_score_only():
    out = build_risk_financing_strategies(_rec(), risk_id="s1__financial", dim_slug="financial")
    ins = next(s for s in out["strategies"] if s["strategy_id"] == "insurance_transfer")
    assert ins["applicability_status"] != "APPLICABLE"
    assert ins["human_review_required"] is True


def test_ranking_insufficient_without_loss():
    out = build_risk_financing_strategies(_rec(), risk_id="s1__financial", dim_slug="financial")
    assert out["ranking"]["ranking_status"] == "INSUFFICIENT_DATA"
    assert out["ranking"]["ordered_strategy_ids"] is None


def test_unmapped_dimension():
    rec = {
        "id": "s2",
        "company_name": "X",
        "assessment": {"dimensions": [{"name": "不存在维度XYZ", "score": 2.5}]},
    }
    out = build_risk_financing_strategies(rec, risk_id="s2__unknown", dim_slug="unknown")
    ins = next(s for s in out["strategies"] if s["strategy_id"] == "insurance_transfer")
    assert ins["applicability_status"] == "NOT_MAPPED"
