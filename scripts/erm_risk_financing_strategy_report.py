#!/usr/bin/env python3
"""生成 Task 2 验收产物 artifacts/erm_risk_financing_strategy_tests.json"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erm_risk_financing import STRATEGY_IDS, build_risk_financing_strategies

SAMPLES = [
    {
        "case": "financial_high_inherent",
        "record": {
            "id": "st1",
            "company_name": "样例企业",
            "record_class": "demo",
            "assessed_at": "2026-10-15T00:00:00",
            "assessment": {
                "dimensions": [
                    {
                        "name": "财务风险",
                        "score": 3.6,
                        "findings": ["流动性偏紧"],
                        "control_measures": ["月度现金流会议"],
                    },
                ],
            },
        },
        "risk_id": "st1__financial",
        "dim_slug": "financial",
    },
    {
        "case": "unmapped_dimension",
        "record": {
            "id": "st2",
            "company_name": "样例B",
            "assessment": {"dimensions": [{"name": "自定义未知维度", "score": 2.0}]},
        },
        "risk_id": "st2__custom",
        "dim_slug": "custom",
    },
]


def main() -> None:
    cases = []
    for s in SAMPLES:
        out = build_risk_financing_strategies(
            s["record"], risk_id=s["risk_id"], dim_slug=s.get("dim_slug")
        )
        by_id = {x["strategy_id"]: x["applicability_status"] for x in out["strategies"]}
        cases.append(
            {
                "case": s["case"],
                "risk_id": s["risk_id"],
                "strategy_statuses": by_id,
                "ranking_status": out["ranking"]["ranking_status"],
                "all_four_strategies": all(sid in by_id for sid in STRATEGY_IDS),
            }
        )
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine_version": "phase2-strategy-v1",
        "cases": cases,
    }
    path = ROOT / "artifacts" / "erm_risk_financing_strategy_tests.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"written": str(path), "cases": len(cases)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
