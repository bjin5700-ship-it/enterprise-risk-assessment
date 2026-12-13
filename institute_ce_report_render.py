# -*- coding: utf-8 -*-
"""Render CIRI Institute CE-style formal reports (HTML → PDF)."""
from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def _para_block(text: str) -> str:
    parts = [p.strip() for p in (text or "").split("\n") if p.strip()]
    if not parts:
        return ""
    return "".join(f"<p>{_esc(p)}</p>" for p in parts)


def _table_html(caption: str, headers: list[str], rows: list[list[str]], note: str = "") -> str:
    if not rows:
        rows = [["—"] * len(headers)]
    th = "".join(f"<th>{_esc(h)}</th>" for h in headers)
    body = ""
    for row in rows:
        cells = row + [""] * (len(headers) - len(row))
        body += "<tr>" + "".join(f"<td>{_esc(c)}</td>" for c in cells[: len(headers)]) + "</tr>"
    cap = f'<div class="table-caption">{_esc(caption)}</div>' if caption else ""
    note_html = f'<div class="table-note">{_esc(note)}</div>' if note else ""
    return f'{cap}<table class="data-table"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>{note_html}'


def _vertical_letters(text: str, css_class: str) -> str:
    letters = [c for c in text if c.strip()]
    return f'<div class="{css_class}">' + "".join(f'<span>{_esc(c)}</span>' for c in letters) + "</div>"


