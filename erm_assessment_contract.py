# -*- coding: utf-8
"""Phase 1：统一风险评估结果契约（只读视图，不改写历史评分）。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from erm_control_residual import control_effectiveness_for_dimension, residual_risk_for_dimension

_CONFIG = Path(__file__).resolve().parent / "config" / "erm_assessment_contract_v1.json"


@lru_cache(maxsize=1)
def load_contract() -> Dict[str, Any]:
    return json.loads(_CONFIG.read_text(encoding="utf-8"))


def _risk_id(record_id: str, dimension: str) -> str:
    from erm_insurance_mapping import map_dimension_to_insurance

    dim_id = map_dimension_to_insurance(dimension).get("erm_dimension_id") or "unknown"
    return f"{record_id}__{dim_id}"


def build_dimension_assessment_row(rec: dict, dim: dict) -> Dict[str, Any]:
    cfg = load_contract()
    name = str(dim.get("name") or "")
    rid = str(rec.get("id") or "")
    try:
        inherent = float(dim.get("score")) if dim.get("score") is not None else None
    except (TypeError, ValueError):
        inherent = None
    ctrl = control_effectiveness_for_dimension(dim)
    residual = residual_risk_for_dimension(inherent, ctrl)
    return {
        "contract_version": cfg.get("contract_version"),
        "enterprise_name": rec.get("company_name"),
        "risk_id": _risk_id(rid, name) if rid and name else None,
        "assessment_id": rid,
        "risk_dimension": name or None,
        "inherent_risk": inherent,
        "control_effectiveness": ctrl,
        "residual_risk": residual.get("value"),
        "residual_risk_status": residual.get("status"),
        "assessment_timestamp": rec.get("assessed_at"),
        "rule_version": cfg.get("rule_version_default"),
        "source": "erm_8091",
        "record_class": rec.get("record_class"),
        "evidence_refs": list(dim.get("findings") or [])[:8],
        "assessment_status": "complete" if inherent is not None else "insufficient_data",
    }


def build_assessment_contract(rec: dict) -> Dict[str, Any]:
    assessment = rec.get("assessment") or rec
    dims = assessment.get("dimensions") or []
    if isinstance(dims, dict):
        dims = [dict(v or {}, name=k) if isinstance(v, dict) else {"name": k, "score": v} for k, v in dims.items()]
    rows = [build_dimension_assessment_row(rec, d) for d in dims if isinstance(d, dict)]
    return {
        "contract_version": load_contract().get("contract_version"),
        "assessment_id": rec.get("id"),
        "enterprise_name": rec.get("company_name"),
        "record_class": rec.get("record_class"),
        "rows": rows,
        "row_count": len(rows),
    }
