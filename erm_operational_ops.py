# -*- coding: utf-8
"""监测运营：KRI 阈值触发 → 复评任务 / SLA。"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional


def _now() -> datetime:
    return datetime.now(timezone.utc)


def maybe_create_kri_sla_tasks(assessment: dict, company_name: str) -> Dict[str, Any]:
    """评估保存后：若 KRI/综合分超阈，自动开复评任务（JSON/PG 共用 upsert 路径）。"""
    from erm_platform_hub import kri_ops_evaluate, load_kri_thresholds, append_governance_audit

    ev = kri_ops_evaluate(assessment)
    if ev.get("status") not in ("warn", "critical"):
        return {"created": False, "reason": "within_thresholds", "evaluation": ev}

    sla = (load_kri_thresholds().get("sla_days") or {})
    days = int(sla.get("P0" if ev["status"] == "critical" else "P1", 7))
    due = (_now() + timedelta(days=days)).date().isoformat()
    title = f"KRI/综合分超阈复评 — {company_name}"
    task_id = str(uuid.uuid4())[:10]
    payload = {
        "id": task_id,
        "company_name": company_name,
        "title": title,
        "due_date": due,
        "status": "open",
        "urgency": "critical" if ev["status"] == "critical" else "high",
        "interval_days": days,
        "payload": {"source": "kri_ops_auto", "evaluation": ev},
    }
    try:
        from erm_store import upsert_reassessment_task

        upsert_reassessment_task(payload)
        append_governance_audit(
            "ops.kri_sla_task_created",
            "reassessment_task",
            task_id,
            {"company": company_name, "due_date": due, "status": ev["status"]},
        )
        return {"created": True, "task_id": task_id, "due_date": due, "evaluation": ev}
    except Exception as exc:
        return {"created": False, "error": str(exc)[:200], "evaluation": ev}