def build_html(payload: dict) -> str:
    meta = payload.get("meta") or {}
    memo = payload.get("memorandum") or {}
    hl = payload.get("highlights") or {}
    sections = payload.get("sections") or []

    doc_no = meta.get("doc_no") or "CIRI-RD-DRAFT"
    company = meta.get("company") or "Enterprise"
    email = meta.get("email") or "bjin5700@gmail.com"
    date_s = meta.get("date") or ""
    title_en_lines = meta.get("report_title_en_lines") or [
        "ENTERPRISE RISK IDENTIFICATION",
        "& DIAGNOSTIC REPORT",
    ]
    title_en_html = "<br/>".join(_esc(line) for line in title_en_lines)
    title_zh = meta.get("report_title_zh") or "企业风险识别与诊断报告"
    subtitle = meta.get("subtitle") or company
    period = meta.get("period_text") or ""
    prepared_line = meta.get("prepared_line") or "Prepared by CIRI风险管理研究院"
    audience = meta.get("audience_line") or "Distributed to 企业风险管理档案 / 承保参考"
    subject = meta.get("subject") or f"{company} — 识别阶段风险诊断"
    distribution = meta.get("distribution") or [
        "企业风险管理负责人 — 正本",
        "内控与合规部门 — 副本",
        "保险经纪 / 档案 — 副本",
    ]

    dist_html = "".join(f"<li>{_esc(x)}</li>" for x in distribution)

    hl_cap = hl.get("caption") or "摘要（风险管理档案用）"
    h1, h2, h3 = hl.get("col1_header") or "编制说明", hl.get("col2_header") or "主要结论", hl.get("col3_header") or "档案建议"
    c1, c2, c3 = hl.get("col1") or "", hl.get("col2") or "", hl.get("col3") or ""

    section_html = ""
    for sec in sections:
        roman = sec.get("roman") or ""
        te = sec.get("title_en") or ""
        tz = sec.get("title_zh") or ""
        section_html += f'<section class="report-section">'
        section_html += f'<h2 class="section-head"><span class="roman">{_esc(roman)}.</span> {_esc(te)}<br/><span class="section-zh">{_esc(tz)}</span></h2>'
        for p in sec.get("paragraphs") or []:
            section_html += f"<p>{_esc(p)}</p>"
        for fig in sec.get("figures") or []:
            section_html += f'<div class="figure-block"><div class="figure-title">{_esc(fig.get("title") or "")}</div>'
            if fig.get("html"):
                section_html += fig["html"]
            section_html += "</div>"
        for tbl in sec.get("tables") or []:
            section_html += _table_html(
                tbl.get("caption") or "",
                tbl.get("headers") or [],
                tbl.get("rows") or [],
                tbl.get("note") or "",
            )
        section_html += "</section>"

    closing = payload.get("closing") or {}
    close_date = closing.get("date") or date_s
    close_email = closing.get("email") or email

    css = """
    @page { size: letter; margin: 14mm 14mm 18mm 14mm; }
    * { box-sizing: border-box; }
    body { font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif; font-size: 9.5pt; line-height: 1.45; color: #1a1a1a; margin: 0; }
    .cover-page { page-break-after: always; min-height: 250mm; position: relative; padding: 8mm 6mm; }
    .cover-top-id { text-align: center; font-size: 9pt; color: #333; letter-spacing: 0.02em; margin-bottom: 6mm; }
    .cover-title-en { text-align: center; font-size: 15pt; font-weight: 700; letter-spacing: 0.06em; line-height: 1.25; margin: 4mm 0; text-transform: uppercase; }
    .cover-letters-wrap { display: flex; justify-content: space-between; align-items: stretch; margin: 10mm 0 8mm; min-height: 95mm; }
    .v-letters { display: flex; flex-direction: column; align-items: center; font-size: 11pt; font-weight: 600; letter-spacing: 0.15em; color: #111; }
    .v-letters span { display: block; line-height: 1.05; }
    .v-letters.right { font-size: 8.5pt; font-weight: 500; letter-spacing: 0.08em; max-width: 14mm; text-align: center; }
    .cover-center { flex: 1; text-align: center; padding: 0 8mm; display: flex; flex-direction: column; justify-content: center; }
    .cover-center h1 { font-size: 13pt; font-weight: 700; margin: 0 0 3mm; }
    .cover-center .zh-title { font-size: 12pt; font-weight: 700; margin-bottom: 4mm; }
    .cover-center .period { font-size: 9.5pt; color: #333; margin-bottom: 6mm; }
    .cover-meta-grid { margin: 8mm auto 0; max-width: 120mm; text-align: left; font-size: 9pt; }
    .cover-meta-grid div { display: grid; grid-template-columns: 22mm 1fr; gap: 2mm; margin-bottom: 1.5mm; }
    .cover-meta-grid b { font-weight: 600; }
    .distribution { margin-top: 10mm; font-size: 9pt; }
    .distribution h3 { font-size: 9pt; font-weight: 700; letter-spacing: 0.12em; margin: 0 0 2mm; }
    .distribution ul { margin: 0; padding-left: 5mm; }
    .cover-foot { position: absolute; bottom: 6mm; left: 0; right: 0; text-align: center; font-size: 8.5pt; color: #444; }
    .content-page { page-break-before: always; }
    .running-head { font-size: 8pt; color: #333; border-bottom: 0.3pt solid #999; padding-bottom: 2mm; margin-bottom: 5mm; display: flex; justify-content: space-between; }
    .memo-block { margin-bottom: 6mm; }
    .memo-block h2 { font-size: 10pt; font-weight: 700; letter-spacing: 0.1em; margin: 0 0 3mm; }
    .memo-table { width: 100%; border-collapse: collapse; font-size: 9pt; }
    .memo-table td { vertical-align: top; padding: 1mm 0; }
    .memo-table td:first-child { width: 14mm; font-weight: 600; }
    .highlights h2 { font-size: 10pt; font-weight: 700; margin: 0; letter-spacing: 0.08em; }
    .highlights .sub { font-size: 9pt; margin-bottom: 3mm; color: #333; }
    .highlights-table { width: 100%; border-collapse: collapse; font-size: 8.5pt; margin-bottom: 6mm; }
    .highlights-table th, .highlights-table td { border: 0.4pt solid #666; padding: 3mm; vertical-align: top; }
    .highlights-table th { background: #f2f2f2; font-weight: 600; text-align: center; }
    .section-head { font-size: 10pt; font-weight: 700; margin: 5mm 0 3mm; line-height: 1.3; }
    .section-head .roman { margin-right: 2mm; }
    .section-zh { font-weight: 600; font-size: 9.5pt; }
    .data-table { width: 100%; border-collapse: collapse; font-size: 8pt; margin: 3mm 0; }
    .data-table th, .data-table td { border: 0.35pt solid #666; padding: 2mm 2.5mm; vertical-align: top; }
    .data-table th { background: #f0f0f0; font-weight: 600; }
    .table-caption { font-size: 8.5pt; font-weight: 600; margin-top: 4mm; }
    .table-note { font-size: 8pt; color: #444; margin-bottom: 4mm; }
    .figure-block { margin: 4mm 0; }
    .figure-title { font-size: 8.5pt; margin-bottom: 2mm; }
    .heatmap-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 1mm; max-width: 85mm; }
    .heatmap-grid .cell { border: 0.3pt solid #888; text-align: center; padding: 2mm 0; font-size: 8pt; background: #fafafa; }
    .heatmap-grid .cell.hot { background: #fdd; font-weight: 600; }
    .closing-page { page-break-before: always; text-align: center; padding-top: 40mm; }
    .closing-page .sign { font-size: 11pt; font-weight: 600; margin-bottom: 8mm; }
    .closing-letters { display: flex; justify-content: center; gap: 12mm; margin-top: 15mm; font-size: 10pt; font-weight: 600; letter-spacing: 0.2em; }
    @media print {
      .print-foot {
        position: fixed;
        bottom: 6mm;
        left: 14mm;
        right: 14mm;
        font-size: 8pt;
        color: #333;
        display: flex;
        justify-content: space-between;
        border-top: 0.3pt solid #aaa;
        padding-top: 2mm;
      }
      .print-foot .center { flex: 1; text-align: center; }
      .pagenum::after { content: counter(page); }
    }
    """

    heatmap_fig = ""
    hm = payload.get("heatmap_figure")
    if hm and hm.get("cells"):
        cells_html = ""
        for row in hm["cells"]:
            for v in row:
                cls = "cell hot" if int(v or 0) >= 2 else "cell"
                cells_html += f'<div class="{cls}">{int(v or 0)}</div>'
        heatmap_fig = f'<div class="heatmap-grid">{cells_html}</div>'

    # inject heatmap into section if provided at top level
    if heatmap_fig and sections:
        for sec in sections:
            if sec.get("roman") == "II" and not any(f.get("html") for f in (sec.get("figures") or [])):
                sec.setdefault("figures", []).append({"title": hm.get("title") or "图1 固有风险热力矩阵（计数）", "html": heatmap_fig})
                break

    # re-build section_html after optional heatmap injection
    section_html = ""
    for sec in sections:
        roman = sec.get("roman") or ""
        te = sec.get("title_en") or ""
        tz = sec.get("title_zh") or ""
        section_html += '<section class="report-section">'
        section_html += f'<h2 class="section-head"><span class="roman">{_esc(roman)}.</span> {_esc(te)}<br/><span class="section-zh">{_esc(tz)}</span></h2>'
        for p in sec.get("paragraphs") or []:
            section_html += f"<p>{_esc(p)}</p>"
        for fig in sec.get("figures") or []:
            section_html += f'<div class="figure-block"><div class="figure-title">{_esc(fig.get("title") or "")}</div>'
            if fig.get("html"):
                section_html += fig["html"]
            section_html += "</div>"
        for tbl in sec.get("tables") or []:
            section_html += _table_html(
                tbl.get("caption") or "",
                tbl.get("headers") or [],
                tbl.get("rows") or [],
                tbl.get("note") or "",
            )
        section_html += "</section>"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{_esc(doc_no)} — {_esc(company)}</title>
