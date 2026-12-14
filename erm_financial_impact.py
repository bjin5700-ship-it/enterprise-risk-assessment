# -*- coding: utf-8 -*-
"""资产负债表传导（v2.11）——把「损失金额」落到「财务报表与比率」，打通
FAIR 损失量化 → 财务冲击 → 比率恶化 → 维度参考分漂移的完整链条。

传导链（每步明示口径）：
  1. 冲击源：FAIR 年化损失（P50/P90/期望，万元），或调用方指定金额
  2. 损益冲击：净利润 -= 损失 × (1-所得税率 25%)（损失税后吸收）
  3. 资产冲击：货币资金/流动资产 -= 损失（现金流出口径）；所有者权益 -= 税后损失
  4. 比率重算：流动比率 / 资产负债率 / 净利率 / ROE，前后对照
  5. 维度参考漂移（does_not_score，写入表单须人工确认）：
     流动比率降幅 → 负债与偿债+经营；资产负债率升幅 → 负债与偿债；
     净利率降幅 pp → 财务+经营；ROE 降幅 → 财务

诚实边界：
- 损失一次性全额冲减（保守口径），不做跨期摊销；所得税率固定 25%
- 缺失报表科目时跳过对应比率并在 data_gaps 明示；科目全缺时拒绝输出金额结论
- 维度漂移为参考值映射（系数专家标定），不自动改写引擎分
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

MODEL_ID = "financial-impact-v1"
MODEL_VERSION = "2026.12.14"

TAX_RATE = 0.25

# 科目别名（与 data_financials 同族，独立维护避免耦合导入链）
_LINE_ALIASES = {
    "资产总额": ["资产总额", "总资产", "资产合计", "资产总计"],
    "负债总额": ["负债总额", "总负债", "负债合计", "负债总计"],
    "所有者权益": ["所有者权益", "净资产", "股东权益"],
    "流动资产": ["流动资产", "流动资产合计"],
    "流动负债": ["流动负债", "流动负债合计"],
    "货币资金": ["货币资金", "现金及现金等价物"],
    "营业收入": ["营业收入", "营业额", "销售收入", "主营业务收入"],
    "净利润": ["净利润", "纯利润"],
}

# 维度漂移系数：(每单位恶化的参考分漂移, 上限)
_SHIFT_RULES = {
    "current_ratio_drop_pct": [("负债与偿债风险", 1.6, 0.8), ("经营风险", 1.0, 0.6)],
    "debt_ratio_rise_pp": [("负债与偿债风险", 0.22, 0.8)],
    "net_margin_drop_pp": [("财务风险", 0.25, 0.8), ("经营风险", 0.15, 0.5)],
    "roe_drop_pp": [("财务风险", 0.10, 0.5)],
}


def _num(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", "").replace("，", "").replace(" ", "").replace("万元", "").replace("元", ""))
    except (TypeError, ValueError):
        return None


def _norm_field(name: str) -> str:
    """剥掉字段名尾部的单位括号（如「总资产(万元)」→「总资产」）。"""
    import re
    return re.sub(r"[（(][^（）()]*[)）]$", "", str(name or "").strip())


def extract_lines(form_data: Dict[str, Any]) -> Dict[str, float]:
    """跨所有 sheet 扫描科目别名（含单位后缀归一），取第一个非空命中（万元口径）。"""
    lines: Dict[str, float] = {}
    for std, aliases in _LINE_ALIASES.items():
        for _sheet, fields in (form_data or {}).items():
            if not isinstance(fields, dict):
                continue
            for fname, fval in fields.items():
                if _norm_field(fname) in aliases:
                    n = _num(fval)
                    # 存量科目取正值；净利润允许负数（亏损企业的合法口径）
                    if n is not None and (n > 0 or (std == "净利润" and n < 0)):
                        lines[std] = n
                        break
            if std in lines:
                break
    return lines


def _safe_ratio(num: Optional[float], den: Optional[float], scale: float = 1.0) -> Optional[float]:
    """0 是合法比值（如净利润=0 → 净利率 0%），None 才是缺失。"""
    if num is None or den is None or den == 0:
        return None
    return round(num / den * scale, 4)


def _derive_missing_lines(lines: Dict[str, float], form_data: Dict[str, Any]) -> List[str]:
    """报表科目缺失时由已填比率反推（每条推导明示口径）。

    资产负债率 × 资产总额 → 负债总额/所有者权益；ROE × 权益 → 净利润；
    年营业额 → 营业收入。流动资产/流动负债/货币资金无可靠推导来源，保持缺失。
    """
    derived: List[str] = []

    def _ratio_of(name: str) -> Optional[float]:
        for _sheet, fields in (form_data or {}).items():
            if not isinstance(fields, dict):
                continue
            for fname, fval in fields.items():
                if fname == name or _norm_field(fname) == name:
                    v = _num(fval)
                    if v is not None:
                        return v
        return None

    if "资产总额" in lines and "负债总额" not in lines:
        rate = _ratio_of("资产负债率(%)")
        if rate and 0 < rate < 100:
            lines["负债总额"] = round(lines["资产总额"] * rate / 100, 1)
            derived.append(f"负债总额 = 资产总额 × 资产负债率({rate:g}%)")
            if "所有者权益" not in lines:
                lines["所有者权益"] = round(lines["资产总额"] - lines["负债总额"], 1)
                derived.append("所有者权益 = 资产总额 - 负债总额")
    if "所有者权益" in lines and "净利润" not in lines:
        roe = _ratio_of("净资产收益率ROE(%)")
        if roe:
            lines["净利润"] = round(lines["所有者权益"] * roe / 100, 1)
            derived.append(f"净利润 = 所有者权益 × ROE({roe:g}%)")
    if "营业收入" not in lines:
        for _sheet, fields in (form_data or {}).items():
            if isinstance(fields, dict):
                for fname, fval in fields.items():
                    if _norm_field(fname) == "年营业额(万元)":
                        v = _num(fval)
                        if v and v > 0:
                            lines["营业收入"] = v
                            derived.append("营业收入 = 年营业额")
                            break
            if "营业收入" in lines:
                break
    return derived


def _compute_ratios(l: Dict[str, float]) -> Dict[str, Optional[float]]:
    debt_ratio = _safe_ratio(l.get("负债总额"), l.get("资产总额"), 100)  # %
    return {
        "流动比率": _safe_ratio(l.get("流动资产"), l.get("流动负债")),
        "资产负债率(%)": debt_ratio,
        "净利率(%)": _safe_ratio(l.get("净利润"), l.get("营业收入"), 100),
        "净资产收益率ROE(%)": _safe_ratio(l.get("净利润"), l.get("所有者权益"), 100),
    }


def _shifts(ratios_before, ratios_after) -> Dict[str, float]:
    """按恶化幅度 → 维度参考漂移（只取恶化方向）。"""
    dim_shift: Dict[str, float] = {}
    cr_b, cr_a = ratios_before.get("流动比率"), ratios_after.get("流动比率")
    if cr_b and cr_a is not None:
        drop_pct = max(0.0, (cr_b - cr_a) / cr_b * 100)
        for dim, k, cap in _SHIFT_RULES["current_ratio_drop_pct"]:
            dim_shift[dim] = dim_shift.get(dim, 0.0) + min(cap, drop_pct / 100 * k)
    db, da = ratios_before.get("资产负债率(%)"), ratios_after.get("资产负债率(%)")
    if db is not None and da is not None:
        rise = max(0.0, da - db)
        for dim, k, cap in _SHIFT_RULES["debt_ratio_rise_pp"]:
            dim_shift[dim] = dim_shift.get(dim, 0.0) + min(cap, rise * k)
    mb, ma = ratios_before.get("净利率(%)"), ratios_after.get("净利率(%)")
    if mb is not None and ma is not None:
        drop = max(0.0, mb - ma)
        for dim, k, cap in _SHIFT_RULES["net_margin_drop_pp"]:
            dim_shift[dim] = dim_shift.get(dim, 0.0) + min(cap, drop * k)
    rb, ra = ratios_before.get("净资产收益率ROE(%)"), ratios_after.get("净资产收益率ROE(%)")
    if rb is not None and ra is not None:
        drop = max(0.0, rb - ra)
        for dim, k, cap in _SHIFT_RULES["roe_drop_pp"]:
            dim_shift[dim] = dim_shift.get(dim, 0.0) + min(cap, drop * k)
    return {k: round(v, 2) for k, v in dim_shift.items()}


def run_financial_impact(
    form_data: Dict[str, Any],
    loss_wan: Optional[float] = None,
    loss_basis: str = "",
) -> Dict[str, Any]:
    """损失 → 报表冲击 → 比率恶化 → 维度参考漂移（reference-only）。"""
    lines = extract_lines(form_data or {})
    derived = _derive_missing_lines(lines, form_data or {})
    missing = [k for k in ("资产总额", "负债总额", "营业收入", "净利润") if k not in lines]
    if "资产总额" not in lines or "负债总额" not in lines:
        return {
            "ok": False,
            "model_id": MODEL_ID,
            "model_version": MODEL_VERSION,
            "error": "缺少资产负债表科目（资产总额/负债总额），无法构建传导链",
            "data_gaps": missing,
            "needed_fields": "请填写资产总额 + 资产负债率（可反推）或直接导入财报",
            "does_not_score": True,
        }
    if not loss_wan or loss_wan <= 0:
        return {"ok": False, "error": "缺少冲击金额（loss_wan 或由 FAIR 损失量化提供）", "does_not_score": True}

    loss = float(loss_wan)
    after_tax = loss * (1 - TAX_RATE)
    ratios_before = _compute_ratios(lines)

    shocked = dict(lines)
    if "净利润" in shocked:
        shocked["净利润"] = max(0.0, shocked["净利润"] - after_tax)
    if "货币资金" in shocked:
        shocked["货币资金"] = max(0.0, shocked["货币资金"] - loss)
    if "流动资产" in shocked:
        shocked["流动资产"] = max(0.0, shocked["流动资产"] - loss)
    if "所有者权益" in shocked:
        shocked["所有者权益"] = max(0.0, shocked["所有者权益"] - after_tax)
    if "资产总额" in shocked:
        shocked["资产总额"] = max(0.0, shocked["资产总额"] - after_tax)
    ratios_after = _compute_ratios(shocked)

    ratio_table = []
    for k in ("流动比率", "资产负债率(%)", "净利率(%)", "净资产收益率ROE(%)"):
        b, a = ratios_before.get(k), ratios_after.get(k)
        if b is None or a is None:
            ratio_table.append({"ratio": k, "before": b, "after": a, "delta": None, "worse": None})
            continue
        delta = round(a - b, 4)
        worse = delta < 0 if k != "资产负债率(%)" else delta > 0
        ratio_table.append({"ratio": k, "before": b, "after": a, "delta": delta, "worse": worse})

    dim_shift = _shifts(ratios_before, ratios_after)

    chain = [
        {"step": 1, "name": "冲击源", "desc": f"{loss_basis or 'FAIR 年化损失'} {loss:,.1f} 万元"},
        {"step": 2, "name": "损益冲击", "desc": f"净利润 -{after_tax:,.1f} 万（税后吸收，税率 {TAX_RATE:.0%}）"},
        {"step": 3, "name": "资产冲击", "desc": "货币资金/流动资产 -{:,.1f} 万；所有者权益 -{:,.1f} 万".format(loss, after_tax)},
        {"step": 4, "name": "比率重算", "desc": "流动比率 / 资产负债率 / 净利率 / ROE 前后对照（见下表）"},
        {"step": 5, "name": "维度参考漂移", "desc": "恶化幅度 → 维度参考分漂移映射（系数明示，不自动改分）"},
    ]

    caveats = [
        "损失按一次性全额冲减（保守口径），不做跨期摊销；所得税率固定 25%",
        "传导只反映「冲击当期」的静态报表影响，不含二轮效应（再融资/评级下调等）",
        "维度漂移为参考值，does_not_score=true：写入表单须人工确认后重新评估",
    ]
    if missing:
        caveats.insert(0, f"部分科目缺失（{'、'.join(missing)}），对应比率未计算")

    return {
        "ok": True,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "currency": "万元",
        "loss_wan": round(loss, 1),
        "loss_basis": loss_basis or "FAIR 年化损失",
        "lines_before": {k: round(v, 1) for k, v in lines.items()},
        "derived_lines": derived,
        "ratio_table": ratio_table,
        "dimension_reference_shifts": dim_shift,
        "does_not_score": True,
        "requires_human_confirm": True,
        "transmission_chain": chain,
        "data_gaps": missing,
        "assumptions": [
            "科目提取：跨 sheet 别名匹配，万元口径",
            "维度漂移系数：流动比率每降 1% → 偿债 +0.016/经营 +0.010；资产负债率每升 1pp → 偿债 +0.22；净利率每降 1pp → 财务 +0.25/经营 +0.15；ROE 每降 1pp → 财务 +0.10",
        ],
        "caveats": caveats,
    }
