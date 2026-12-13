# -*- coding: utf-8
from erm_riskos3_adapter import load_contract, to_canonical_from_erm_record


def test_contract_loaded():
    c = load_contract()
    assert c.get("contract_version") == "v1"
    assert c["systems"]["riskos3_8030"]["write_allowed"] is False


def test_canonical_from_erm_preserves_unknown():
    rec = {
        "id": "abc123",
        "company_name": "测试制造",
        "overall_score": 2.2,
        "record_class": "production",
        "assessment": {"dimensions": [{"name": "财务风险", "score": 3.1}]},
        "extra_field": "keep-me",
    }
    canon = to_canonical_from_erm_record(rec)
    assert canon["assessment_id"] == "abc123"
    assert canon["record_class"] == "production"
    assert len(canon["dimensions"]) == 1


def test_demo_record_class():
    rec = {"id": "demo-mfg", "company_name": "DEMO-工厂", "assessment": {}}
    canon = to_canonical_from_erm_record(rec)
    assert canon["record_class"] == "demo"
