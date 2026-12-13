# -*- coding: utf-8 -*-
"""剩余风险与保险转移决策包（只读，不报价/不承保）。"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from erm_insurance_mapping import load_mapping_config, map_dimension_to_insurance

def parse_risk_id(risk_id: str) -> tuple[str, Optional[str]]:
    s = (risk_id or "").strip()
    if not s:
        return "", None
    if "__" in s:
        rid, dim = s.rsplit("__", 1)
        return rid.strip(), (dim.strip() or None)
    return s, None


def _dim_from_assessment(assessment: dict, dim_slug: Optional[str]) -> Optional[dict]:
    dims = assessment.get("dimensions") or []
    if isinstance(dims, dict):
        dims = [{"name": k, **(v if isinstance(v, dict) else {"score": v})} for k, v in dims.items()]
    if not dim_slug:
        return None
    cfg = load_mapping_config()
    for d in dims:
        if not isinstance(d, dict):
            continue
        name = str(d.get("name") or "")
        row = (cfg.get("dimensions") or {}).get(name) or {}
        if row.get("erm_dimension_id") == dim_slug:
            return d
    return None


def _transfer_status(score: Optional[float], mapping_status: str) -> str:
    if mapping_status == "unknown_dimension":
        return "insufficient_data"
    if score is None:
        return "insufficient_data"
    if score >= 3.5:
        return "candidate_for_transfer"
    if score >= 2.8:
        return "conditional"
    if score >= 0:
        return "not_recommended"
    return "insufficient_data"


def build_transfer_assessment(record: dict, *, risk_id: str, dim_slug: Optional[str] = None) -> Dict[str, Any]:
    assessment = record.get("assessment") or record
    company = str(assessment.get("company_name") or record.get("company_name") or "")
    version = str(assessment.get("assessment_version") or assessment.get("version") or record.get("assessed_at") or "")
    dim_row = _dim_from_assessment(assessment, dim_slug)
    dim_name = str(dim_row.get("name") if dim_row else (dim_slug or "enterprise"))
    mapping = map_dimension_to_insurance(dim_name if dim_row else dim_name)
    try:
        score = float(dim_row.get("score")) if dim_row else float(assessment.get("overall_score") or 0)
    except (TypeError, ValueError):
        score = None
    status = _transfer_status(score, mapping.get("mapping_status", ""))
    controls: List[str] = []
    if dim_row:
        controls = list(dim_row.get("key_risks") or [])[:5]
    findings = list(dim_row.get("findings") or [])[:5] if dim_row else []
    return {
        "ok": True,
        "risk_id": risk_id,
        "record_id": record.get("id"),
        "company_name": company,
        "assessment_version": version,
        "mapping_version": mapping.get("mapping_version"),
        "erm_dimension_id": mapping.get("erm_dimension_id"),
        "dimension_name": dim_name,
        "inherent_risk_score": score,
        "residual_risk_score": None,
        "residual_note": "剩余风险需控制措施有效性评估后计算；当前未自动扣减",
        "control_measures": controls,
        "findings": findings,
        "transfer_status": status,
        "candidate_insurance_lines": mapping.get("candidate_insurance_lines") or [],
        "mapping_status": mapping.get("mapping_status"),
        "limitations": list(mapping.get("limitations") or [])
        + ["非报价；限额/自留须基于 PML/暴露与核保约束单独建模"],
        "limit_suggestion": {
            "configured_factor": None,
            "approved_basis": None,
            "suggested_limit": None,
            "note": "缺少 gross_loss_estimate / existing_limit 等输入，未生成数值建议",
        },
        "retention_analysis": {
            "recommended_retention": None,
            "note": "需现金流与风险承受能力资料",
        },
        "rfq_evidence_checklist": [
            "企业与风险标识",
            "ERM 评估版本与维度得分",
            "控制措施与证据",
            "财产/营收/员工暴露（如有）",
            "现有保单与缺口（如有）",
            "候选险种与 mapping_status",
        ],
        "data_quality": "partial" if dim_row else "aggregate_only",
        "review_status": "pending_review",
    }
