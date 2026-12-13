# -*- coding: utf-8
"""Phase 2 Task 1：风险融资决策输入契约（只读组装 + 校验）。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from erm_assessment_contract import build_dimension_assessment_row
from erm_insurance_mapping import load_mapping_config
from erm_transfer_assessment import _dim_from_assessment, parse_risk_id

_CONFIG = Path(__file__).resolve().parent / "config" / "erm_risk_financing_contract_v1.json"


@lru_cache(maxsize=1)
def load_risk_financing_contract() -> Dict[str, Any]:
    return json.loads(_CONFIG.read_text(encoding="utf-8"))


def _qualified(
    *,
    value: Any = None,
    unit: Optional[str] = None,
    currency: Optional[str] = None,
    time_horizon: Optional[str] = None,
    method: Optional[str] = None,
    loss_type: Optional[str] = None,
    source: Optional[str] = None,
    as_of: Optional[str] = None,
    quality: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = load_risk_financing_contract()
    default_q = (cfg.get("qualified_value_shape") or {}).get("default_quality") or "unknown"
    return {
        "value": value,
        "unit": unit,
        "currency": currency,
        "time_horizon": time_horizon,
        "method": method,
        "loss_type": loss_type,
        "source": source,
        "as_of": as_of,
        "quality": quality or default_q,
    }


def _empty_optional_block() -> Dict[str, Any]:
    unknown = _qualified()
    return {
        "gross_loss_estimate": dict(unknown),
        "loss_frequency": dict(unknown),
        "retention_appetite": dict(unknown),
        "control_cost": dict(unknown),
        "existing_insurance": {
            "policies": [],
            "aggregate_limit": None,
            "deductible": None,
            "source": None,
            "as_of": None,
            "quality": "unknown",
            "note": "未接入保单库；限额/免赔须人工核验后填入",
        },
        "exposure_horizon": dict(unknown),
        "data_confidence": {
            "overall": "insufficient_data",
            "gaps": [],
            "source": "erm_risk_financing_contract_v1",
        },
    }


def build_risk_financing_input(
    record: dict,
    *,
    risk_id: str,
    dim_slug: Optional[str] = None,
) -> Dict[str, Any]:
    """从 Phase 1 评估行 + 可选融资字段（默认 unknown/null）组装输入包。"""
    cfg = load_risk_financing_contract()
    assessment = record.get("assessment") or record
    rid, parsed_slug = parse_risk_id(risk_id)
    slug = dim_slug or parsed_slug
    dim_row = _dim_from_assessment(assessment, slug)
    if not dim_row and slug:
        map_cfg = load_mapping_config()
        for name, row in (map_cfg.get("dimensions") or {}).items():
            if row.get("erm_dimension_id") == slug:
                dim_row = {"name": name}
                break
    if not dim_row:
        dim_row = {"name": "enterprise", "score": assessment.get("overall_score")}

    core_row = build_dimension_assessment_row(record, dim_row if isinstance(dim_row, dict) else {"name": str(dim_row)})
    optional = _empty_optional_block()

    return {
        "ok": True,
        "contract_version": cfg.get("contract_version"),
        "phase1_contract_version": core_row.get("contract_version"),
        "enterprise_id": record.get("id") or rid,
        "risk_id": risk_id,
        "assessment_id": core_row.get("assessment_id"),
        "risk_dimension": core_row.get("risk_dimension"),
        "inherent_risk": core_row.get("inherent_risk"),
        "control_effectiveness": core_row.get("control_effectiveness"),
        "residual_risk": core_row.get("residual_risk"),
        "residual_risk_status": core_row.get("residual_risk_status"),
        "evidence_refs": core_row.get("evidence_refs") or [],
        "assessment_timestamp": core_row.get("assessment_timestamp"),
        "rule_version": core_row.get("rule_version"),
        "record_class": core_row.get("record_class"),
        "assessment_status": core_row.get("assessment_status"),
        "source": core_row.get("source"),
        "optional": optional,
        "constraints": {
            "inherent_risk_is_not_loss_amount": True,
            "loss_fields_require_explicit_method": True,
        },
        "limitations": [
            "可选损失/保险字段默认 unknown；不得推断为 0",
            "不得将 inherent_risk 分数当作 gross_loss_estimate",
            cfg.get("phase1_carryover_note"),
        ],
    }


def validate_risk_financing_input(payload: Dict[str, Any]) -> Dict[str, Any]:
    cfg = load_risk_financing_contract()
    required = list(cfg.get("required_core_fields") or [])
    errors: List[str] = []
    warnings: List[str] = []

    for key in required:
        if key not in payload:
            errors.append(f"missing_required:{key}")

    inherent = payload.get("inherent_risk")
    optional = payload.get("optional") or {}
    gle = optional.get("gross_loss_estimate") or {}
    loss_val = gle.get("value")
    if loss_val == 0 and gle.get("quality") not in ("verified", "reported"):
        errors.append("gross_loss_estimate_zero_without_verified_quality")
    if loss_val is not None and gle.get("method") in (None, "", "unknown") and gle.get("quality") not in (
        "unknown",
        "insufficient_data",
    ):
        warnings.append("gross_loss_estimate_missing_method")
    if loss_val is not None and inherent is not None:
        try:
            if float(loss_val) == float(inherent):
                errors.append("inherent_risk_must_not_equal_loss_amount")
        except (TypeError, ValueError):
            pass

    loss_type = gle.get("loss_type")
    allowed_lt = cfg.get("loss_type_allowed") or []
    if loss_type and loss_type not in allowed_lt:
        errors.append(f"invalid_loss_type:{loss_type}")

    ins = optional.get("existing_insurance") or {}
    for param in ("aggregate_limit", "deductible"):
        v = ins.get(param)
        if v is not None and ins.get("quality") not in ("verified", "reported"):
            errors.append(f"unverified_insurance_{param}")

    q_allowed = (cfg.get("qualified_value_shape") or {}).get("quality_allowed") or []
    for field in cfg.get("optional_financing_fields") or []:
        block = optional.get(field)
        if isinstance(block, dict) and block.get("quality") and block["quality"] not in q_allowed:
            errors.append(f"invalid_quality:{field}")

    status = "pass" if not errors else "fail"
    if status == "pass" and warnings:
        status = "pass_with_warnings"
    return {
        "contract_version": cfg.get("contract_version"),
        "validation_status": status,
        "errors": errors,
        "warnings": warnings,
        "required_core_present": len(errors) == 0 or not any(e.startswith("missing_required") for e in errors),
    }


def build_and_validate(record: dict, *, risk_id: str, dim_slug: Optional[str] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    payload = build_risk_financing_input(record, risk_id=risk_id, dim_slug=dim_slug)
    report = validate_risk_financing_input(payload)
    payload["validation"] = report
    return payload, report
