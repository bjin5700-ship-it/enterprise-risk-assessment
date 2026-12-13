# -*- coding: utf-8
from erm_transfer_assessment import build_transfer_assessment, parse_risk_id


def test_missing_record_fields_no_fake_limits():
    rec = {"id": "x1", "assessment": {"company_name": "Co", "overall_score": 4.0, "dimensions": []}}
    out = build_transfer_assessment(rec, risk_id="x1", dim_slug=None)
    assert out["limit_suggestion"]["suggested_limit"] is None
    assert "非报价" in "".join(out.get("limitations") or [])


def test_unknown_dimension_mapping_status():
    rec = {
        "id": "x2",
        "assessment": {
            "company_name": "Co",
            "dimensions": [{"name": "未知维度XYZ", "score": 4.0}],
        },
    }
    out = build_transfer_assessment(rec, risk_id="x2__unknown", dim_slug="unknown")
    assert out["mapping_status"] == "unknown_dimension"


def test_invalid_risk_id_parse():
    rid, dim = parse_risk_id("")
    assert rid == ""
