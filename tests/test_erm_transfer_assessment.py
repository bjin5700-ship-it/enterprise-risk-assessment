# -*- coding: utf-8 -*-
from erm_transfer_assessment import build_transfer_assessment, parse_risk_id


def test_parse_risk_id():
    rid, dim = parse_risk_id("abc123__legal_compliance")
    assert rid == "abc123"
    assert dim == "legal_compliance"


def test_transfer_assessment_missing_data():
    rec = {
        "id": "t1",
        "company_name": "测试企业",
        "assessment": {
            "company_name": "测试企业",
            "overall_score": 2.1,
            "dimensions": [{"name": "财务风险", "score": 3.6, "key_risks": ["流动性偏紧"]}],
        },
    }
    out = build_transfer_assessment(rec, risk_id="t1__financial", dim_slug="financial")
    assert out["transfer_status"] in ("candidate_for_transfer", "conditional")
    assert out["limit_suggestion"]["suggested_limit"] is None
    assert out["review_status"] == "pending_review"
