# -*- coding: utf-8 -*-
"""生成 100% 填满的演示档案 demo-full（v2.9）。

以 demo-mfg 真实底稿为基础，把模板中全部剩余空白字段按「安全且连贯」的
启发式填满（数值给行业合理区间、是非题默认安全项、下拉取常规项、文本给
标准表述），再以当前引擎全量评估 + v2.8 分析包 → 写入 history.json。
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))

DATA_DIR = ROOT / "web_app" / "data"
HISTORY_FILE = DATA_DIR / "history.json"

FULL_ID = "demo-full"
FULL_COMPANY = "DEMO-全景制造集团"

# 关键字段手工校准（保持叙事连贯：财务承压、经营偏高风险，其余受控）
CURATED_NUMERIC = {
    "资产负债率(%)": 71.0, "流动比率": 1.05, "速动比率": 0.78, "净利率(%)": 2.1,
    "毛利率(%)": 21.5, "净资产收益率ROE(%)": 4.2, "总资产报酬率ROA(%)": 3.6,
    "应收账款周转天数": 96, "存货周转天数": 68, "短期借款占比(%)": 41.0,
    "利息保障倍数": 2.6, "经营性现金流净额(万元)": 1850,
    "前五大客户收入占比(%)": 52.0, "最大单一供应商占比(%)": 43.0,
    "核心人才离职率(%)": 9.0, "近三年营收增长率(%)": 6.5,
    "研发投入占比(%)": 3.8, "员工总数(人)": 1250, "年营业额(万元)": 38000,
    "资产总额(万元)": 31500, "应收账款(万元)": 9800, "存货(万元)": 6200,
    "货币资金(万元)": 3100, "营业收入": 38000, "净利润": 800,
}
SAFE_TEXT = "按公司管理制度执行，定期复核。"


def _sf(v):
    try:
        return float(str(v).replace(",", "").replace("%", ""))
    except (TypeError, ValueError, IndexError):
        return None


def fill_value(sheet: str, field: dict) -> object:
    name = field.get("name") or ""
    ftype = (field.get("type") or "").lower()
    choices = field.get("choices") or []
    # 手工校准优先
    if name in CURATED_NUMERIC:
        return CURATED_NUMERIC[name]
    if name in ("是否连续亏损", "近三年是否连续亏损"):
        return "是"
    if choices:
        return choices[0]
    if ftype in ("text", "文本"):
        return SAFE_TEXT
    if ftype in ("date", "日期"):
        return "2026-06-30"
    # 数值启发式
    n = name
    if re.search(r"(事故|案件|处罚|泄露|事件|违规|伤亡|火灾)", n):
        return 0 if re.search(r"(近三年|近12|近3年)", n) or re.search(r"(事件|泄露|事故|处罚)", n) else 1
    if re.search(r"(天)$|周转天数", n):
        return 60
    if re.search(r"(率|占比|比重|比例|覆盖率|达标率|通过率)\(?", n):
        base = 55 + (sum(map(ord, n)) % 35)
        return round(min(95.0, float(base)), 1)
    if re.search(r"(万元)", n):
        return 1200 + (sum(map(ord, n)) % 4800)
    if re.search(r"(人)$|人数|员工", n):
        return 50 + (sum(map(ord, n)) % 260)
    if re.search(r"(次数|频次|场次|演练)", n):
        return 2
    if re.search(r"(是否|有无)", n) or ftype.startswith("bool"):
        return "否"
    return 3


def build_full_form(base_form: dict, template: dict) -> dict:
    form = {}
    for sheet, info in template.items():
        base_sheet = base_form.get(sheet) or {}
        out = {}
        for f in info.get("fields", []):
            name = f.get("name") or ""
            cur = base_sheet.get(name)
            if cur not in (None, "", []):
                out[name] = cur
            else:
                out[name] = fill_value(sheet, f)
        form[sheet] = out
    # 保持引擎可用：企业基本信息基础项
    form.setdefault("企业基本信息", {})
    form["企业基本信息"]["企业名称"] = FULL_COMPANY  # 覆盖底稿名，展示一致性
    form["企业基本信息"].setdefault("所属行业", "制造业")
    return form


def main() -> dict:
    from app import run_assessment_from_form, compute_form_stats, get_template_fields
    from risk_analytics import enrich_assessment_full
    from erm_store import load_history, upsert_assessment

    template = get_template_fields()
    records = load_history()
    base = next((r for r in records if r.get("id") == "demo-mfg"), None)
    if not base:
        return {"ok": False, "error": "demo-mfg 底稿缺失"}

    base_asm = base.get("assessment") if isinstance(base.get("assessment"), dict) else {}
    base_form = base_asm.get("all_raw_data") or base.get("all_raw_data") or {}
    form = build_full_form(base_form, template)
    stats = compute_form_stats(form, template)

    result = run_assessment_from_form(form)
    analytics = enrich_assessment_full(result, form_stats=stats, basic_info=form.get("企业基本信息") or {})

    now = datetime.now()
    assessment = {
        "company_name": FULL_COMPANY,
        "overall_score": result.overall_score,
        "overall_level": result.overall_level.value if hasattr(result.overall_level, "value") else str(result.overall_level),
        "report_date": now.strftime("%Y年%m月%d日"),
        "assessed_at": now.isoformat(),
        "dimensions": {d.name: {"score": d.score, "weight": d.weight, "level": d.level.value,
                                 "findings": d.findings, "key_risks": d.key_risks}
                        for d in result.dimensions.values()},
        "key_risks": [kr for d in result.dimensions.values() for kr in (d.key_risks or [])][:12],
        "all_raw_data": form,
        "form_stats": stats,
        "analytics": analytics,
    }
    record = {
        "id": FULL_ID,
        "company_name": FULL_COMPANY,
        "note": "演示 · 全字段填充版",
        "overall_score": result.overall_score,
        "overall_level": assessment["overall_level"],
        "assessed_at": now.isoformat(),
        "form_stats": stats,
        "assessment": assessment,
    }
    upsert_assessment(record)
    return {
        "ok": True,
        "id": FULL_ID,
        "completion_pct": stats.get("completion_pct"),
        "overall_score": result.overall_score,
        "ale_p50": (analytics.get("loss_quantification") or {}).get("total_ale_p50_wan"),
        "ale_p90": (analytics.get("loss_quantification") or {}).get("total_ale_p90_wan"),
        "sheets": len(form),
    }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
