# -*- coding: utf-8 -*-
"""KRI 外部直推通道（v2.8 B8）——ERP/BI/风控系统 webhook 推送 KPI 实测值。

POST /api/integrations/kri/push（X-ERM-Token 守卫，同 bridge 口径）：
{
  "company_name": "…",
  "source": "ERP",
  "values": [{"kri": "资产负债率(%)", "value": 71.2, "ts": "2026-12-13T00:00:00"}, …]
}

处理：阈值评估（config/kri_thresholds_v1.json 优先，缺省用 KRI_FIELD_MAP 目标档）
→ 告警行返回 → 追加 kpi_timeseries（kri_push 快照），供趋势与预警中心消费。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from risk_kri import KRI_FIELD_MAP
from risk_timeseries import DEFAULT_PATH, load_timeseries_db, save_timeseries_db, _company_key

VERSION = "kri-intake-v1"
MAX_VALUES_PER_PUSH = 50


def _target_of(kri_field: str) -> Optional[tuple]:
    for row in KRI_FIELD_MAP:
        if row[1] == kri_field:
            target = str(row[4] or "")
            direction = row[5] or "lower"
            num = None
            for ch in target.replace("≤", "").replace("≥", "").replace("%", "").strip():
                if ch.isdigit() or ch == ".":
                    num = (num or "") + ch
                elif num:
                    break
            try:
                return (float(num), direction)
            except (TypeError, ValueError):
                return None
    return None


def evaluate_value(kri_field: str, value: float, thresholds_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """单值评估：red/amber 阈值取配置覆盖，否则按目标档近似（目标值=amber，×1.4=red）。"""
    cfg = thresholds_cfg.get(kri_field) if isinstance(thresholds_cfg, dict) else None
    direction = "lower"
    if isinstance(cfg, dict):
        red = cfg.get("red")
        amber = cfg.get("amber")
        direction = cfg.get("direction") or direction
    else:
        t = _target_of(kri_field)
        if not t:
            return {"kri": kri_field, "value": value, "status": "unknown", "note": "无目标档/阈值配置"}
        target, direction = t
        amber, red = target, target * 1.4
        if direction == "higher":
            amber, red = target, target * 0.6

    def breach(th, is_red):
        if th is None:
            return False
        if direction == "lower":
            return value >= th
        return value <= th

    if breach(red, True):
        status = "red"
    elif breach(amber, False):
        status = "amber"
    else:
        status = "green"
    return {"kri": kri_field, "value": value, "status": status,
            "threshold_red": red, "threshold_amber": amber, "direction": direction}


def record_kri_push(company_name: str, values: List[Dict[str, Any]],
                    source: str = "external", path: Optional[str] = None) -> Dict[str, Any]:
    """评估 + 落时序 + 返回告警。"""
    company_name = (company_name or "").strip()
    if not company_name:
        return {"ok": False, "error": "company_name 必填"}
    if not values or len(values) > MAX_VALUES_PER_PUSH:
        return {"ok": False, "error": f"values 需 1–{MAX_VALUES_PER_PUSH} 条"}

    from erm_platform_hub import load_kri_thresholds
    thresholds_cfg = load_kri_thresholds() or {}

    alerts: List[Dict[str, Any]] = []
    clean: List[Dict[str, Any]] = []
    for v in values[:MAX_VALUES_PER_PUSH]:
        kri = str((v or {}).get("kri") or "").strip()
        try:
            value = float((v or {}).get("value"))
        except (TypeError, ValueError):
            continue
        if not kri:
            continue
        ev = evaluate_value(kri, value, thresholds_cfg)
        clean.append({"kri": kri, "value": value, "ts": str((v or {}).get("ts") or datetime.now().isoformat())})
        if ev["status"] in ("amber", "red"):
            alerts.append(ev)

    snapshot = {
        "id": "push-" + uuid.uuid4().hex[:12],
        "assessed_at": datetime.now().isoformat(),
        "source": source,
        "push_values": clean,
        "kpi_alerts": alerts,
        "company_name": company_name,
    }
    key = _company_key(company_name)
    db = load_timeseries_db(path or DEFAULT_PATH)
    entry = db.setdefault(key, {"company_name": company_name, "snapshots": []})
    entry["snapshots"].insert(0, snapshot)
    entry["snapshots"] = entry["snapshots"][:48]
    entry["updated_at"] = datetime.now().isoformat()
    save_timeseries_db(db, path or DEFAULT_PATH)

    return {
        "ok": True,
        "version": VERSION,
        "company_name": company_name,
        "accepted": len(clean),
        "alerts": alerts,
        "health_note": f"{len(alerts)} 项 KRI 越限（amber/red），已写入时序库",
    }
