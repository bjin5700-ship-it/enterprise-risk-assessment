# -*- coding: utf-8 -*-
from erm_platform_hub import (
    group_roll_up,
    kri_ops_evaluate,
    stable_enterprise_id,
    insurance_deep_link,
    build_platform_capabilities,
)


def test_stable_enterprise_id():
    a = stable_enterprise_id("t1", "Acme")
    b = stable_enterprise_id("t1", "acme")
    assert a == b
    assert a.startswith("ent-")


def test_group_roll_up_filters_tenant():
    records = [
        {"id": "1", "tenant_id": "t1", "company_name": "A", "overall_score": 2.5, "assessed_at": "2026-01-01"},
        {"id": "2", "tenant_id": "t2", "company_name": "B", "overall_score": 3.0, "assessed_at": "2026-01-02"},
    ]
    out = group_roll_up(records, "t1")
    assert out["enterprise_count"] == 1
    assert out["entities"][0]["company_name"] == "A"


def test_kri_ops_warn_on_high_score():
    asm = {"overall_score": 3.0, "analytics": {"kri_dashboard": {"health_score": 70, "summary": {"grey": 2}}}}
    ev = kri_ops_evaluate(asm)
    assert ev["status"] in ("warn", "critical")


def test_platform_capabilities_shape():
    cap = build_platform_capabilities()
    assert "rules_engine" in cap
    assert "insurance_bridge" in cap
    assert cap["insurance_bridge"].get("mapping") is not None


def test_insurance_deep_link():
    url = insurance_deep_link("abc", "测试企业", "abc__financial")
    assert "insurance" in url
    assert "erm_record_id=abc" in url