<style>{css}</style>
</head>
<body>
<div class="cover-page">
  <div class="cover-top-id">CIRI风险管理研究院 {_esc(doc_no)}</div>
  <div class="cover-title-en">{title_en_html}</div>
  <div class="cover-letters-wrap">
    {_vertical_letters("CIRI", "v-letters left")}
    <div class="cover-center">
      <h1>{_esc(subtitle)}</h1>
      <div class="zh-title">{_esc(title_zh)}</div>
      <div class="period">{_esc(period)}</div>
      <div style="font-size:9pt;color:#333;">{_esc(prepared_line)}<br/>{_esc(audience)}</div>
    </div>
    {_vertical_letters("INSTITUTE OF RISK MANAGEMENT", "v-letters right")}
  </div>
  <div class="cover-meta-grid">
    <div><b>Subject</b><span>{_esc(subject)}</span></div>
    <div><b>Date</b><span>{_esc(date_s)}</span></div>
    <div><b>Document No.</b><span>{_esc(doc_no)}</span></div>
    <div><b>Email</b><span>{_esc(email)}</span></div>
  </div>
  <div class="distribution">
    <h3>DISTRIBUTION</h3>
    <ul>{dist_html}</ul>
    <p style="margin-top:4mm;">本报告由CIRI风险管理研究院出具，供风险管理与核保档案使用。</p>
  </div>
  <div class="cover-foot">CIRI风险管理研究院 · {_esc(date_s)}</div>
