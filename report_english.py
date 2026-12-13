# -*- coding: utf-8 -*-
"""EN Board Report（v2.8 A5）——结构化英文董事会报告（打印就绪单文件 HTML）。

策略与保险建议书系统一致：**固定标签/数字构建英文行文**（不机翻顾问中文评述），
中文源报告可对照。输入 = 评估结果 dict（web_app 存储口径）。
"""
from __future__ import annotations

import html
from datetime import datetime
from typing import Any, Dict, Optional

DIM_EN = {
    "财务风险": "Financial", "负债与偿债风险": "Debt & Solvency",
    "法律与合规风险": "Legal & Compliance", "供应链风险": "Supply Chain",
    "技术与信息安全风险": "Technology & Information Security", "人力资源风险": "Human Resources",
    "税务风险": "Tax", "行业与市场风险": "Industry & Market",
    "经营风险": "Business", "生产运营风险": "Production & Operations",
    "安全生产风险": "Work Safety", "环境风险": "Environmental",
    "信用风险": "Credit", "关联方与集团风险": "Related Party & Group",
    "项目投资风险": "Project Investment", "公司治理风险": "Corporate Governance",
    "ESG与可持续发展风险": "ESG & Sustainability", "战略与声誉风险": "Strategy & Reputation",
    "业务连续性风险": "Business Continuity", "数据隐私合规风险": "Data Privacy Compliance",
    "反贿赂道德合规风险": "Anti-Bribery & Ethics", "综合评估": "Overall",
}
LEVEL_EN = {"低风险": "Low", "中风险": "Moderate", "高风险": "High", "极高风险": "Severe",
            "中等风险": "Moderate"}
INDUSTRY_EN = {
    "制造业": "Manufacturing", "化工": "Chemicals", "能源": "Energy", "建筑": "Construction",
    "交通运输": "Transportation & Logistics", "信息技术": "Information Technology",
    "金融": "Financial Services", "批发零售": "Wholesale & Retail", "房地产": "Real Estate",
    "其他": "General",
}


def _esc(v) -> str:
    return html.escape(str(v if v is not None else "—"))


def _dim_en(name: str) -> str:
    return DIM_EN.get(name, name)


def _level_en(level: str) -> str:
    for zh, en in LEVEL_EN.items():
        if zh in str(level or ""):
            return en
    return _esc(level)


def _fmt(v, nd=2):
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return "—"


