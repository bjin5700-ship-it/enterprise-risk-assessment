#!/usr/bin/env python3
"""用 openpyxl 写入官方模板后评估并导出 PDF。"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

import openpyxl

ROOT = Path("/opt/enterprise-risk-assessment")
TEMPLATE = ROOT / "企业风险信息搜集表_20260815_165955.xlsx"
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
COMPANY = "哨兵演示科技股份有限公司（ERM实测）"

# (字段名子串, 填入值)
RULES: list[tuple[str, object]] = [
    ("企业名称", COMPANY),
    ("所属行业", "制造业"),
    ("主营业务", "精密零部件与工业控制系统"),
    ("员工总数", 680),
    ("企业地址", "江苏省苏州市工业园区"),
    ("年营业额", 42000),
    ("资产总额", 58000),
    ("资产负债率", 72),
    ("流动比率", 1.05),
    ("速动比率", 0.82),
    ("净利率", 4.2),
    ("毛利率", 18.5),
    ("净资产收益率ROE", 8.1),
    ("经营性现金流净额", -320),
    ("自由现金流", -510),
    ("利息保障倍数", 1.8),
    ("短期借款占比", 58),
    ("连续三年亏损", "否"),
    ("债务违约", "否"),
    ("前五大客户收入占比", 62),
    ("最大单一客户占比", 28),
    ("前五大供应商采购占比", 55),
    ("近三年营业收入增长率", 3.5),
    ("产能利用率", 78),
    ("工伤事故", 1),
    ("死亡事故", 0),
    ("持证率", 92),
    ("行政处罚", "有"),
    ("诉讼", 2),
    ("可能性", 4),
    ("影响", 4),
]


def fill_workbook(path: Path) -> None:
    wb = openpyxl.load_workbook(path)
    for ws in wb.worksheets:
        if ws.title == "综合评估":
            continue
        for row in ws.iter_rows(min_row=5, max_row=ws.max_row):
            if len(row) < 6:
                continue
            name = row[1].value
            if not name or not isinstance(name, str):
                continue
            name = name.strip()
            for key, val in RULES:
                if key in name:
                    row[5].value = val
                    break
    wb.save(path)
    wb.close()


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))

    filled = ROOT / "exports" / f"ERM实测_{STAMP}_填报表.xlsx"
    filled.parent.mkdir(parents=True, exist_ok=True)
    import shutil

    shutil.copy2(TEMPLATE, filled)
    fill_workbook(filled)

    from web_app.app import (
        compute_form_stats,
        get_template_fields,
        import_excel_file,
        run_assessment_from_form,
        validate_form_data,
    )
    from report_pdf import PDFReportGenerator
    from solution_generator import generate_solution_report

    form_data = import_excel_file(str(filled))
    template = get_template_fields()
    stats = compute_form_stats(form_data, template)
    errors, warnings = validate_form_data(form_data, template)

    print("completion_pct:", stats.get("completion_pct"), "key_pct:", stats.get("key_completion_pct"))
    if errors:
        print("errors:", errors)
    if warnings:
        print("warnings:", warnings[:3], "...")

    result = run_assessment_from_form(form_data)
    print("overall_score:", result.overall_score, "level:", result.overall_level)

    report_pdf = ROOT / "exports" / f"ERM实测_{STAMP}_评估报告.pdf"
    PDFReportGenerator(result, str(report_pdf)).generate()

    solution_docx = ROOT / "exports" / f"ERM实测_{STAMP}_解决方案.docx"
    generate_solution_report(result, str(solution_docx))

    solution_pdf = ROOT / "exports" / f"ERM实测_{STAMP}_解决方案.pdf"
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from reportlab.lib.styles import getSampleStyleSheet

    fp = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
    if Path(fp).exists():
        pdfmetrics.registerFont(TTFont("CN", fp))
        fn = "CN"
    else:
        fn = "Helvetica"
    doc = SimpleDocTemplate(str(solution_pdf), pagesize=A4)
    st = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{COMPANY}</b>", st["Title"]),
        Spacer(1, 8),
        Paragraph(f"综合风险：{result.overall_level}（{result.overall_score}）", st["Normal"]),
        Spacer(1, 8),
        Paragraph("以下为系统生成的重点维度与发现（完整行动项见 Word 版）：", st["Normal"]),
    ]
    for dim in sorted(result.dimensions.values(), key=lambda d: d.score, reverse=True)[:8]:
        if dim.score < 1.5 and not dim.findings:
            continue
        story.append(Paragraph(f"<b>{dim.name}</b> — 得分 {dim.score}", st["Normal"]))
        for f in (dim.findings or [])[:3]:
            story.append(Paragraph(f"• {f}", st["Normal"]))
        story.append(Spacer(1, 4))
    doc.build(story)

    print("filled_xlsx:", filled)
    print("report_pdf:", report_pdf)
    print("solution_pdf:", solution_pdf)
    print("solution_docx:", solution_docx)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
