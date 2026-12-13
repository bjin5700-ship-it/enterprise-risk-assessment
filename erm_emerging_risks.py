# -*- coding: utf-8
"""
地缘与气候灾害风险 — TCFD / NGFS / ISO 14090 对齐的实操评估包（规则+情景，非气象预报）。
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from risk_engine import AssessmentResult, RiskLevel, _sf, _ss

_CONFIG = Path(__file__).resolve().parent / "config" / "erm_geo_climate_regions_v1.json"


@lru_cache(maxsize=1)
def load_geo_climate_config() -> Dict[str, Any]:
    if not _CONFIG.is_file():
        return {}
    return json.loads(_CONFIG.read_text(encoding="utf-8"))


def _level(score: float) -> str:
    return RiskLevel.from_score(score).value


def _parse_countries(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"[,，;；/、\s]+", str(text).strip())
    return [p for p in parts if p and len(p) >= 2]


def _infer_province(address: str) -> Optional[str]:
    if not address:
        return None
    cfg = load_geo_climate_config()
    for prov in (cfg.get("province_climate_hazards") or {}):
        if prov in address:
            return prov
    return None


def _country_geo_score(countries: List[str]) -> Tuple[float, List[str]]:
    cfg = load_geo_climate_config()
    elevated = set(cfg.get("country_geo_tiers", {}).get("elevated") or [])
    watch = set(cfg.get("country_geo_tiers", {}).get("watch") or [])
    score = 1.0
    drivers: List[str] = []
    for c in countries:
        hit_e = [x for x in elevated if x in c]
        hit_w = [x for x in watch if x in c]
        if hit_e:
            score += 0.55
            drivers.append(f"高地缘暴露目的地：{c}")
        elif hit_w:
            score += 0.25
            drivers.append(f"贸易/政策敏感目的地：{c}")
    return min(4.0, score), drivers


def assess_geopolitical_risk(form_data: dict, dim_scores: dict) -> Dict[str, Any]:
    supply = form_data.get("供应链风险") or {}
    basic = form_data.get("企业基本信息") or {}
    score = 1.0
    drivers: List[str] = []
    actions: List[Dict[str, str]] = []

    import_dep = _sf(supply.get("进口依赖度(%)"))
    export_ratio = _sf(supply.get("出口业务占比(%)"))
    tariff = _ss(supply.get("关税影响程度"))
    logistics = _ss(supply.get("物流中断风险"))
    import_countries = _parse_countries(supply.get("进口来源国") or "")
    export_countries = _parse_countries(supply.get("出口目的地国") or "")

    if import_dep and import_dep > 40:
        score += 0.35
        drivers.append(f"进口依赖 {import_dep}%")
    if export_ratio and export_ratio > 25:
        score += 0.25
        drivers.append(f"出口敞口 {export_ratio}%")
    if "大" in tariff or "高" in tariff:
        score += 0.35
        drivers.append("关税/贸易壁垒影响显著")
    if "高" in logistics:
        score += 0.3
        drivers.append("物流中断风险高")

    c_score, c_drv = _country_geo_score(import_countries + export_countries)
    score = min(4.0, max(score, c_score * 0.85 + score * 0.15))
    drivers.extend(c_drv)

    sc_score = dim_scores.get("供应链风险", 1.0)
    if sc_score >= 2.8:
        score = min(4.0, score + 0.25)
        drivers.append("供应链维度评分偏高，地缘传导放大")

    scenarios = [
        {
            "id": "trade_escalation",
            "name": "贸易制裁/关税升级",
            "horizon": "0-12个月",
            "impact": "供应链成本上升、交付延迟",
            "indicators": ["关税清单变化", "出口管制实体清单", "汇率剧烈波动"],
        },
        {
            "id": "route_disruption",
            "name": "关键航道/口岸中断",
            "horizon": "0-6个月",
            "impact": "原材料断供、成品无法出运",
            "indicators": ["红海/马六甲替代航线", "港口罢工", "地缘冲突外溢"],
        },
        {
            "id": "fx_sovereign",
            "name": "主权/汇兑风险",
            "horizon": "6-24个月",
            "impact": "应收账款减值、资本管制",
            "indicators": ["债务违约", "资本管制", "本币贬值>15%"],
        },
    ]

    if score >= 2.5:
        actions.extend([
            {"priority": "P0", "action": "绘制 Tier-1/2 供应商地缘地图并标注单一来源", "owner": "采购/供应链"},
            {"priority": "P1", "action": "建立 90 天战略库存与替代供应商认证清单", "owner": "供应链"},
            {"priority": "P1", "action": "外汇与贸易合规联合压力测试（季度）", "owner": "财务/法务"},
        ])
    else:
        actions.append({"priority": "P2", "action": "年度更新进出口国别风险清单", "owner": "战略"})

    return {
        "domain": "geopolitical",
        "score": round(score, 2),
        "level": _level(score),
        "drivers": drivers[:12],
        "exposure": {
            "import_countries": import_countries,
            "export_countries": export_countries,
            "import_dependence_pct": import_dep,
            "export_ratio_pct": export_ratio,
        },
        "scenarios": scenarios,
        "actionable_controls": actions,
        "methodology": "WEF 地缘政治风险 · 供应链地缘传导 · ISO 31000 情景分析",
    }


def assess_climate_physical_risk(form_data: dict, dim_scores: dict) -> Dict[str, Any]:
    basic = form_data.get("企业基本信息") or {}
    env = form_data.get("环境风险") or {}
    bcm = form_data.get("业务连续性风险") or {}
    address = _ss(basic.get("企业地址"))
    province = _infer_province(address)
    cfg = load_geo_climate_config()
    hazards = list((cfg.get("province_climate_hazards") or {}).get(province or "", []))
    if not hazards and province is None:
        hazards = ["暴雨洪涝", "高温"]  # 默认全国性基线

    score = 1.0
    drivers: List[str] = []
    if province:
        drivers.append(f"注册/经营地推断：{province}")
        if len(hazards) >= 3:
            score += 0.35
        elif len(hazards) >= 2:
            score += 0.25
        else:
            score += 0.15

    env_level = _ss(env.get("环境风险等级"))
    if "重大" in env_level or "较大" in env_level:
        score += 0.45
        drivers.append(f"环境风险等级：{env_level}")
    emergency = _ss(env.get("环境应急预案"))
    if "未" in emergency:
        score += 0.35
        drivers.append("环境应急预案缺失或未备案")
    bcp = _ss(bcm.get("业务连续性计划BCP"))
    dr = _ss(bcm.get("灾备中心等级"))
    rto = _sf(bcm.get("关键系统RTO(小时)"))
    drills = _sf(bcm.get("BC演练频次(次/年)"))
    if "无" in bcp:
        score += 0.4
        drivers.append("无业务连续性计划")
    if dr == "无":
        score += 0.35
        drivers.append("无灾备中心")
    if rto is not None and rto > 24:
        score += 0.2
        drivers.append(f"关键系统 RTO {rto}h 偏长")
    if drills is not None and drills < 1:
        score += 0.25
        drivers.append("BC 演练不足")

    ops = dim_scores.get("业务连续性风险") or dim_scores.get("生产运营风险") or 1.0
    if ops >= 2.8:
        score += 0.2

    score = round(min(4.0, score), 2)
    acute = [h for h in hazards if h in ("台风", "暴雨洪涝", "地震", "暴雪", "寒潮")]
    chronic = [h for h in hazards if h in ("干旱", "高温", "海平面上升", "沙尘")]

    actions = []
    if score >= 2.8:
        actions = [
            {"priority": "P0", "action": "针对首要灾害更新 BCP/应急演练（含供应链与 IT）", "owner": "运营/BCM"},
            {"priority": "P1", "action": "关键资产物理暴露清单（厂房、仓库、数据中心）", "owner": "设施/EHS"},
            {"priority": "P1", "action": "保险/巨灾参数再审视（财产险、营业中断）", "owner": "财务/风险"},
        ]
    else:
        actions = [{"priority": "P2", "action": "年度气候灾害情景桌面推演", "owner": "风险管理"}]

    return {
        "domain": "climate_physical",
        "score": score,
        "level": _level(score),
        "province_inferred": province,
        "hazards": hazards,
        "acute_hazards": acute,
        "chronic_hazards": chronic,
        "drivers": drivers,
        "actionable_controls": actions,
        "methodology": "TCFD 物理风险 · ISO 14090 适应 · ISO 22301",
    }


def assess_climate_transition_risk(form_data: dict, industry: str, transition_from_scenario: Optional[dict]) -> Dict[str, Any]:
    if transition_from_scenario:
        return {
            "domain": "climate_transition",
            "score": transition_from_scenario.get("score"),
            "level": transition_from_scenario.get("level"),
            "findings": transition_from_scenario.get("findings") or [],
            "tcfd_category": transition_from_scenario.get("tcfd_category"),
            "ngfs_scenarios": list((load_geo_climate_config().get("ngfs_scenario_labels") or {}).values()),
            "actionable_controls": [
                {"priority": "P1", "action": "披露范围1-2碳排放并设定减排路径", "owner": "EHS/战略"},
                {"priority": "P1", "action": "高碳资产/供应链转型压力测试（2°C 有序/无序）", "owner": "财务/战略"},
            ],
            "methodology": "TCFD 转型风险 · NGFS 情景",
        }
    return {
        "domain": "climate_transition",
        "score": None,
        "level": "数据不足",
        "findings": [],
        "methodology": "TCFD 转型风险",
    }


def build_emerging_risks_package(result: AssessmentResult, form_data: Optional[dict] = None) -> Dict[str, Any]:
    form_data = form_data or result.all_raw_data or {}
    basic = form_data.get("企业基本信息") or {}
    dim_scores = {d.name: d.score for d in result.dimensions.values()}
    transition = None
    try:
        from risk_scenario import run_scenario_analysis

        sa = run_scenario_analysis(result, form_data)
        transition = sa.get("transition_risk")
    except Exception:
        sa = None

    geo = assess_geopolitical_risk(form_data, dim_scores)
    physical = assess_climate_physical_risk(form_data, dim_scores)
    trans = assess_climate_transition_risk(form_data, _ss(basic.get("所属行业")), transition)

    combined = round(min(4.0, (geo["score"] * 0.4 + physical["score"] * 0.35 + (trans.get("score") or 2.0) * 0.25)), 2)
    register = []
    for item in (geo.get("actionable_controls") or [])[:3]:
        register.append({
            "title": f"[地缘] {item['action']}",
            "priority": item.get("priority", "P2"),
            "owner": item.get("owner", ""),
            "domain": "geopolitical",
        })
    for item in (physical.get("actionable_controls") or [])[:3]:
        register.append({
            "title": f"[气候物理] {item['action']}",
            "priority": item.get("priority", "P2"),
            "owner": item.get("owner", ""),
            "domain": "climate_physical",
        })

    return {
        "combined_score": combined,
        "combined_level": _level(combined),
        "geopolitical": geo,
        "climate_physical": physical,
        "climate_transition": trans,
        "suggested_register_items": register,
        "operational_note": "本模块为管理决策与保险/BCM 衔接用结构化评估，不替代专业气象或地缘政治情报订阅。",
        "standards": load_geo_climate_config().get("methodology") or [],
        "linked_scenario_analysis": bool(sa),
    }
