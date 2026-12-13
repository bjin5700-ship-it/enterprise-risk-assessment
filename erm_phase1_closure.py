# -*- coding: utf-8
"""Phase 1 只读闭环视图（风险—控制—剩余—行动）。"""
from __future__ import annotations

from typing import Any, Dict, List

from erm_assessment_contract import build_assessment_contract
from erm_riskos3_adapter import enrich_with_riskos3, to_canonical_from_erm_record


def build_closure_readonly_view(rec: dict, *, link_riskos3: bool = True) -> Dict[str, Any]:
    contract = build_assessment_contract(rec)
    actions: List[dict] = []
    assessment = rec.get("assessment") or {}
    plans = assessment.get("action_plans") or {}
    for it in (plans.get("items") or plans.get("actions") or [])[:20]:
        if isinstance(it, dict):
            actions.append(
                {
                    "action_id": it.get("id") or it.get("action_id"),
                    "title": it.get("title") or it.get("measure"),
                    "status": it.get("status") or "identified",
                    "owner": it.get("owner"),
                    "risk_id": it.get("risk_id"),
                    "assessment_id": rec.get("id"),
                }
            )
    canonical = to_canonical_from_erm_record(rec)
    if link_riskos3:
        canonical = enrich_with_riskos3(canonical)
    pending = [
        r for r in contract.get("rows") or []
        if r.get("residual_risk_status") in ("pending_verification", "insufficient_data")
    ]
    return {
        "ok": True,
        "view": "phase1_closure_readonly",
        "record_id": rec.get("id"),
        "record_class": rec.get("record_class"),
        "enterprise_name": rec.get("company_name"),
        "assessment_contract": contract,
        "action_items": actions,
        "pending_residual_count": len(pending),
        "riskos3": {
            "status": canonical.get("riskos3_status"),
            "write_allowed": False,
        },
        "data_gaps": [r.get("risk_dimension") for r in pending][:10],
        "limitations": [
            "只读视图；不修改 assessment 或 action 存储",
            "PostgreSQL/MinIO 未连接时长期审计能力受限",
        ],
    }
