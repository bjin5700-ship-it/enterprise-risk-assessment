#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CIRI Institute formal PDF — CIRI-CE layout (HTML/Chromium), diagnostic session payload."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from institute_ce_report_render import render_payload_to_pdf


def main():
    if len(sys.argv) < 3:
        print("usage: institute_formal_diagnostic_pdf.py <payload.json> <output.pdf>", file=sys.stderr)
        sys.exit(2)
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    render_payload_to_pdf(payload, out)
    print(json.dumps({"ok": True, "path": str(out), "bytes": out.stat().st_size}))


if __name__ == "__main__":
    main()
