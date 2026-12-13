#!/usr/bin/env python3
"""生成 Task 1 验收产物 artifacts/erm_risk_financing_input_validation.json"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erm_risk_financing_contract import build_and_validate, validate_risk_financing_input

ART = ROOT / "artifacts"
ART.mkdir(exist_ok=True)

SAMPLES = [
    {
        "name": "dimension_with_score",
        "record": {
            "id": "t-fin-1",
            "company_name": "样例制造",
            "record_class": "demo",
            "assessed_at": "2026-10-15T00:00:00",
            "assessment": {
                "dimensions": [
                    {"name": "财务风险", "score": 3.2, "findings": ["流动性监测偏弱"]},
                ],
            },
        },
        "risk_id": "t-fin-1__financial",
        "dim_slug": "financial",
    },
    {
        "name": "missing_score",
        "record": {
            "id": "t-fin-2",
            "company_name": "样例化工",
            "record_class": "production",
            "assessment": {"dimensions": [{"name": "合规风险", "score": None}]},
        },
        "risk_id": "t-fin-2__legal_compliance",
        "dim_slug": "legal_compliance",
    },
]


def main() -> None:
    cases = []
    for s in SAMPLES:
        payload, report = build_and_validate(
            s["record"], risk_id=s["risk_id"], dim_slug=s.get("dim_slug")
        )
        cases.append(
            {
                "case": s["name"],
                "risk_id": s["risk_id"],
                "validation_status": report.get("validation_status"),
                "errors": report.get("errors"),
                "warnings": report.get("warnings"),
                "assessment_status": payload.get("assessment_status"),
                "optional_quality": payload.get("optional", {}).get("gross_loss_estimate", {}).get("quality"),
            }
        )

    bad = {
        "enterprise_id": "x",
        "risk_id": "x__financial",
        "assessment_id": "x",
        "risk_dimension": "财务风险",
        "inherent_risk": 100.0,
        "control_effectiveness": {},
        "residual_risk": None,
        "evidence_refs": [],
        "assessment_timestamp": None,
        "rule_version": "v1",
        "record_class": "demo",
        "assessment_status": "complete",
        "source": "erm_8091",
        "optional": {
            "gross_loss_estimate": {
                "value": 100.0,
                "quality": "estimated",
                "method": "score_proxy",
                "loss_type": "unknown",
            },
            "existing_insurance": {"aggregate_limit": 1e6, "quality": "unknown"},
        },
    }
    bad_report = validate_risk_financing_input(bad)
    cases.append(
        {
            "case": "negative_inherent_equals_loss",
            "validation_status": bad_report.get("validation_status"),
            "errors": bad_report.get("errors"),
        }
    )

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "contract": "phase2-risk-financing-input-v1",
        "cases": cases,
        "summary": {
            "passed": sum(1 for c in cases if c.get("validation_status", "").startswith("pass")),
            "total": len(cases),
        },
    }
    path = ART / "erm_risk_financing_input_validation.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"written": str(path), "summary": out["summary"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
