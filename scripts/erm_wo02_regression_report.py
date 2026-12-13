#!/usr/bin/env python3
"""生成 ERM WO-02 回归报告 JSON。"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
ART.mkdir(exist_ok=True)


def main() -> int:
    cmd = [sys.executable, "-m", "pytest", "tests/test_erm_insurance_mapping.py", "tests/test_erm_transfer_assessment.py", "tests/test_erm_transfer_api_boundaries.py", "tests/test_erm_riskos3_contract.py", "tests/test_erm_demo_isolation.py", "-q", "--tb=no"]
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
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "exit_code": proc.returncode,
        "tests_passed": passed,
        "tests_failed": failed,
        "stdout_tail": (proc.stdout or "")[-2000:],
        "stderr_tail": (proc.stderr or "")[-1000:],
    }
    (ART / "erm_pytest_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    iso = {
        "demo_isolation": "test_erm_demo_isolation.py",
        "transfer_boundaries": "test_erm_transfer_api_boundaries.py",
        "riskos3_contract": "test_erm_riskos3_contract.py",
        "pytest_exit": proc.returncode,
    }
    (ART / "erm_demo_isolation_test.json").write_text(json.dumps(iso, ensure_ascii=False, indent=2), encoding="utf-8")
    (ART / "erm_riskos3_contract_test.json").write_text(json.dumps({"contract_version": "v1", "write_allowed": False, "pytest_exit": proc.returncode}, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
