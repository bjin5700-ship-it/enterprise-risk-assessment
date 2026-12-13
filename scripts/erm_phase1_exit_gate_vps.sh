#!/bin/bash
set -e
ROOT=/opt/enterprise-risk-assessment
ART=$ROOT/artifacts
mkdir -p "$ART"
sha() { sha256sum "$1" 2>/dev/null | awk '{print $1}' | cut -c1-16; }

python3 <<'PY'
import json, urllib.request, hashlib, subprocess
from datetime import datetime, timezone
from pathlib import Path

def get(url):
    try:
        with urllib.request.urlopen(url, timeout=12) as r:
            b = r.read().decode()
            try: body = json.loads(b)
            except: body = {"_raw": b[:300]}
            return {"url": url, "status": r.status, "body": body}
    except Exception as e:
        try:
            if hasattr(e, 'read'):
                return {"url": url, "status": e.code, "body": json.loads(e.read().decode())}
        except Exception:
            pass
        return {"url": url, "error": str(e)[:200]}

def sha(p):
    p = Path(p)
    if not p.exists(): return "MISSING"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]

ts = datetime.now(timezone.utc).isoformat()
base = "http://127.0.0.1:8091"
inv = {
  "generated_at": ts,
  "erm_8091": {"health": get(f"{base}/health"), "files": {
    "erm_phase1_closure.py": sha("/opt/enterprise-risk-assessment/erm_phase1_closure.py"),
    "erm_risk_bridge_vps": sha("/opt/insurance-proposal/services/erm_risk_bridge.py"),
    "erm_insurance_mapping_v1": sha("/opt/insurance-proposal/services/erm_insurance_mapping_v1.json"),
  }},
  "riskos3": get(f"{base}/api/bridge/riskos3/status"),
  "insurance_history": get("http://127.0.0.1:8001/api/insurance/erm/history?limit=2"),
  "insurance_git_head": subprocess.check_output(["git","-C","/opt/insurance-proposal","rev-parse","--short","HEAD"], text=True).strip(),
}
Path("/opt/enterprise-risk-assessment/artifacts/erm_phase1_deployment_inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2), encoding="utf-8")

cases = [
  get(f"{base}/api/phase1/closure/demo-mfg"),
  get(f"{base}/api/phase1/closure/not-exist-id-xyz"),
  get(f"{base}/api/phase1/closure/a3bf4a02"),
  get(f"{base}/api/risks/demo-mfg/transfer-assessment"),
]
Path("/opt/enterprise-risk-assessment/artifacts/erm_phase1_closure_contract_test.json").write_text(json.dumps({"generated_at": ts, "cases": cases}, ensure_ascii=False, indent=2), encoding="utf-8")
print("ok", inv["insurance_git_head"], inv["erm_8091"]["files"])
PY
