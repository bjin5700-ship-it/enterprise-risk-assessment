# -*- coding: utf-8
"""平台能力聚合、租户、KRI 运营、模型治理、SSO 状态、保险/RiskOS3 桥接。"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

_ROOT = Path(__file__).resolve().parent
_DATA = _ROOT / "web_app" / "data"
_AUDIT_FILE = _DATA / "governance_audit.jsonl"


def _now() -> datetime:
    return datetime.now(timezone.utc)


@lru_cache(maxsize=1)
def load_tenants_config() -> Dict[str, Any]:
    p = _ROOT / "config" / "tenants_v1.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"tenants": [], "default_tenant_id": "default"}


@lru_cache(maxsize=1)
def load_kri_thresholds() -> Dict[str, Any]:
    # v2.7 审计修复：坏文件不再炸掉 capabilities/平台中枢
    p = _ROOT / "config" / "kri_thresholds_v1.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (json.JSONDecodeError, OSError):
        return {}


@lru_cache(maxsize=1)
def load_model_registry() -> Dict[str, Any]:
    p = _ROOT / "config" / "model_registry_v1.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"active_model_id": "erm-rules-v2.0.0-intl", "models": []}


def stable_enterprise_id(tenant_id: str, company_name: str) -> str:
    raw = f"{tenant_id}|{(company_name or '').strip().lower()}"
    return "ent-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def unified_risk_id(enterprise_id: str, dimension: str, index: int = 0) -> str:
    dim = (dimension or "general").strip().lower()[:40]
    return f"risk-{enterprise_id}-{dim}-{index}"


def tenant_from_session(session: dict) -> str:
    tid = str((session or {}).get("erm_tenant_id") or "").strip()
    if tid:
        return tid
    return str(load_tenants_config().get("default_tenant_id") or "cir-sentinel")


def set_tenant_session(session: dict, tenant_id: str, user=None) -> str:
    """v2.8 A3：切换租户受账号绑定约束（users.json "tenants":[...]，admin 不限）。"""
    cfg = load_tenants_config()
    allowed = {t["id"] for t in cfg.get("tenants") or []}
    tid = (tenant_id or "").strip()
    if tid not in allowed:
        tid = str(cfg.get("default_tenant_id") or "cir-sentinel")
    if user is not None:
        from erm_auth import user_allowed_tenants

        binding = user_allowed_tenants(user)
        if binding is not None and tid not in binding:
            tid = binding[0]  # 越权切换回退到第一个授权租户
    session["erm_tenant_id"] = tid
    return tid


def append_governance_audit(action: str, entity_type: str, entity_id: str, detail: dict, actor: str = "") -> None:
    _DATA.mkdir(parents=True, exist_ok=True)
    row = {
        "id": str(uuid.uuid4())[:12],
        "at": _now().isoformat(),
        "actor": actor or "system",
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "detail": detail or {},
    }
    with open(_AUDIT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def list_governance_audit(limit: int = 40) -> List[dict]:
    if not _AUDIT_FILE.is_file():
        return []
    lines = _AUDIT_FILE.read_text(encoding="utf-8").strip().splitlines()
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return list(reversed(out))


def sso_status() -> Dict[str, Any]:
    oidc = bool((os.environ.get("ERM_OIDC_ISSUER") or "").strip())
    oidc_client = bool((os.environ.get("ERM_OIDC_CLIENT_ID") or "").strip())
    jwt = bool((os.environ.get("ERM_JWT_SECRET") or os.environ.get("ENTERPRISE_RISK_JWT_SECRET") or "").strip())
    mode = (os.environ.get("ERM_AUTH_MODE") or "on").strip().lower()
    return {
        "auth_mode": mode,
        "sso_recommended": True,
        "oidc_configured": oidc and oidc_client,
        "jwt_bearer_configured": jwt,
        "password_login": mode not in ("off", "false", "0"),
        "login_url": "/login",
        "note": "生产建议启用 OIDC（ERM_OIDC_ISSUER / ERM_OIDC_CLIENT_ID）并以 JWT 对接企业 IdP",
    }


def insurance_public_base() -> str:
    return (os.environ.get("ERM_INSURANCE_PUBLIC_URL") or "https://sentinel-risk.cn/insurance").rstrip("/")


def insurance_catalog_meta() -> Dict[str, Any]:
    try:
        from erm_insurance_mapping import load_mapping_config

        cfg = load_mapping_config()
        dims = cfg.get("dimensions") or {}
        lines = set()
        for row in dims.values():
            for ln in row.get("candidate_insurance_lines") or []:
                lines.add(str(ln))
        return {
            "mapping_version": cfg.get("mapping_version", "v1"),
            "dimension_count": len(dims),
            "distinct_insurance_lines": len(lines),
            "catalog_target_lines": 28,
            "catalog_coverage_pct": round(min(100.0, len(lines) / 28.0 * 100.0), 1) if lines else 0.0,
        }
    except Exception as exc:
        return {"error": str(exc)[:200], "catalog_target_lines": 28}


def insurance_deep_link(record_id: str = "", company: str = "", risk_id: str = "") -> str:
    base = insurance_public_base()
    q = []
    if record_id:
        q.append(f"erm_record_id={record_id}")
    if company:
        q.append(f"company={urllib.parse.quote(company)}")
    if risk_id:
        q.append(f"risk_id={urllib.parse.quote(risk_id)}")
    qs = "&".join(q)
    return f"{base}/" + (f"?{qs}" if qs else "")


def group_roll_up(records: List[dict], tenant_id: str) -> Dict[str, Any]:
    scoped = []
    for r in records or []:
        tid = str(r.get("tenant_id") or load_tenants_config().get("default_tenant_id"))
        if tid == tenant_id:
            scoped.append(r)
    by_ent: Dict[str, List[dict]] = {}
    for r in scoped:
        eid = r.get("enterprise_id") or stable_enterprise_id(tenant_id, r.get("company_name") or "")
        by_ent.setdefault(eid, []).append(r)
    entities = []
    for eid, rows in by_ent.items():
        rows.sort(key=lambda x: x.get("assessed_at") or "", reverse=True)
        latest = rows[0]
        scores = [x.get("overall_score") for x in rows if x.get("overall_score") is not None]
        entities.append({
            "enterprise_id": eid,
            "company_name": latest.get("company_name"),
            "assessment_count": len(rows),
            "latest_score": latest.get("overall_score"),
            "latest_level": latest.get("overall_level"),
            "avg_score": round(sum(scores) / len(scores), 2) if scores else None,
            "latest_record_id": latest.get("id"),
        })
    entities.sort(key=lambda x: (x.get("latest_score") or 0), reverse=True)
    return {
        "tenant_id": tenant_id,
        "enterprise_count": len(entities),
        "assessment_count": len(scoped),
        "entities": entities[:50],
    }


def kri_ops_evaluate(assessment: dict, thresholds: Optional[dict] = None) -> Dict[str, Any]:
    th = thresholds or load_kri_thresholds()
    defs = th.get("defaults") or {}
    analytics = (assessment or {}).get("analytics") or {}
    score = float((assessment or {}).get("overall_score") or 0)
    kri = analytics.get("kri_dashboard") or {}
    health = kri.get("health_score")
    grey = (kri.get("summary") or {}).get("grey", 0)
    level = "ok"
    msgs = []
    if score >= float(defs.get("overall_score_critical", 3.2)):
        level = "critical"
        msgs.append("综合评分超过严重阈值")
    elif score >= float(defs.get("overall_score_warn", 2.8)):
        level = "warn"
        msgs.append("综合评分超过预警阈值")
    if health is not None and health <= float(defs.get("kri_health_critical", 50)):
        level = "critical"
        msgs.append("KRI 健康度低于严重线")
    elif health is not None and health <= float(defs.get("kri_health_warn", 65)):
        if level == "ok":
            level = "warn"
        msgs.append("KRI 健康度偏低")
    if grey and int(grey) > int(defs.get("grey_kri_max", 8)):
        if level == "ok":
            level = "warn"
        msgs.append("灰色 KRI 指标过多")
    return {"status": level, "messages": msgs, "thresholds": defs, "sla_days": th.get("sla_days") or {}}


def enrich_history_metadata(record: dict, tenant_id: str, actor: str = "") -> dict:
    company = record.get("company_name") or ""
    eid = stable_enterprise_id(tenant_id, company)
    record["tenant_id"] = tenant_id
    record["enterprise_id"] = eid
    reg = load_model_registry()
    record["model_version"] = reg.get("active_model_id")
    asm = record.get("assessment") if isinstance(record.get("assessment"), dict) else {}
    asm.setdefault("platform_meta", {})
    asm["platform_meta"].update({
        "tenant_id": tenant_id,
        "enterprise_id": eid,
        "model_version": record["model_version"],
    })
    record["assessment"] = asm
    append_governance_audit(
        "assessment.saved",
        "assessment_version",
        str(record.get("id") or ""),
        {"company": company, "tenant_id": tenant_id, "model_version": record["model_version"]},
        actor=actor,
    )
    return record


def build_platform_capabilities(user: Optional[Any] = None) -> Dict[str, Any]:
    from data_external_risk import provider_status
    from erm_riskos3_adapter import probe_riskos3
    from erm_store import storage_status

    try:
        ext = provider_status()
    except Exception as exc:
        ext = {"connected": False, "note": str(exc)[:200]}
    riskos3 = probe_riskos3()
    store = storage_status()
    reg = load_model_registry()
    ins = insurance_catalog_meta()
    return {
        "rules_engine": {
            "label": "规则评估引擎",
            "model_version": reg.get("active_model_id"),
            "methodology": ["ISO 31000", "COSO ERM 2017", "TCFD"],
            "api": ["/api/assess", "/api/assess/async", "/api/assess/diff"],
        },
        "quant_apis": {
            "label": "量化分析 API",
            "endpoints": [
                {"path": "/api/quant", "method": "POST", "desc": "蒙特卡洛/敏感性/贝叶斯"},
                {"path": "/api/scenario", "method": "POST", "desc": "TCFD 情景"},
                {"path": "/api/kpi/timeseries", "method": "GET", "desc": "KRI 长期趋势"},
            ],
            "dashboard_section": "#sec-quant",
        },
        "external_evidence": {
            "label": "外部司法/信用证据",
            "provider": ext,
            "api": ["/api/external-risk", "/api/external-risk/demo-feed"],
            "data_entry_action": "lookupExternalRisk",
        },
        "riskos3_bridge": {
            "label": "RiskOS3 规范桥",
            "status": riskos3,
            "api": [
                "/api/bridge/riskos3/status",
                "/api/bridge/riskos3/canonical/<record_id>",
                "/api/phase1/closure/<record_id>",
            ],
        },
        "insurance_bridge": {
            "label": "保险 · 28 险种闭环",
            "public_url": insurance_public_base(),
            "mapping": ins,
            "api": [
                "/api/risks/<risk_id>/transfer-assessment",
                "/api/risks/<risk_id>/risk-financing-input",
                "/api/risks/<risk_id>/risk-financing-strategies",
            ],
            "deep_link_template": insurance_deep_link("{record_id}", "{company}", "{risk_id}"),
        },
        "storage": store,
        "sso": sso_status(),
        "governance": {
            "model_registry": reg,
            "audit_log_entries": len(list_governance_audit(500)),
        },
        "tenant": {
            "config": load_tenants_config(),
            "current": tenant_from_session({}) if user is None else None,
        },
        "kri_ops": {"thresholds": load_kri_thresholds()},
        "emerging_risks": _emerging_risks_capability(),
    }


def _emerging_risks_capability() -> Dict[str, Any]:
    try:
        from erm_emerging_risks import load_geo_climate_config

        standards = load_geo_climate_config().get("methodology") or []
    except Exception:
        standards = []
    return {
        "label": "地缘政治与气候灾害",
        "api": ["/api/analysis/emerging-risks", "/api/analysis/emerging-risks/<record_id>"],
        "standards": standards,
    }
