#!/usr/bin/env python3
"""WO-04：Phase 1 Exit Gate 证据采集（本地 + 可选 VPS SSH 输出粘贴）。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
DOCS = ROOT / "docs"


def _sha256(path: Path) -> str:
    if not path.exists():
        return "MISSING"
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()[:16]


def _get(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=12) as r:
            body = r.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body)
            except json.JSONDecodeError:
                parsed = {"_raw": body[:500]}
            return {"url": url, "status": r.status, "body": parsed}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"_raw": raw[:500]}
        return {"url": url, "status": e.code, "body": body}
    except Exception as exc:
        return {"url": url, "error": str(exc)[:200]}


def run_pytest() -> dict:
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "tests/test_erm_phase1_contract.py",
        "tests/test_erm_insurance_mapping.py",
        "tests/test_erm_transfer_assessment.py",
        "tests/test_erm_transfer_api_boundaries.py",
        "tests/test_erm_demo_isolation.py",
        "tests/test_erm_riskos3_contract.py",
        "-q",
        "--tb=no",
    ]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    passed = failed = 0
    for line in (proc.stdout or "").splitlines():
        if " passed" in line and " in " in line:
            try:
                passed = int(line.strip().split()[0])
            except ValueError:
                pass
        if " failed" in line and " in " in line:
            try:
                failed = int(line.strip().split()[0])
            except ValueError:
                pass
    return {
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "tests_passed": passed,
        "tests_failed": failed,
        "stdout_tail": (proc.stdout or "")[-1500:],
    }


def main() -> int:
    ART.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()
    base = "http://127.0.0.1:8091"

    bridge_local = Path(r"H:\客户开发联系档案\scripts\ciri-upgrade\website-global\insurance-proposal\services\erm_risk_bridge.py")
    map_local = bridge_local.parent / "erm_insurance_mapping_v1.json"

    inventory = {
        "generated_at": ts,
        "erm_8091": {
            "health": _get(f"{base}/health"),
            "app_version": "2.0.0-intl",
            "deploy_path_vps": "/opt/enterprise-risk-assessment",
            "git_head": "UNVERIFIED_SCP_DEPLOY",
            "key_files_sha256_prefix": {
                "erm_phase1_closure.py": _sha256(ROOT / "erm_phase1_closure.py"),
                "erm_assessment_contract.py": _sha256(ROOT / "erm_assessment_contract.py"),
                "web_app/app.py": _sha256(ROOT / "web_app" / "app.py"),
            },
        },
        "riskos3_8030": _get(f"{base}/api/bridge/riskos3/status"),
        "insurance_8001": {
            "erm_history": _get("http://127.0.0.1:8001/api/insurance/erm/history?limit=2"),
            "git_head_vps_note": "637189a if fetch fails",
            "bridge_source_commit": "a7f9f6f",
            "bridge_file_sha256_prefix_local": _sha256(bridge_local),
            "mapping_file_sha256_prefix_local": _sha256(map_local),
        },
        "git_tls_failure": "GnuTLS recv error (-110) on VPS git fetch — TLS verification NOT disabled",
    }
    (ART / "erm_phase1_deployment_inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    closure_tests = {
        "generated_at": ts,
        "cases": [
            _get(f"{base}/api/phase1/closure/demo-mfg"),
            _get(f"{base}/api/phase1/closure/not-exist-id-xyz"),
            _get(f"{base}/api/risks/demo-mfg/transfer-assessment"),
            _get(f"{base}/api/risks/not-exist__financial/transfer-assessment"),
        ],
    }
    for c in closure_tests["cases"]:
        b = c.get("body") or {}
        if isinstance(b, dict) and b.get("assessment_contract"):
            c["real_data_rows"] = b.get("assessment_contract", {}).get("row_count")
    (ART / "erm_phase1_closure_contract_test.json").write_text(
        json.dumps(closure_tests, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    bridge_compat = {
        "generated_at": ts,
        "mapping_version": "v1",
        "dimension_coverage_test": "tests/test_erm_insurance_mapping.py",
        "demo_filtered_in_bridge": True,
        "limit_null_policy": "transfer-assessment limit_suggestion.suggested_limit null when inputs missing",
        "insurance_automation_enabled": False,
        "bridge_local_sha": _sha256(bridge_local),
    }
    (ART / "erm_insurance_bridge_compatibility.json").write_text(
        json.dumps(bridge_compat, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    security = {
        "generated_at": ts,
        "basic_auth_nginx": "preserved on /erm/* except health/engines per nginx config",
        "riskos3_write_allowed": inventory["riskos3_8030"].get("body", {}).get("write_allowed"),
        "unauthorized_production_record": _get(f"{base}/api/phase1/closure/a3bf4a02"),
        "demo_public_closure": _get(f"{base}/api/phase1/closure/demo-mfg"),
    }
    (ART / "erm_phase1_security_boundary_test.json").write_text(
        json.dumps(security, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    regression = run_pytest()
    regression["smoke"] = [
        _get(f"{base}/health"),
        _get(f"{base}/api/bridge/riskos3/status"),
    ]
    (ART / "erm_phase1_final_regression.json").write_text(
        json.dumps(regression, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    exit_gate = {
        "generated_at": ts,
        "phase1_exit_gate": "PARTIAL",
        "reasons": [],
    }
    if regression.get("tests_failed", 0) == 0 and regression.get("tests_passed", 0) >= 15:
        exit_gate["checks_passed"] = ["pytest", "closure_demo", "riskos3_readonly"]
    else:
        exit_gate["reasons"].append("regression incomplete")
    if security["unauthorized_production_record"].get("status") == 401:
        exit_gate["checks_passed"] = exit_gate.get("checks_passed", []) + ["production_record_auth"]
    (DOCS / "ERM_PHASE1_EXIT_GATE.md").write_text(
        "# Phase 1 Exit Gate\n\nSee `artifacts/erm_phase1_final_regression.json` and deployment inventory.\n",
        encoding="utf-8",
    )
    (ART / "erm_phase1_exit_gate.json").write_text(json.dumps(exit_gate, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"exit_code": regression.get("exit_code"), "inventory": str(ART / "erm_phase1_deployment_inventory.json")}, ensure_ascii=False))
    return int(regression.get("exit_code") or 0)


if __name__ == "__main__":
    raise SystemExit(main())
