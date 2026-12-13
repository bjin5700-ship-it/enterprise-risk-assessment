# -*- coding: utf-8 -*-
"""财务报表自动接入（v2.8 A1）——把财报原文行项折算为评估表单财务字段。

输入（三选一）：
- 粘贴文本（年报/报表 KV 行）
- xlsx/csv（两列：科目 | 金额；或首列科目其余列多期）
- 已结构化 dict（上游 OCR/接口）

流程：科目别名归一 → 单位折算（元/万元/亿）→ 派生比率计算 → 表单字段映射。
输出：fields（可直接合并入 all_raw_data["财务风险"]）+ evidence（来源行项与公式）
+ confidence + warnings。比率以计算优先、直接抄报值次之（显式标注口径）。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

VERSION = "financial-intake-v1"

# 科目别名 → 标准名（万元）
_LINE_ALIASES = {
    "资产总额": ["资产总额", "总资产", "资产合计", "资产总计", "总资产合计"],
    "负债总额": ["负债总额", "总负债", "负债合计", "负债总计"],
    "所有者权益": ["所有者权益", "净资产", "股东权益", "权益合计", "所有者权益合计"],
    "流动资产": ["流动资产", "流动资产合计"],
    "流动负债": ["流动负债", "流动负债合计"],
    "存货": ["存货"],
    "货币资金": ["货币资金", "现金及现金等价物", "现金及 equivalents"],
    "应收账款": ["应收账款", "应收帐款", "应收款项"],
    "短期借款": ["短期借款"],
    "长期借款": ["长期借款"],
    "营业收入": ["营业收入", "营业额", "销售收入", "主营业务收入", "销售额"],
    "营业成本": ["营业成本", "销售成本", "主营业务成本"],
    "净利润": ["净利润", "纯利润"],
    "利润总额": ["利润总额", "税前利润"],
    "经营性现金流净额": ["经营活动产生的现金流量净额", "经营性现金流净额", "经营活动现金流量净额", "经营现金流净额"],
    "利息费用": ["利息费用", "财务费用", "利息支出"],
    "员工总数": ["员工总数", "在职员工数", "职工人数"],
}

_RATIO_SPECS = [
    # (表单字段, 公式, 格式)
    ("资产负债率(%)", "负债总额/资产总额×100", "pct"),
    ("流动比率", "流动资产/流动负债", "ratio"),
    ("速动比率", "(流动资产-存货)/流动负债", "ratio"),
    ("净利率(%)", "净利润/营业收入×100", "pct"),
    ("毛利率(%)", "(营业收入-营业成本)/营业收入×100", "pct"),
    ("净资产收益率ROE(%)", "净利润/所有者权益×100", "pct"),
    ("总资产报酬率ROA(%)", "利润总额/资产总额×100", "pct"),
    ("应收账款周转天数", "应收账款/营业收入×365", "days"),
    ("短期借款占比(%)", "短期借款/负债总额×100", "pct"),
    ("利息保障倍数", "利润总额/利息费用", "ratio"),
    ("经营性现金流净额(万元)", "直抄（折算万元）", "wan"),
    ("年营业额(万元)", "直抄（折算万元）", "wan"),
    ("资产总额(万元)", "直抄（折算万元）", "wan"),
    ("员工总数(人)", "直抄", "count"),
]

_NUM = r"[-+]?[0-9][0-9,，]*(?:\.[0-9]+)?"


def _to_wan(num_text: str, unit_hint: str = "") -> float:
    """折算为万元；裸数字 ≥1万 按「元」折算，<1万 按「万元」面值。"""
    m = re.search(_NUM, num_text or "")
    if not m:
        return 0.0
    v = float(m.group(0).replace(",", "").replace("，", ""))
    tail = (num_text[m.end():m.end() + 2] or "") + unit_hint
    if "亿" in tail:
        v *= 10000.0
    elif "万" in tail:
        pass
    elif v >= 10000:
        v /= 10000.0
    return round(v, 2)


def parse_text(text: str) -> Tuple[Dict[str, float], List[Dict[str, str]]]:
    """从粘贴文本抓取 (标准科目 → 万元值) 与证据行。"""
    lines = re.split(r"[\n；;]+", text or "")
    found: Dict[str, float] = {}
    evidence: List[Dict[str, str]] = []
    for line in lines:
        if not line.strip():
            continue
        for std, aliases in _LINE_ALIASES.items():
            for alias in aliases:
                m = re.search(rf"{re.escape(alias)}\s*[:：:]?\s*({_NUM}\s*[亿万元]?)", line)
                if m:
                    v = _to_wan(m.group(1))
                    if v > 0 and std not in found:
                        found[std] = v
                        evidence.append({"standard": std, "matched_alias": alias, "source_line": line.strip()[:80], "value_wan": v})
                    break
    return found, evidence


def parse_rows(rows: List[List[Any]]) -> Tuple[Dict[str, float], List[Dict[str, str]]]:
    """从表格行（首列科目，次列数值）抓取。"""
    found: Dict[str, float] = {}
    evidence: List[Dict[str, str]] = []
    for row in rows or []:
        if not row or len(row) < 2:
            continue
        name = str(row[0] or "").strip()
        value = row[1]
        if not name or value is None:
            continue
        for std, aliases in _LINE_ALIASES.items():
            if any(alias in name for alias in aliases):
                v = _to_wan(str(value))
                if v > 0 and std not in found:
                    found[std] = v
                    evidence.append({"standard": std, "matched_alias": name[:40], "source_line": "表格行", "value_wan": v})
                break
    return found, evidence


def compute_fields(lines: Dict[str, float]) -> Tuple[Dict[str, Any], List[str], int]:
    """由标准科目计算派生比率 + 直抄字段；返回 (fields, warnings, matched_ratio_count)。"""
    fields: Dict[str, Any] = {}
    warnings: List[str] = []
    matched = 0

    def ratio(num_key: str, den_key: str, scale: float = 1.0) -> Optional[float]:
        n, d = lines.get(num_key), lines.get(den_key)
        if not n or not d or d == 0:
            return None
        return round(n / d * scale, 2)

    spec_map = {
        "资产负债率(%)": ratio("负债总额", "资产总额", 100),
        "流动比率": ratio("流动资产", "流动负债"),
        "速动比率": (round((lines["流动资产"] - lines["存货"]) / lines["流动负债"], 2)
                 if lines.get("流动资产") and lines.get("存货") is not None and lines.get("流动负债") else None),
        "净利率(%)": ratio("净利润", "营业收入", 100),
        "毛利率(%)": (round((lines["营业收入"] - lines["营业成本"]) / lines["营业收入"] * 100, 2)
                    if lines.get("营业收入") and lines.get("营业成本") is not None and lines["营业收入"] else None),
        "净资产收益率ROE(%)": ratio("净利润", "所有者权益", 100),
        "总资产报酬率ROA(%)": ratio("利润总额", "资产总额", 100),
        "应收账款周转天数": (round(lines["应收账款"] / lines["营业收入"] * 365, 1)
                       if lines.get("应收账款") and lines.get("营业收入") else None),
        "短期借款占比(%)": ratio("短期借款", "负债总额", 100),
        "利息保障倍数": (round(lines["利润总额"] / lines["利息费用"], 2)
                    if lines.get("利润总额") and lines.get("利息费用") else None),
    }
    for field, value in spec_map.items():
        if value is not None:
            fields[field] = value
            matched += 1

    # 直抄字段
    direct = {
        "经营性现金流净额(万元)": lines.get("经营性现金流净额"),
        "年营业额(万元)": lines.get("营业收入"),
        "资产总额(万元)": lines.get("资产总额"),
    }
    for field, v in direct.items():
        if v:
            fields[field] = v
            matched += 1
    if lines.get("员工总数"):
        try:
            fields["员工总数(人)"] = int(lines["员工总数"])
            matched += 1
        except (ValueError, TypeError):
            pass

    # 完整性告警
    core = ["资产总额", "负债总额", "营业收入", "净利润"]
    missing = [k for k in core if not lines.get(k)]
    if missing:
        warnings.append(f"缺少核心科目（{('、'.join(missing))}），相关比率未计算")
    if lines.get("流动资产") and not lines.get("流动负债"):
        warnings.append("有流动资产但缺流动负债，流动比率未计算")
    return fields, warnings, matched


def import_financials(text: str = "", rows: Optional[List[List[Any]]] = None) -> Dict[str, Any]:
    """主入口：文本或表格行 → 表单字段包。"""
    evidence: List[Dict[str, str]] = []
    lines: Dict[str, float] = {}
    if rows:
        lines_r, evidence_r = parse_rows(rows)
        lines.update(lines_r)
        evidence.extend(evidence_r)
    if text:
        lines_t, evidence_t = parse_text(text)
        for k, v in lines_t.items():
            lines.setdefault(k, v)
        evidence.extend(evidence_t)

    if not lines:
        return {"ok": False, "error": "未识别到任何财报科目（支持科目别名见 data_financials._LINE_ALIASES）"}

    fields, warnings, matched = compute_fields(lines)
    total_core = len(_RATIO_SPECS)
    confidence = min(95, 30 + matched * 9)
    return {
        "ok": True,
        "version": VERSION,
        "fields": fields,           # 合并目标：all_raw_data["财务风险"] + ["企业基本信息"]
        "basic_fields": {k: v for k, v in fields.items() if k in ("年营业额(万元)", "资产总额(万元)", "员工总数(人)")},
        "standardized_lines_wan": {k: round(v, 2) for k, v in sorted(lines.items())},
        "evidence": evidence[:20],
        "matched_fields": matched,
        "expected_fields": total_core,
        "confidence": confidence,
        "warnings": warnings,
        "caveats": ["比率为报告期口径计算值，与表单手工值冲突时请以审计报告为准；导入仅作预填，不覆盖已填字段。"],
    }
