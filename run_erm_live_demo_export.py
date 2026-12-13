#!/usr/bin/env python3
"""VPS 本地跑一轮 ERM 评估并导出 PDF（评估报告 + 解决方案 docx→pdf 若可用）。"""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path("/opt/enterprise-risk-assessment")
EXPORT_DIR = ROOT / "exports"
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
COMPANY = "哨兵演示科技股份有限公司（ERM实测）"


def _set_by_rules(form: dict[str, dict[str, str]], rules: list[tuple[str, str]]) -> None:
    """按字段名子串匹配填值（对齐真实模板列名）。"""
    for sheet, fields in form.items():
        for fname in fields:
            for key, val in rules:
                if key in fname or fname == key:
                    fields[fname] = val
                    break


def _fill_form(template: dict) -> dict:
    """在模板字段上填入可触发规则的真实型样例数据。"""
    form: dict[str, dict[str, str]] = {}
    for sheet, info in template.items():
        form[sheet] = {f["name"]: "" for f in info.get("fields", [])}

    common = [
        ("企业名称", COMPANY),
        ("所属行业", "制造业"),
        ("主营业务", "精密零部件与工业控制系统"),
        ("员工总数", "680"),
        ("企业地址", "江苏省苏州市工业园区"),
        ("年营业额", "42000"),
        ("资产总额", "58000"),
        ("风险承受度", "中等"),
    ]
    _set_by_rules(form, common)

    financial = [
        ("资产负债率", "72"),
        ("流动比率", "1.05"),
        ("速动比率", "0.82"),
        ("净利率", "4.2"),
        ("毛利率", "18.5"),
        ("净资产收益率ROE", "8.1"),
        ("经营性现金流净额", "-320"),
        ("自由现金流", "-510"),
        ("利息保障倍数", "1.8"),
        ("短期借款占比", "58"),
        ("连续三年亏损", "否"),
        ("债务违约", "否"),
        ("有息负债率", "45"),
    ]
    _set_by_rules(form, financial)

    operation = [
        ("前五大客户收入占比", "62"),
        ("最大单一客户占比", "28"),
        ("前五大供应商采购占比", "55"),
        ("最大单一供应商占比", "22"),
        ("近三年营业收入增长率", "3.5"),
        ("产能利用率", "78"),
        ("行业景气度", "一般"),
    ]
    _set_by_rules(form, operation)

    legal = [
        ("行政处罚", "是"),
        ("诉讼", "2"),
        ("合规管理", "初步建立"),
    ]
    _set_by_rules(form, legal)

    safety = [
        ("工伤事故", "1"),
        ("死亡事故", "0"),
        ("持证率", "92"),
        ("标准化等级", "二级"),
    ]
    _set_by_rules(form, safety)

    supply = [
        ("单一来源", "是"),
        ("替代方案", "部分"),
        ("海外", "28"),
    ]
    _set_by_rules(form, supply)

    tech = [
        ("灾备", "24"),
        ("IT故障", "1"),
        ("网络安全", "无重大"),
    ]
    _set_by_rules(form, tech)

    comprehensive = [
        ("自评", "中等偏高"),
        ("担忧", "现金流与原材料价格"),
    ]
    _set_by_rules(form, comprehensive)

    # 可能性/影响（1-5）— 对非零风险表拉高关注度
    for sheet, fields in form.items():
        if "财务" in sheet or "经营" in sheet or "供应链" in sheet:
            for fname in fields:
                if fname.startswith("可能性"):
                    fields[fname] = "4"
                if fname.startswith("影响"):
                    fields[fname] = "4"

    return form


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))

    from web_app.app import (
        compute_form_stats,
        get_template_fields,
        run_assessment_from_form,
        validate_form_data,
    )
    from report_pdf import PDFReportGenerator
    from solution_generator import generate_solution_report

    template = get_template_fields()
    if not template:
        print("ERROR: template not loaded", file=sys.stderr)
        return 1

    form_data = _fill_form(template)
    errors, warnings = validate_form_data(form_data, template)
    stats = compute_form_stats(form_data, template)
    print("company:", COMPANY)
    print("completion_pct:", stats.get("completion_pct"), "key_pct:", stats.get("key_completion_pct"))
    if errors:
        print("validation_errors (demo continues):", errors)
    if warnings:
        print("warnings:", warnings)

    result = run_assessment_from_form(form_data)
    print("overall_score:", result.overall_score, "level:", result.overall_level)

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_pdf = EXPORT_DIR / f"ERM实测_{STAMP}_评估报告.pdf"
    PDFReportGenerator(result, str(report_pdf)).generate()
    print("report_pdf:", report_pdf)

    solution_docx = EXPORT_DIR / f"ERM实测_{STAMP}_解决方案.docx"
    generate_solution_report(result, str(solution_docx))
    print("solution_docx:", solution_docx)

    solution_pdf = EXPORT_DIR / f"ERM实测_{STAMP}_解决方案.pdf"
    for cmd in (
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(EXPORT_DIR), str(solution_docx)],
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", str(EXPORT_DIR), str(solution_docx)],
    ):
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            auto = solution_docx.with_suffix(".pdf")
            if auto.exists():
                auto.rename(solution_pdf)
                print("solution_pdf:", solution_pdf)
                break
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    else:
        # reportlab 简易解决方案 PDF（摘要）
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
        from reportlab.lib.styles import getSampleStyleSheet

        font_path = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
        if not Path(font_path).exists():
            font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
        if Path(font_path).exists():
            pdfmetrics.registerFont(TTFont("CN", font_path))
            font_name = "CN"
        else:
            font_name = "Helvetica"

        doc = SimpleDocTemplate(str(solution_pdf), pagesize=A4)
        styles = getSampleStyleSheet()
        story = [
            Paragraph(f"<b>{COMPANY} — 风险解决方案摘要</b>", styles["Title"]),
            Spacer(1, 12),
            Paragraph(f"综合风险等级：{result.overall_level}（{result.overall_score}）", styles["Normal"]),
            Spacer(1, 8),
        ]
        top = sorted(result.dimensions.values(), key=lambda d: d.score, reverse=True)[:5]
        for dim in top:
            story.append(Paragraph(f"<b>{dim.name}</b>：得分 {dim.score}", styles["Normal"]))
            for f in (dim.findings or [])[:3]:
                story.append(Paragraph(f"• {f}", styles["Normal"]))
            story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                "完整行动项、KPI 与里程碑见同目录 Word 版解决方案报告。",
                styles["Normal"],
            )
        )
        doc.build(story)
        print("solution_pdf_fallback:", solution_pdf)

    meta = EXPORT_DIR / f"ERM实测_{STAMP}_meta.json"
    meta.write_text(
        __import__("json").dumps(
            {
                "company": COMPANY,
                "overall_score": result.overall_score,
                "overall_level": str(result.overall_level),
                "stats": stats,
                "warnings": warnings,
                "report_pdf": str(report_pdf),
                "solution_pdf": str(solution_pdf),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("meta:", meta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
