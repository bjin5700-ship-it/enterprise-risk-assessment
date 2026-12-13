# -*- coding: utf-8 -*-
from erm_insurance_mapping import map_dimension_to_insurance, validate_mapping_coverage


def test_legal_compliance_alias():
    m = map_dimension_to_insurance("法律与合规风险")
    assert "directors" in m["candidate_insurance_lines"]
    assert m["mapping_status"] == "mapped"


def test_technology_dimension():
    m = map_dimension_to_insurance("技术与信息安全风险")
    assert "cyber" in m["candidate_insurance_lines"]


def test_unknown_dimension_not_silent():
    m = map_dimension_to_insurance("不存在的维度XYZ")
    assert m["mapping_status"] == "unknown_dimension"
    assert m["candidate_insurance_lines"] == []


def test_scorer_coverage():
    missing = validate_mapping_coverage()
    assert missing == [], f"missing scorer dimensions in mapping: {missing}"
