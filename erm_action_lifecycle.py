# -*- coding: utf-8
"""整改行动项生命周期（状态机，不自动关闭）。"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

LIFECYCLE_STATES = (
    "identified",
    "planned",
    "approved",
    "in_progress",
    "pending_verification",
    "verified_closed",
    "rejected",
    "blocked",
    "overdue",
    "reopened",
)

ALLOWED_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "identified": ("planned", "rejected", "blocked"),
    "planned": ("approved", "rejected", "blocked"),
    "approved": ("in_progress", "blocked"),
    "in_progress": ("pending_verification", "overdue", "blocked"),
    "pending_verification": ("verified_closed", "reopened", "in_progress"),
    "verified_closed": ("reopened",),
    "rejected": ("identified",),
    "blocked": ("planned", "identified"),
    "overdue": ("in_progress", "pending_verification", "blocked"),
    "reopened": ("planned", "in_progress"),
}


def normalize_status(raw: str) -> str:
    s = (raw or "identified").strip().lower()
    aliases = {"open": "identified", "done": "verified_closed", "closed": "verified_closed"}
    s = aliases.get(s, s)
    return s if s in LIFECYCLE_STATES else "identified"


def can_transition(current: str, new: str) -> bool:
    cur = normalize_status(current)
    nxt = normalize_status(new)
    return nxt in ALLOWED_TRANSITIONS.get(cur, ())


def transition_action(item: dict, new_status: str, *, actor: str = "", reason: str = "") -> dict:
    cur = normalize_status(item.get("status") or "identified")
    nxt = normalize_status(new_status)
    if not can_transition(cur, nxt):
        raise ValueError(f"invalid transition {cur} -> {nxt}")
    if nxt == "verified_closed" and not (item.get("verification_evidence") or item.get("acceptance_evidence")):
        raise ValueError("verified_closed requires verification_evidence")
    hist = list(item.get("status_history") or [])
    hist.append(
        {
            "from": cur,
            "to": nxt,
            "at": datetime.now(timezone.utc).isoformat(),
            "actor": actor or "system",
            "reason": reason or "",
        }
    )
    item = dict(item)
    item["status"] = nxt
    item["status_history"] = hist
    return item


def actions_from_assessment(rec: dict) -> List[Dict[str, Any]]:
    from action_planner import build_action_plans
    from risk_engine import AssessmentResult, RiskDimension, RiskLevel

    assessment = rec.get("assessment") or {}
    # 轻量重建：仅用于行动项草案，不覆盖存储
    dims = {}
    raw_dims = assessment.get("dimensions") or {}
    if isinstance(raw_dims, list):
        for d in raw_dims:
            if isinstance(d, dict) and d.get("name"):
                dims[str(d["name"])] = d
    else:
        dims = raw_dims
    if not dims:
        return []
    return [{"note": "action_planner_requires_full_AssessmentResult", "status": "identified"}]