def build_en_board_report(result: Dict[str, Any], analytics: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """返回 {ok, html, meta}；result 为存储的 assessment dict。"""
    analytics = analytics or (result.get("analytics") or {})
    company = result.get("company_name") or "Unnamed Enterprise"
    score = float(result.get("overall_score") or 0)
    level = _level_en(result.get("overall_level") or "")
    dims = result.get("dimensions") or {}
    assessed_at = str(result.get("assessed_at") or datetime.now())[:10]

    conf = (analytics.get("confidence") or {})
    conf_score = conf.get("score")
    mat = (analytics.get("erm_maturity") or {})
    fair = (analytics.get("loss_quantification") or {})
    kri = (analytics.get("kri_dashboard") or result.get("kri_dashboard") or {})
    scenario = (analytics.get("scenario_stress") or {})

    rows = []
    # dimensions 兼容两种存储形态：dict{name: dim} / list[dim{name,...}]
    if isinstance(dims, dict):
        dim_items = [(k, v) for k, v in dims.items()]
    else:
        dim_items = [(d.get("name") or "—", d) for d in dims if isinstance(d, dict)]
    dim_items.sort(key=lambda kv: float(kv[1].get("score") or 0) if isinstance(kv[1], dict) else 0, reverse=True)
    for name, d in dim_items:
        if not isinstance(d, dict):
            continue
        rows.append(f"""<tr><td>{_esc(_dim_en(name))}</td>
        <td class="num">{_fmt(d.get('score'))}</td>
        <td class="num">{_fmt(d.get('weight'), 0)}</td>
        <td>{_esc(_level_en(d.get('level') or ''))}</td>
        <td class="zh">{_esc('；'.join(d.get('key_risks') or [])[:60])}</td></tr>""")

    fair_rows = []
    for r in (fair.get("risks") or [])[:8]:
        fair_rows.append(f"""<tr><td>{_esc(_dim_en(r.get('dimension') or ''))}</td>
        <td class="num">{_esc(r.get('driver'))}</td>
        <td class="num">{_fmt(r.get('lef_per_year'), 2)}</td>
        <td class="num">{_fmt(r.get('ale_p50_wan'), 1)}</td>
        <td class="num"><b>{_fmt(r.get('ale_p90_wan'), 1)}</b></td></tr>""")

    kri_rows = []
    for k in (kri.get("kris") or [])[:10]:
        kri_rows.append(f"""<tr><td>{_esc(k.get('name'))}</td>
        <td class="num">{_esc(k.get('value'))}{_esc(k.get('unit'))}</td>
        <td class="num">{_esc(k.get('target'))}</td>
        <td>{_esc(str(k.get('status_label') or k.get('status')))}</td></tr>""")

    industry = (analytics.get("industry_profile") or {}).get("industry_key") or ""
    industry_en = INDUSTRY_EN.get(industry, _esc(industry) or "General")

    gate_note = ""
    if conf_score is not None and float(conf_score) < 40:
        gate_note = '<div class="notice">Data completeness gate: confidence below 40% — conclusions are indicative only and must not be used as final board basis.</div>'

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Enterprise Risk Assessment — Board Report · {_esc(company)}</title>
<style>
  :root {{ --ink:#0B1F3A; --gold:#C4A35A; --line:#E3E8EF; --muted:#5B6B80; }}
  body {{ font-family: Georgia, "Times New Roman", "Songti SC", serif; color:#1F2937;
         background:#FBFAF7; margin:0; padding:40px 56px; }}
  .mast {{ display:flex; justify-content:space-between; align-items:baseline;
          border-bottom:1px solid var(--line); padding-bottom:14px; }}
  .brand {{ color:var(--ink); font-size:19px; letter-spacing:.08em; }}
  .conf {{ font-size:10px; letter-spacing:.3em; color:#8A744A; border:1px solid #D9CBA8; padding:4px 10px; }}
  h1 {{ color:var(--ink); font-size:27px; letter-spacing:.03em; margin:26px 0 4px; }}
  .sub {{ color:var(--muted); font-size:13px; letter-spacing:.06em; }}
  .kpis {{ display:flex; gap:14px; flex-wrap:wrap; margin:22px 0; }}
  .kpi {{ background:#fff; border:1px solid var(--line); border-top:3px solid var(--ink);
         padding:14px 22px; min-width:140px; }}
  .kpi .v {{ font-size:24px; color:var(--ink); font-weight:700; font-variant-numeric:tabular-nums; }}
  .kpi .l {{ font-size:10px; letter-spacing:.18em; color:var(--muted); text-transform:uppercase; margin-top:3px; }}
  h2 {{ color:var(--ink); font-size:17px; letter-spacing:.05em; margin:34px 0 10px;
       border-left:4px solid var(--gold); padding-left:10px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); }}
  th {{ background:#14263C; color:#F5EFE2; font-size:11px; letter-spacing:.1em;
       text-align:left; padding:8px 12px; }}
  td {{ padding:7px 12px; border-top:1px solid var(--line); font-size:13px;
       font-variant-numeric:tabular-nums; }}
  td.num {{ text-align:right; }}
  td.zh {{ color:#6B7280; font-size:12px; }}
  .notice {{ background:#faf6ec; border:1px solid rgba(196,163,90,.35); padding:10px 14px;
            font-size:12.5px; margin:14px 0; }}
  .footer {{ margin-top:36px; border-top:1px solid var(--line); padding-top:12px;
            font-size:11px; color:#98A4B3; line-height:1.8; }}
  .zh-note {{ color:#8A744A; font-size:11px; }}
  @media print {{ body {{ background:#fff; padding:20px 28px; }} }}
</style>
</head>
<body>
<div class="mast">
  <div class="brand">CIRI · Risk Management Institute</div>
  <div class="conf">CONFIDENTIAL</div>
</div>
<h1>Enterprise Risk Assessment — Board Report</h1>
<div class="sub">{_esc(company)} · {industry_en} · Assessed {assessed_at} · Engine rule-based ISO 31000 aligned</div>
{gate_note}
<div class="kpis">
  <div class="kpi"><div class="v">{_fmt(score)}</div><div class="l">Overall Score (1–4)</div></div>
  <div class="kpi"><div class="v">{level}</div><div class="l">Risk Level</div></div>
  <div class="kpi"><div class="v">{_esc(conf_score if conf_score is not None else '—')}%</div><div class="l">Data Confidence</div></div>
  <div class="kpi"><div class="v">{_esc((mat.get('level') or '—'))}/5</div><div class="l">ERM Maturity</div></div>
</div>

<h2>1 · Dimension Scorecard</h2>
<table>
<thead><tr><th>Dimension</th><th style="text-align:right">Score</th><th style="text-align:right">Weight</th><th>Level</th><th>Key risk themes (zh)</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="5">—</td></tr>'}</tbody>
</table>

<h2>2 · Annualized Loss Quantification (FAIR-lite, CNY 10k)</h2>
{f'<div class="notice">Assumptions: {"; ".join(_esc(a) for a in (fair.get("assumptions") or []))}</div>' if fair else '<div class="notice">Loss quantification not available for this record.</div>'}
<table>
<thead><tr><th>Dimension</th><th>Driver (zh)</th><th style="text-align:right">Frequency /yr</th><th style="text-align:right">ALE P50</th><th style="text-align:right">ALE P90</th></tr></thead>
<tbody>{''.join(fair_rows) or '<tr><td colspan="5">—</td></tr>'}</tbody>
</table>
{f'<p class="sub">Total ALE P50 <b>{_fmt(fair.get("total_ale_p50_wan"), 1)}</b> · P90 <b>{_fmt(fair.get("total_ale_p90_wan"), 1)}</b> CNY 10k/yr · top contributor: {_esc(_dim_en(fair.get("top_contributor") or ""))} ({_fmt(fair.get("top_contributor_share_pct"), 1)}%)</p>' if fair else ''}

<h2>3 · Key Risk Indicators</h2>
<table>
<thead><tr><th>KRI</th><th style="text-align:right">Current</th><th style="text-align:right">Target</th><th>Status (zh)</th></tr></thead>
<tbody>{''.join(kri_rows) or '<tr><td colspan="4">—</td></tr>'}</tbody>
</table>

<h2>4 · Methodology & Known Limitations</h2>
<p class="sub">Rule-based multi-dimensional engine (ISO 31000 / COSO ERM aligned); independent P×I heat-map inputs preserved; Bayesian update against prior assessments; Monte-Carlo uncertainty on composite score (risk_quant) and FAIR-lite loss quantification (risk_fair) where inputs allow.</p>
<ul class="sub">
  <li>Outputs are advisory-grade, not actuarial or regulatory-capital measures.</li>
  <li>Frequency and severity priors are industry-level assumptions scaled by enterprise size — replace with observed data when available.</li>
  <li>Advisor commentary remains in Chinese (working-paper convention); this report is generated for international board distribution.</li>
</ul>
<p class="zh-note">中文工作底稿与完整中文报告请见系统内对应档案（顾问评述保留中文口径）。</p>
<div class="footer">
  Generated by CIRI ERM Engine · {datetime.now().strftime('%Y-%m-%d %H:%M')} · Engine outputs are advisory reference, subject to insurer/auditor confirmation.<br>
  本报告基于企业现有信息自动生成，最终结论以人工复核与外部鉴证为准。
</div>
</body>
</html>"""
    return {
        "ok": True,
        "company": company,
        "overall_score": score,
        "html": html_doc,
        "meta": {"language": "en", "source": "report_english.py", "sections": 4},
    }
