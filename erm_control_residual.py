# -*- coding: utf-8
"""控制有效性与剩余风险边界（不伪造乘数）。"""
from __future__ import annotations

from typing import Any, Dict, Optional

CONTROL_STATES = (
    "effective_with_evidence",
    "implemented_unverified",
    "partially_effective",
    "ineffective",
    "not_assessed",
)


def control_effectiveness_for_dimension(dim: dict) -> Dict[str, Any]:
    """基于现有 scorer 输出推断控制状态；无证据则 not_assessed。"""
    findings = list(dim.get("findings") or [])
    measures = list(dim.get("control_measures") or dim.get("measures") or [])
    if measures and findings:
        return {"state": "implemented_unverified", "note": "有控制/发现描述，有效性未独立验证"}
    if findings and not measures:
        return {"state": "not_assessed", "note": "存在风险发现，控制有效性未评估"}
    if measures:
        return {"state": "implemented_unverified", "note": "控制措施已记录，待验证"}
    return {"state": "not_assessed", "note": "缺少控制与证据字段"}


def residual_risk_for_dimension(inherent: Optional[float], control: Dict[str, Any]) -> Dict[str, Any]:
    state = (control or {}).get("state") or "not_assessed"
    if inherent is None:
        return {"value": None, "status": "insufficient_data"}
    if state in ("not_assessed", "implemented_unverified", "partially_effective"):
        return {"value": None, "status": "pending_verification"}
    if state == "ineffective":
        return {"value": inherent, "status": "calculated_no_mitigation"}
    if state == "effective_with_evidence":
        # 仅在有证据时允许简单下调，且需显式标记为顾问估算
        return {"value": max(1.0, inherent * 0.85), "status": "estimated_with_evidence"}
    return {"value": None, "status": "unknown"}
