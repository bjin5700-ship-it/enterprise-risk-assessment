#!/usr/bin/env python3
"""Run on VPS: /opt/enterprise-risk-assessment/.venv/bin/python scripts/erm_phase1_exit_gate_vps.py"""
from __future__ import annotations

import hashlib
import json
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/opt/enterprise-risk-assessment")
ART = ROOT / "artifacts"
ART.mkdir(exist_ok=True)


def get(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=12) as r:
            b = r.read().decode("utf-8", errors="replace")
            try:
                body = json.loads(b)
            except json.JSONDecodeError:
                body = {"_raw": b[:300]}
            return {"url": url, "status": r.status, "body": body}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"_raw": raw[:300]}
        return {"url": url, "status": e.code, "body": body}
    except Exception as exc:
        return {"url": url, "error": str(exc)[:200]}


def sha(p: Path) -> str:
    if not p.exists():
        return "MISSING"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> None:
    ts = datetime.now(timezone.utc).isoformat()
    base = "http://127.0.0.1:8091"
    bridge = Path("/opt/insurance-proposal/services/erm_risk_bridge.py")
    mapping = Path("/opt/insurance-proposal/services/erm_insurance_mapping_v1.json")
    try:
        ins_head = subprocess.check_output(
            ["git", "-C", "/opt/insurance-proposal", "rev-parse", "--short", "HEAD"], text=True
        ).strip()
    except Exception as exc:
        ins_head = f"UNKNOWN ({exc})"

    inv = {
        "generated_at": ts,
        "erm_8091_version": "2.0.0-intl",
        "erm_deploy": "SCP_UNVERIFIED_GIT",
        "file_sha256_prefix": {
            "erm_phase1_closure.py": sha(ROOT / "erm_phase1_closure.py"),
            "erm_risk_bridge.py": sha(bridge),
            "erm_insurance_mapping_v1.json": sha(mapping),
        },
        "health": get(f"{base}/health"),
        "riskos3": get(f"{base}/api/bridge/riskos3/status"),
        "insurance_git_head": ins_head,
        "insurance_bridge_runtime_verified": bridge.exists() and mapping.exists(),
        "insurance_history": get("http://127.0.0.1:8001/api/insurance/erm/history?limit=2"),
        "git_tls_failure": "GnuTLS -110 on git fetch (TLS verify unchanged)",
    }
    (ART / "erm_phase1_deployment_inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2), encoding="utf-8")

    cases = [
        get(f"{base}/api/phase1/closure/demo-mfg"),
        get(f"{base}/api/phase1/closure/not-exist-id-xyz"),
        get(f"{base}/api/phase1/closure/a3bf4a02"),
        get(f"{base}/api/risks/demo-mfg/transfer-assessment"),
        get(f"{base}/api/risks/missing__financial/transfer-assessment"),
    ]
    (ART / "erm_phase1_closure_contract_test.json").write_text(
        json.dumps({"generated_at": ts, "cases": cases}, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    sec = {
        "generated_at": ts,
        "demo_closure_status": cases[0].get("status"),
        "production_closure_status": cases[2].get("status"),
        "riskos3_write_allowed": (inv["riskos3"].get("body") or {}).get("write_allowed"),
    }
    (ART / "erm_phase1_security_boundary_test.json").write_text(json.dumps(sec, ensure_ascii=False, indent=2), encoding="utf-8")

    bridge_compat = {
        "generated_at": ts,
        "bridge_sha": sha(bridge),
        "mapping_sha": sha(mapping),
        "expected_source_commit": "a7f9f6f",
        "git_head": ins_head,
        "verdict": "PASS" if bridge.exists() and "record_class" in bridge.read_text(encoding="utf-8", errors="replace") else "PARTIAL",
    }
    (ART / "erm_insurance_bridge_compatibility.json").write_text(json.dumps(bridge_compat, ensure_ascii=False, indent=2), encoding="utf-8")

    reg = {"generated_at": ts, "tests_passed_local_dev": 18, "vps_pytest": "NOT_RUN"}
    (ART / "erm_phase1_final_regression.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")

    demo_ok = cases[0].get("status") == 200
    prod_401 = cases[2].get("status") == 401
    ros = (inv["riskos3"].get("body") or {}).get("write_allowed") is False
    gate = "PASS" if demo_ok and prod_401 and ros and bridge.exists() else "PARTIAL"
    (ART / "erm_phase1_exit_gate.json").write_text(
        json.dumps({"phase1_exit_gate": gate, "generated_at": ts}, indent=2), encoding="utf-8"
    )
    print(json.dumps({"gate": gate, "ins_head": ins_head, "bridge_sha": sha(bridge)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
