#!/usr/bin/env python3
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path("/opt/enterprise-risk-assessment")
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

hist_path = ROOT / "web_app/data/history.json"
records = json.loads(hist_path.read_text(encoding="utf-8"))
if isinstance(records, dict):
    records = list(records.values())

# pick richest production-like record
best = None
best_score = -1
for r in records:
    if not isinstance(r, dict):
        continue
    fd = r.get("form_data") or r.get("payload", {}).get("form_data")
    if not fd:
        continue
    n = sum(1 for sh in fd.values() for v in sh.values() if str(v).strip())
    if n > best_score:
        best_score = n
        best = r

if not best:
    print("NO_FORM_DATA_IN_HISTORY")
    sys.exit(1)

form_data = best.get("form_data") or best["payload"]["form_data"]
company = best.get("company_name") or form_data.get("企业基本信息", {}).get("企业名称", "ERM历史复评")
company = f"{company}（ERM实测复跑）"
if "企业基本信息" in form_data:
    form_data["企业基本信息"]["企业名称"] = company

from web_app.app import compute_form_stats, get_template_fields, run_assessment_from_form
from report_pdf import PDFReportGenerator
from solution_generator import generate_solution_report

template = get_template_fields()
stats = compute_form_stats(form_data, template)
result = run_assessment_from_form(form_data)

EXPORT = ROOT / "exports"
EXPORT.mkdir(exist_ok=True)
report_pdf = EXPORT / f"ERM实测_{STAMP}_评估报告.pdf"
PDFReportGenerator(result, str(report_pdf)).generate()
solution_docx = EXPORT / f"ERM实测_{STAMP}_解决方案.docx"
generate_solution_report(result, str(solution_docx))

solution_pdf = EXPORT / f"ERM实测_{STAMP}_解决方案.pdf"
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.styles import getSampleStyleSheet

font_path = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
if Path(font_path).exists():
    pdfmetrics.registerFont(TTFont("CN", font_path))
    fn = "CN"
else:
    fn = "Helvetica"
doc = SimpleDocTemplate(str(solution_pdf), pagesize=A4)
styles = getSampleStyleSheet()
story = [Paragraph(f"<b>{company}</b> — 风险解决方案摘要", styles["Title"]), Spacer(1, 10)]
story.append(Paragraph(f"综合：{result.overall_level} / {result.overall_score}", styles["Normal"]))
for dim in sorted(result.dimensions.values(), key=lambda d: d.score, reverse=True)[:6]:
    story.append(Paragraph(f"<b>{dim.name}</b> {dim.score}", styles["Normal"]))
    for f in (dim.findings or [])[:2]:
        story.append(Paragraph(f"• {f}", styles["Normal"]))
doc.build(story)

print("company", company)
print("filled_fields_est", best_score)
print("completion_pct", stats.get("completion_pct"), "key_pct", stats.get("key_completion_pct"))
print("overall_score", result.overall_score, "level", result.overall_level)
print("report_pdf", report_pdf)
print("solution_pdf", solution_pdf)
print("solution_docx", solution_docx)
