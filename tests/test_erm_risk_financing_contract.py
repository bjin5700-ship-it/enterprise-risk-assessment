# -*- coding: utf-8 -*-
from erm_risk_financing_contract import (
    build_risk_financing_input,
    validate_risk_financing_input,
)


def _sample_rec():
    return {
        "id": "rf1",
        "company_name": "测试企业",
        "record_class": "demo",
        "assessed_at": "2026-10-15T12:00:00",
        "assessment": {
            "dimensions": [
                {"name": "财务风险", "score": 3.1, "findings": ["应收账龄偏长"]},
            ],
        },
    }


def test_build_core_fields_from_phase1():
    out = build_risk_financing_input(_sample_rec(), risk_id="rf1__financial", dim_slug="financial")
    assert out["contract_version"] == "phase2-risk-financing-input-v1"
    assert out["enterprise_id"] == "rf1"
    assert out["inherent_risk"] == 3.1
    assert out["optional"]["gross_loss_estimate"]["value"] is None
    assert out["optional"]["gross_loss_estimate"]["quality"] == "unknown"
    assert out["constraints"]["inherent_risk_is_not_loss_amount"] is True


def test_missing_score_not_zero():
    rec = _sample_rec()
    rec["assessment"]["dimensions"][0]["score"] = None
    out = build_risk_financing_input(rec, risk_id="rf1__financial", dim_slug="financial")
    assert out["inherent_risk"] is None
    assert out["assessment_status"] == "insufficient_data"


def test_validate_rejects_score_as_loss():
    payload = build_risk_financing_input(_sample_rec(), risk_id="rf1__financial", dim_slug="financial")
    payload["optional"]["gross_loss_estimate"]["value"] = 3.1
    payload["optional"]["gross_loss_estimate"]["quality"] = "estimated"
    payload["optional"]["gross_loss_estimate"]["method"] = "proxy"
    report = validate_risk_financing_input(payload)
    assert "inherent_risk_must_not_equal_loss_amount" in report["errors"]


def test_validate_rejects_unverified_insurance_limit():
    payload = build_risk_financing_input(_sample_rec(), risk_id="rf1__financial", dim_slug="financial")
    payload["optional"]["existing_insurance"]["aggregate_limit"] = 5000000
    payload["optional"]["existing_insurance"]["quality"] = "unknown"
    report = validate_risk_financing_input(payload)
    assert "unverified_insurance_aggregate_limit" in report["errors"]
