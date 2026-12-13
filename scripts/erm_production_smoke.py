#!/usr/bin/env python3
# -*- coding: utf-8
"""ERM 产线冒烟：平台能力 + 桥接 + WO-05（可对本机或 VPS localhost 运行）。"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

BASE = (os.environ.get("ERM_SMOKE_BASE") or "http://127.0.0.1:8091").rstrip("/")


def get(path: str):
    req = urllib.request.Request(BASE + path, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def main() -> int:
    checks = []
    for path, key in [
        ("/health", "ok"),
        ("/api/platform/capabilities", "capabilities"),
        ("/api/bridge/riskos3/status", "reachable"),
        ("/api/engines", "template"),
        ("/api/platform/capabilities", "capabilities"),
    ]:
        try:
            code, body = get(path)
            ok = code == 200 and (body.get(key) is not None or body.get("ok"))
            checks.append((path, ok, ""))
        except Exception as exc:
            checks.append((path, False, str(exc)[:120]))

    failed = [c for c in checks if not c[1]]
    print("ERM_SMOKE_BASE", BASE)
    for path, ok, err in checks:
        print(f"{'PASS' if ok else 'FAIL'} {path}" + (f" — {err}" if err else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
