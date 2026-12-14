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
    # v2.11：走 erm_store（PG 主存 / JSON 降级自动切换）——此前直写 history.json，
    # 在 PG 后端的生产上刷新的是无人读取的旧文件
    from app import run_assessment_from_form
    from erm_store import backend_name, get_assessment, upsert_assessment
    from risk_analytics import enrich_assessment_full

    changed = []
    for rid in DEMO_IDS:
        rec = get_assessment(rid)
        if not rec:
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
        rec["assessment"] = asm
        rec["overall_score"] = result.overall_score
        rec["overall_level"] = asm["overall_level"]
        upsert_assessment(rec)
        changed.append({"id": rid, "company": rec.get("company_name"),
                        "score": result.overall_score,
                        "ale_p50": (analytics.get("loss_quantification") or {}).get("total_ale_p50_wan"),
                        "ale_p90": (analytics.get("loss_quantification") or {}).get("total_ale_p90_wan")})

    # 同步 latest_assessment.json（桥接/桥面展示，本地文件仅作桥面缓存）
    if changed and LATEST_FILE.exists():
        latest = json.loads(LATEST_FILE.read_text(encoding="utf-8"))
        lid = str(latest.get("id") or "")
        match = next((c for c in changed if c.get("id") == lid), None)
        if match:
            rec = get_assessment(lid) or {}
            latest["overall_score"] = rec.get("overall_score")
            latest["overall_level"] = rec.get("overall_level")
            latest["assessment"] = rec.get("assessment")
            latest["refreshed_at"] = datetime.now().isoformat()
            tmp = str(LATEST_FILE) + ".tmp"
            LATEST_FILE.write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, LATEST_FILE)

    return {"ok": True, "backend": backend_name(), "changed": changed}

if __name__ == "__main__":
    out = refresh()
    print(json.dumps(out, ensure_ascii=False, indent=2))
