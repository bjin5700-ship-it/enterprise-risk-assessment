# -*- coding: utf-8
"""只读适配：ERM :8091 ↔ RiskOS3 :8030 规范契约（不写入 8030）。"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_CONFIG = Path(__file__).resolve().parent / "config" / "erm_riskos3_mapping_v1.json"


@lru_cache(maxsize=1)
def load_contract() -> Dict[str, Any]:
    return json.loads(_CONFIG.read_text(encoding="utf-8"))


def riskos3_base_url() -> str:
    return (os.environ.get("RISKOS3_API_URL") or "http://127.0.0.1:8030").rstrip("/")


def _http_get(path: str, timeout: int = 12) -> Tuple[int, Any]:
    url = riskos3_base_url() + path
    headers = {}
    tok = (os.environ.get("RISKOS3_SERVICE_TOKEN") or os.environ.get("ERA_BRIDGE_TOKEN") or "").strip()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"error": raw[:500]}
    except Exception as exc:
        return 0, {"error": str(exc)[:200], "reachable": False}


def probe_riskos3() -> Dict[str, Any]:
    code, body = _http_get("/health")
    return {
        "reachable": code == 200,
        "http_status": code,
        "health": body if isinstance(body, dict) else {},
        "base_url": riskos3_base_url(),
        "write_allowed": False,
    }


def list_riskos3_enterprises(limit: int = 20) -> Dict[str, Any]:
    code, body = _http_get("/api/v1/enterprises")
    if code != 200 or not isinstance(body, list):
        return {"ok": False, "http_status": code, "enterprises": [], "error": body}
    return {"ok": True, "enterprises": body[:limit], "total": len(body)}


def _norm_name(name: str) -> str:
    return "".join((name or "").lower().split())


def match_enterprise_by_name(name: str, enterprises: List[dict]) -> Optional[dict]:
    target = _norm_name(name)
    if not target:
        return None
    for ent in enterprises:
        if _norm_name(str(ent.get("name") or "")) == target:
            return ent
    for ent in enterprises:
        n = _norm_name(str(ent.get("name") or ""))
        if target in n or n in target:
            return ent
    return None


def to_canonical_from_erm_record(rec: dict) -> Dict[str, Any]:
    cfg = load_contract()
    assessment = rec.get("assessment") or rec
    dims = assessment.get("dimensions") or []
    if isinstance(dims, dict):
        dim_list = [{"name": k, "score": v.get("score") if isinstance(v, dict) else v} for k, v in dims.items()]
    else:
        dim_list = list(dims)
    return {
        "contract_version": cfg.get("contract_version", "v1"),
        "source_system": "erm_8091",
        "enterprise_name": rec.get("company_name"),
        "assessment_id": rec.get("id"),
        "assessed_at": rec.get("assessed_at"),
        "overall_score": rec.get("overall_score"),
        "record_class": rec.get("record_class") or ("demo" if str(rec.get("id", "")).startswith("demo") else "production"),
        "dimensions": dim_list,
        "riskos3_link": rec.get("riskos3_enterprise_id"),
        "data_quality": "verified" if rec.get("id") else "insufficient_data",
        "limitations": ["8030 字段为只读匹配，非实时双向同步"],
    }


def enrich_with_riskos3(canonical: Dict[str, Any]) -> Dict[str, Any]:
    listing = list_riskos3_enterprises(limit=50)
    if not listing.get("ok"):
        canonical["riskos3_status"] = "NOT_REACHABLE"
        canonical["riskos3_detail"] = listing
        return canonical
    ent = match_enterprise_by_name(str(canonical.get("enterprise_name") or ""), listing.get("enterprises") or [])
    if not ent:
        canonical["riskos3_status"] = "NO_MATCH"
        return canonical
    eid = ent.get("id")
    canonical["riskos3_status"] = "MATCHED"
    canonical["riskos3_enterprise_id"] = eid
    code, assessments = _http_get(f"/api/v1/enterprises/{eid}/assessments")
    if code == 200 and isinstance(assessments, list):
        canonical["riskos3_assessment_count"] = len(assessments)
        canonical["riskos3_latest_assessment_id"] = assessments[0].get("id") if assessments else None
    else:
        canonical["riskos3_assessment_count"] = None
        canonical["riskos3_assessments_error"] = assessments
    return canonical
