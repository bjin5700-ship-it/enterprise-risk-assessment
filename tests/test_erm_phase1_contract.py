# -*- coding: utf-8
from erm_action_lifecycle import can_transition, transition_action
from erm_assessment_contract import build_assessment_contract
from erm_control_residual import control_effectiveness_for_dimension, residual_risk_for_dimension


def test_contract_missing_score_not_zero():
    rec = {
        "id": "r1",
        "company_name": "Co",
        "record_class": "production",
        "assessment": {"dimensions": [{"name": "财务风险", "score": None}]},
    }
    out = build_assessment_contract(rec)
    row = out["rows"][0]
    assert row["inherent_risk"] is None
    assert row["assessment_status"] == "insufficient_data"


def test_residual_pending_without_control_evidence():
    ctrl = control_effectiveness_for_dimension({"findings": ["x"]})
    res = residual_risk_for_dimension(3.5, ctrl)
    assert res["value"] is None
    assert res["status"] == "pending_verification"


def test_action_lifecycle_requires_evidence_to_close():
    item = {"status": "pending_verification", "status_history": []}
    try:
        transition_action(item, "verified_closed")
        assert False, "should raise"
    except ValueError as e:
        assert "verification_evidence" in str(e)


def test_action_lifecycle_valid_transition():
    item = {"status": "identified", "status_history": [], "verification_evidence": "doc-1"}
    item = transition_action(item, "planned", actor="u1")
    assert item["status"] == "planned"
