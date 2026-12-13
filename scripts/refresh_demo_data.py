# -*- coding: utf-8 -*-
"""刷新演示档案（v2.9）——用当前引擎+分析包重算 demo-*，让展示页携带最新能力
（损失量化/新兴风险/场景等），并同步 latest_assessment.json。

用法：
    python scripts/refresh_demo_data.py            # 本地 web_app/data
    python scripts/refresh_demo_data.py --vps      # 在 VPS venv 里跑（同路径）
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))

DATA_DIR = ROOT / "web_app" / "data"
HISTORY_FILE = DATA_DIR / "history.json"
LATEST_FILE = DATA_DIR / "latest_assessment.json"

DEMO_IDS = ("demo-mfg", "demo-chem", "demo-full")


def refresh() -> dict:
    from app import run_assessment_from_form
    from risk_analytics import enrich_assessment_full

    changed = []
    if not HISTORY_FILE.exists():
        return {"ok": False, "error": f"history.json 不存在: {HISTORY_FILE}"}
    db = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    records = db.get("records") if isinstance(db, dict) else db
    for rec in records:
        rid = str(rec.get("id") or "")
        if rid not in DEMO_IDS:
            continue
        asm = rec.get("assessment") if isinstance(rec.get("assessment"), dict) else rec
        form = asm.get("all_raw_data") or {}
        if not form:
            continue
        result = run_assessment_from_form(form)
        analytics = enrich_assessment_full(result, form_stats=asm.get("form_stats"),
                                           basic_info=form.get("企业基本信息") or {})
        # 分数/等级以当前引擎重算（幂等）
        asm["overall_score"] = result.overall_score
        asm["overall_level"] = result.overall_level.value if hasattr(result.overall_level, "value") else str(result.overall_level)
        asm["analytics"] = analytics
        rec["overall_score"] = result.overall_score
        rec["overall_level"] = asm["overall_level"]
        rec["assessment"] = asm
        changed.append({"id": rid, "company": rec.get("company_name"),
                        "score": result.overall_score,
                        "ale_p50": (analytics.get("loss_quantification") or {}).get("total_ale_p50_wan"),
                        "ale_p90": (analytics.get("loss_quantification") or {}).get("total_ale_p90_wan")})

    HISTORY_FILE.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")

    # 同步 latest_assessment.json（桥接/桥面展示）
    if changed and LATEST_FILE.exists():
        latest = json.loads(LATEST_FILE.read_text(encoding="utf-8"))
        lid = str(latest.get("id") or "")
        match = next((r for r in records if r.get("id") == lid), None)
        if match:
            latest["overall_score"] = match.get("overall_score")
            latest["overall_level"] = match.get("overall_level")
            latest["assessment"] = match.get("assessment")
            latest["refreshed_at"] = datetime.now().isoformat()
            tmp = str(LATEST_FILE) + ".tmp"
            LATEST_FILE.write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, LATEST_FILE)

    return {"ok": True, "refreshed": changed}


if __name__ == "__main__":
    out = refresh()
    print(json.dumps(out, ensure_ascii=False, indent=2))
