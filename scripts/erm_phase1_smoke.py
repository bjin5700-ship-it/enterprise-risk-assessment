#!/usr/bin/env python3
"""生产只读 smoke（127.0.0.1）。"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"


def get(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return {"url": url, "status": r.status, "body": json.loads(r.read().decode())}
    except Exception as e:
        return {"url": url, "error": str(e)[:200]}


def main() -> None:
    ART.mkdir(exist_ok=True)
    base = "http://127.0.0.1:8091"
    report = {
        "at": datetime.now(timezone.utc).isoformat(),
        "checks": [
            get(f"{base}/health"),
            get(f"{base}/api/bridge/riskos3/status"),
            get(f"{base}/api/history"),
        ],
    }
    (ART / "erm_phase1_readonly_smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