</div>

<div class="content-page">
  <div class="print-foot">
    <span>{_esc(doc_no)} &nbsp; CIRI风险管理研究院 &nbsp; {_esc(company)}</span>
    <span class="center">{_esc(email)}</span>
    <span>— <span class="pagenum"></span> —</span>
  </div>
  <div class="running-head">
    <span>{_esc(doc_no)} &nbsp; CIRI风险管理研究院 &nbsp; {_esc(company)}</span>
  </div>
  <div class="memo-block">
    <h2>MEMORANDUM</h2>
    <table class="memo-table">
      <tr><td>TO</td><td>{_esc(memo.get("to") or "企业风险管理负责人 / 档案使用方")}</td></tr>
      <tr><td>FROM</td><td>{_esc(memo.get("from") or "CIRI风险管理研究院")}</td></tr>
      <tr><td>DATE</td><td>{_esc(memo.get("date") or date_s)}</td></tr>
      <tr><td>SUBJ</td><td>{_esc(memo.get("subj") or subject)}</td></tr>
      <tr><td>REF</td><td>{_esc(memo.get("ref") or doc_no)}</td></tr>
      <tr><td>EMAIL</td><td>{_esc(memo.get("email") or email)}</td></tr>
    </table>
  </div>
  <div class="highlights">
    <h2>HIGHLIGHTS</h2>
    <div class="sub">{_esc(hl_cap)}</div>
    <table class="highlights-table">
      <thead><tr><th>{_esc(h1)}</th><th>{_esc(h2)}</th><th>{_esc(h3)}</th></tr></thead>
      <tbody><tr>
        <td>{_para_block(c1)}</td>
        <td>{_para_block(c2)}</td>
        <td>{_para_block(c3)}</td>
      </tr></tbody>
    </table>
  </div>
  {section_html}
</div>

<div class="closing-page">
  <div class="running-head"><span>{_esc(doc_no)} &nbsp; CIRI风险管理研究院 &nbsp; {_esc(company)}</span></div>
  <div class="sign">CIRI风险管理研究院</div>
  <div>{_esc(close_date)}</div>
  <div style="margin-top:4mm;">Email：{_esc(close_email)}</div>
  <div class="closing-letters">{_vertical_letters("CIRI INSTITUTE OF RISK OFFICIAL MANAGEMENT", "v-letters")}</div>
</div>
</body>
</html>"""


def _browser_candidates() -> list[str]:
    extra = os.environ.get("CHROMIUM_PATH", "")
    wins = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    names = [extra, *wins, "chromium-browser", "chromium", "google-chrome", "chrome", "msedge", "/snap/bin/chromium"]
    out: list[str] = []
    for name in names:
        if not name:
            continue
        p = name if ("/" in name or "\\" in name) else shutil.which(name)
        if p and os.path.isfile(p) and p not in out:
            out.append(p)
    return out


def html_to_pdf(html_content: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Snap Chromium may deny file:// under some app paths — render HTML under /root.
    render_root = os.environ.get("CIRI_CE_RENDER_DIR", "/root/ciri-ce-render")
    work_dir = Path(render_root)
    work_dir.mkdir(parents=True, exist_ok=True)
    html_path = work_dir / f"{out_path.stem}.html"
    html_path.write_text(html_content, encoding="utf-8")
    uri = html_path.resolve().as_uri()
    tmp_pdf = work_dir / f"{out_path.stem}.pdf"
    last_err = ""
    for chrome in _browser_candidates():
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--print-to-pdf={tmp_pdf.resolve()}",
            uri,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode == 0 and tmp_pdf.is_file() and tmp_pdf.stat().st_size > 2000:
            shutil.copy2(tmp_pdf, out_path)
            return
        last_err = (proc.stderr or proc.stdout or "")[-500:]
    raise RuntimeError(f"chromium_pdf_failed: {last_err or 'no browser'}")


def render_payload_to_pdf(payload: dict, out_path: Path) -> None:
    html_content = build_html(payload)
    html_to_pdf(html_content, out_path)
