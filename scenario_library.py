# -*- coding: utf-8 -*-
"""行业压力场景库（v2.8）——30+ 预设冲击场景，一键叠加到评估。

每个场景 = 一组维度评分上浮 + KRI 冲击 + 描述与应对要点。
用途：董事会压力测试、续演预案、保险额度校准（与 FAIR-lite 联动）。
场景参数为行业通用压力假设，应用时明示为「假设情景，非预测」。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

LIBRARY_VERSION = "2026.12.v1"

# 每条：id, name, industries(适用行业,空=通用), category, description,
# shock: {维度: 上浮值(1-4尺度内 clip)}, kri_shock: {KRI字段: 乘数}, actions
_SCENARIOS = [
    {"id": "geo-supply-cutoff", "name": "地缘冲突 · 关键进口断供90天", "industries": ["制造业", "化工", "能源"], "category": "地缘政治",
     "description": "关键零部件/原料进口中断 90 天，替代采购溢价 30%+。",
     "shock": {"供应链风险": 1.2, "经营风险": 0.8, "生产运营风险": 0.6, "行业与市场风险": 0.4},
     "kri_shock": {"最大单一供应商占比(%)": 1.5},
     "actions": ["启动双源认证与安全库存（≥90天用量）", "关键物料清单（KKL）与替代料验证", "与保险人确认营业中断保单的供应链条款"]},
    {"id": "ransomware-full", "name": "勒索软件 · 生产/办公系统全面停摆", "industries": [], "category": "网络安全",
     "description": "勒索软件加密核心系统，生产排程与发货停滞 1–2 周。",
     "shock": {"技术与信息安全风险": 1.5, "业务连续性风险": 1.2, "生产运营风险": 0.5},
     "kri_shock": {"网络安全事件次数(近三年)": 2.0},
     "actions": ["离线备份 3-2-1 与恢复演练（RTO≤24h）", "EDR + 最小权限 + 邮件网关", "网络安全险：确认勒索赎金与恢复费用承保"]},
    {"id": "rate-hike-300bp", "name": "利率上行 300bp · 再融资压力", "industries": ["房地产", "制造业"], "category": "宏观金融",
     "description": "融资成本上升，高杠杆企业偿债覆盖恶化。",
     "shock": {"负债与偿债风险": 1.0, "财务风险": 0.7},
     "kri_shock": {"资产负债率(%)": 1.1},
     "actions": ["锁定中长期固定利率额度", "13 周 rolling cash forecast", "压降短期借款占比至 40% 以下"]},
    {"id": "key-client-default", "name": "第一大客户坏账 · 应收集中暴露", "industries": ["批发零售", "制造业", "信息技术"], "category": "信用",
     "description": "占收入 30%+ 的客户违约，应收账款减值与现金流断裂连锁。",
     "shock": {"信用风险": 1.3, "经营风险": 0.8, "财务风险": 0.4},
     "kri_shock": {"应收账款周转天数": 1.6},
     "actions": ["客户集中度红线（单一 ≤30%）", "信用险 + 保理组合", "合同预付款/里程碑条款"]},
    {"id": "key-talent-exodus", "name": "核心团队连环离职", "industries": ["信息技术", "金融"], "category": "人力",
     "description": "核心技术与销售骨干 6 个月内相继离职，交付与订单能力受损。",
     "shock": {"人力资源风险": 1.4, "经营风险": 0.6},
     "kri_shock": {"核心人才离职率(%)": 1.5},
     "actions": ["关键岗位继任计划（2 梯队）", "留任激励与知识文档化", "竞业与知识产权保护"]},
    {"id": "safety-major-accident", "name": "重大安全事故 · 停产整顿", "industries": ["化工", "能源", "建筑", "制造业"], "category": "安全",
     "description": "重大工伤/危化品事故 → 停产整顿 + 刑责 + 媒体曝光。",
     "shock": {"安全生产风险": 1.6, "环境风险": 0.5, "战略与声誉风险": 0.6},
     "kri_shock": {"近三年工伤事故次数": 2.0},
     "actions": ["双重预防机制（风险分级管控+隐患排查）", "安责险足额投保", "应急预案演练（季度）"]},
    {"id": "env-discharge-penalty", "name": "环保排放超标 · 高额处罚+限产", "industries": ["化工", "能源", "制造业"], "category": "环境",
     "description": "排放超标被处罚并限产 30%，叠加 ESG 评级下调。",
     "shock": {"环境风险": 1.5, "ESG与可持续发展风险": 0.8},
     "kri_shock": {"排放达标率(%)": 0.9},
     "actions": ["在线监测与预警阈值前置", "环评/排污许可合规审计", "环境污染责任险"]},
    {"id": "regulation-sudden", "name": "监管新规突袭 · 合规改造 6 个月", "industries": ["金融", "信息技术", "医药"], "category": "合规",
     "description": "新规实施窗口短，合规改造成本与业务受限并存。",
     "shock": {"法律与合规风险": 1.3, "技术与信息安全风险": 0.4},
     "kri_shock": {},
     "actions": ["法规雷达与影响评估（月度）", "合规改造项目化（预算+责任人）", "监管沟通通道前置"]},
    {"id": "ip-theft-core", "name": "核心技术图纸外泄", "industries": ["制造业", "信息技术"], "category": "知识产权",
     "description": "研发图纸/客户清单被离职员工带出，竞争损失+诉讼成本。",
     "shock": {"技术与信息安全风险": 1.0, "法律与合规风险": 0.6, "战略与声誉风险": 0.4},
     "kri_shock": {},
     "actions": ["数据防泄漏（DLP）+ 涉密分级", "竞业限制与保密协议闭环", "专利/商业秘密双轨保护"]},
    {"id": "fx-shock-15", "name": "汇率剧震 ±15% · 出口利润吞噬", "industries": ["制造业", "批发零售"], "category": "宏观金融",
     "description": "汇率大幅波动吞噬出口毛利，未套保订单亏损。",
     "shock": {"财务风险": 0.8, "行业与市场风险": 0.6, "经营风险": 0.4},
     "kri_shock": {},
     "actions": ["自然对冲 + 远期锁汇（敞口 ≥70%）", "报价含汇率调整条款", "外币现金池管理"]},
    {"id": "supply-chain-cc", "name": "供应链连环违约 · 二级供应商断供", "industries": ["制造业", "建筑"], "category": "供应链",
     "description": "二级/三级供应商隐性依赖暴露，链条式断供。",
     "shock": {"供应链风险": 1.4, "生产运营风险": 0.7},
     "kri_shock": {"最大单一供应商占比(%)": 1.3},
     "actions": ["供应链地图穿透至 N 级", "关键双源 + 区域冗余", "CBI（或有营业中断）保障评估"]},
    {"id": "natcat-typhoon", "name": "超强台风/洪水 · 厂房受损停产", "industries": ["制造业", "仓储物流", "零售"], "category": "自然灾害",
     "description": "沿海台风/流域洪水致厂房设备受损、停产 2–6 周。",
     "shock": {"环境风险": 0.8, "生产运营风险": 1.0, "业务连续性风险": 1.0},
     "kri_shock": {},
     "actions": ["财产一切险+营业中断险足额（重置价值口径）", "防洪防台工程性措施", "巨灾参数化补充保障评估"]},
    {"id": "recall-quality", "name": "产品质量召回 · 批次级市场退回", "industries": ["制造业", "医药", "食品"], "category": "运营",
     "description": "批次缺陷触发市场召回，直接成本+品牌损失。",
     "shock": {"生产运营风险": 1.3, "战略与声誉风险": 0.6, "法律与合规风险": 0.4},
     "kri_shock": {},
     "actions": ["产品责任险+召回费用险", "批次追溯体系（1h 定位）", "首件检验与 SPC 强化"]},
    {"id": "ma-integration-fail", "name": "并购整合失败 · 商誉减值", "industries": [], "category": "战略",
     "description": "并购标的整合不及预期，商誉减值与管理层内耗。",
     "shock": {"项目投资风险": 1.3, "公司治理风险": 0.6, "财务风险": 0.5},
     "kri_shock": {},
     "actions": ["整合百日计划前置（尽调期启动）", "对赌与分期支付条款", "文化融合专项"]},
    {"id": "epidemic-lockdown", "name": "疫情管控 · 员工到岗受限", "industries": [], "category": "业务连续性",
     "description": "突发公共卫生事件致到岗率骤降，交付承诺违约。",
     "shock": {"业务连续性风险": 1.2, "人力资源风险": 0.8, "经营风险": 0.6},
     "kri_shock": {},
     "actions": ["远程办公预案与 VPN 容量", "关键岗位 AB 角", "不可抗力条款与客户沟通模板"]},
    {"id": "data-privacy-fine", "name": "PIPL/GDPR 顶格处罚", "industries": ["信息技术", "金融", "批发零售"], "category": "合规",
     "description": "个人信息违规被顶格处罚并责令整改，海外业务受限。",
     "shock": {"数据隐私合规风险": 1.6, "法律与合规风险": 0.5},
     "kri_shock": {"近3年数据泄露事件数": 2.0},
     "actions": ["个人信息影响评估（PIA）全覆盖", "跨境传输合规（标准合同）", "网络安全险含隐私责任"]},
    {"id": "litigation-class", "name": "集体诉讼 / 系列性追偿", "industries": [], "category": "法律",
     "description": "产品/劳资/股东集体诉讼，应诉成本与赔付不确定。",
     "shock": {"法律与合规风险": 1.2, "财务风险": 0.4},
     "kri_shock": {"在审案件数量": 1.5},
     "actions": ["诉讼准备金与法律险", "外部律所常年顾问", "证据链与合规留痕"]},
    {"id": "energy-ration", "name": "限电限产 · 能耗双控", "industries": ["化工", "能源", "制造业"], "category": "运营",
     "description": "有序用电致产能受限，订单交付延期违约金。",
     "shock": {"生产运营风险": 1.0, "行业与市场风险": 0.5},
     "kri_shock": {},
     "actions": ["分布式能源/储能备电", "错峰排产与电价套利", "客户交付弹性条款"]},
    {"id": "raw-material-spike", "name": "原材料暴涨 50% · 毛利挤压", "industries": ["制造业", "建筑"], "category": "市场",
     "description": "大宗原料急涨而售价传导滞后，毛利被挤压两个季度。",
     "shock": {"行业与市场风险": 1.0, "财务风险": 0.6, "经营风险": 0.4},
     "kri_shock": {"净利率(%)": 0.7},
     "actions": ["战略采购长协 + 套保", "价格联动条款", "VA/VE 降本替代方案"]},
    {"id": "reputation-social", "name": "社交媒体声誉危机 · 48 小时发酵", "industries": ["批发零售", "房地产", "信息技术"], "category": "声誉",
     "description": "负面事件社媒爆发，品牌与订单即时受挫。",
     "shock": {"战略与声誉风险": 1.5, "经营风险": 0.5},
     "kri_shock": {},
     "actions": ["舆情监测+分级响应预案（黄金4小时）", "新闻发言人机制", "危机公关预算与律所联动"]},
    {"id": "bank-credit-crunch", "name": "银行抽贷断贷 · 流动性危机", "industries": ["房地产", "建筑"], "category": "宏观金融",
     "description": "授信政策收紧，多银行同时收缩导致资金链断裂。",
     "shock": {"负债与偿债风险": 1.6, "财务风险": 0.8},
     "kri_shock": {"资产负债率(%)": 1.2, "流动比率": 0.8},
     "actions": ["授信组合分散（≥5 家）", "备用额度（未提用 ≥3 个月支出）", "股东流动性支持承诺"]},
    {"id": "payment-cycle-extend", "name": "行业账期普遍拉长 60 天", "industries": ["建筑", "制造业"], "category": "信用",
     "description": "下游普遍延期付款，营运资金被动垫资。",
     "shock": {"信用风险": 0.9, "财务风险": 0.7},
     "kri_shock": {"应收账款周转天数": 1.5},
     "actions": ["保理/贴现渠道备好", "合同账期与违约金重谈", "滚动应收账龄周报"]},
    {"id": "gov-investor-cut", "name": "政府补贴/订单退坡", "industries": ["能源", "信息技术"], "category": "政策",
     "description": "补贴退坡或政府采购缩减，收入预期下修。",
     "shock": {"行业与市场风险": 0.9, "经营风险": 0.5},
     "kri_shock": {},
     "actions": ["补贴依赖度红线（≤20% 收入）", "市场化订单替代计划", "政策雷达提前 6 个月预警"]},
    {"id": "third-party-breach", "name": "供应商系统被攻破 · 连带数据泄露", "industries": ["信息技术", "金融", "批发零售"], "category": "网络安全",
     "description": "第三方合作方泄露与我方关联数据，责任划分争议。",
     "shock": {"技术与信息安全风险": 0.9, "数据隐私合规风险": 1.0, "供应链风险": 0.4},
     "kri_shock": {"近3年数据泄露事件数": 1.5},
     "actions": ["供应商安全准入与年审", "数据处理协议（DPA）责任条款", "网络险第三方责任扩展"]},
    {"id": "core-system-fail", "name": "核心系统宕机 48 小时", "industries": [], "category": "业务连续性",
     "description": "ERP/MES 硬件故障停机，手工过渡效率骤降。",
     "shock": {"业务连续性风险": 1.3, "技术与信息安全风险": 0.6, "生产运营风险": 0.5},
     "kri_shock": {},
     "actions": ["同城双活/灾备云（RTO≤4h）", "手工降级流程演练", "系统维保 SLA 与备件"]},
    {"id": "oversupply-price-war", "name": "行业产能过剩 · 价格战", "industries": ["制造业", "批发零售"], "category": "市场",
     "description": "行业新增产能集中释放，价格战压缩全行业毛利。",
     "shock": {"行业与市场风险": 1.2, "经营风险": 0.6},
     "kri_shock": {"净利率(%)": 0.7},
     "actions": ["差异化产品线对冲", "成本领先工程（目标成本法）", "退出低效产能止损"]},
    {"id": "cross-border-sanction", "name": "跨境制裁/出口管制", "industries": ["信息技术", "制造业"], "category": "地缘政治",
     "description": "被列入管制清单，海外技术与市场通道受限。",
     "shock": {"行业与市场风险": 1.0, "法律与合规风险": 0.8, "供应链风险": 0.6},
     "kri_shock": {},
     "actions": ["出口管制合规体系（ECCN 分级）", "技术自主可控路线图", "海外架构与市场多元化"]},
    {"id": "aging-workforce", "name": "技术工人断层 · 老师傅集中退休", "industries": ["制造业", "能源"], "category": "人力",
     "description": "关键工艺技能随退休流失，质量稳定性下降。",
     "shock": {"人力资源风险": 1.1, "生产运营风险": 0.5},
     "kri_shock": {"核心人才离职率(%)": 1.2},
     "actions": ["师徒制+技能认证矩阵", "工艺知识数字化（SOP 视频库）", "自动化替代路线"]},
    {"id": "fraud-internal", "name": "内部舞弊 · 采购/资金链条", "industries": [], "category": "治理",
     "description": "采购回扣/资金挪用曝光，损失追偿与治理问责。",
     "shock": {"公司治理风险": 1.2, "反贿赂道德合规风险": 1.0, "财务风险": 0.3},
     "kri_shock": {},
     "actions": ["不相容职责分离与轮岗", "举报人保护与审计直通", "资金支付双人复核+限额"]},
    {"id": "investor-withdraw", "name": "战略投资方撤资/对赌触发", "industries": [], "category": "战略",
     "description": "投资方退出或对赌失败条款触发，股权与现金流双冲击。",
     "shock": {"项目投资风险": 1.0, "负债与偿债风险": 0.7, "公司治理风险": 0.5},
     "kri_shock": {},
     "actions": ["对赌条款压力测试后再签", "替代融资预案", "股权结构防火墙"]},
]


def list_scenarios(industry: str = "", category: str = "") -> Dict[str, Any]:
    items = []
    for s in _SCENARIOS:
        if industry and s["industries"] and industry not in s["industries"]:
            continue
        if category and s["category"] != category:
            continue
        items.append({
            "id": s["id"], "name": s["name"], "category": s["category"],
            "industries": s["industries"], "description": s["description"],
        })
    return {
        "ok": True,
        "library_version": LIBRARY_VERSION,
        "total": len(_SCENARIOS),
        "matched": len(items),
        "categories": sorted({s["category"] for s in _SCENARIOS}),
        "scenarios": items,
    }


def get_scenario(scenario_id: str) -> Optional[Dict[str, Any]]:
    for s in _SCENARIOS:
        if s["id"] == scenario_id:
            return dict(s)
    return None


def apply_scenario(result, scenario_id: str, shock_multiplier: float = 1.0) -> Dict[str, Any]:
    """把场景冲击叠加到当前评估：维度评分上浮（clip 1–4）+ KRI 冲击表。

    返回 apply 结果（不改原 result；调用方决定是否用于展示/重算）。
    shock_multiplier 支持轻度(0.5)/标准(1.0)/极端(1.5) 三档。
    """
    s = get_scenario(scenario_id)
    if not s:
        return {"ok": False, "error": f"场景不存在: {scenario_id}"}

    mult = max(0.3, min(2.0, float(shock_multiplier or 1.0)))
    shocked_dims = []
    for dim_name, bump in (s.get("shock") or {}).items():
        cur = 0.0
        for d in result.dimensions.values():
            if d.name == dim_name:
                cur = float(d.score)
                break
        if cur <= 0:
            continue  # 企业未覆盖该维度 → 不虚构
        new = round(min(4.0, cur + float(bump) * mult), 2)
        shocked_dims.append({"dimension": dim_name, "before": cur, "after": new, "delta": round(new - cur, 2)})

    # 总分重算：以受冲击维度上浮的比例近似传导至综合分（保持口径透明）
    if shocked_dims:
        avg_delta = sum(x["delta"] for x in shocked_dims) / len(shocked_dims)
        shock_weight = len(shocked_dims) / max(1, len(result.dimensions))
        overall_before = float(result.overall_score)
        overall_after = round(min(4.0, overall_before + avg_delta * shock_weight), 2)
    else:
        overall_before = float(result.overall_score)
        overall_after = overall_before

    return {
        "ok": True,
        "scenario": {k: s[k] for k in ("id", "name", "category", "description")},
        "shock_multiplier": mult,
        "overall_before": overall_before,
        "overall_after": overall_after,
        "overall_delta": round(overall_after - overall_before, 2),
        "shocked_dimensions": shocked_dims,
        "kri_shock": s.get("kri_shock") or {},
        "actions": s.get("actions") or [],
        "disclaimer": "假设情景叠加（非预测）：维度上浮为行业压力假设 × 强度档位，用于预案与保障额度校准。",
    }
