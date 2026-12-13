# -*- coding: utf-8
"""Phase 2 Task 2：风险融资策略比较（只读，非报价/非承保）。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from erm_insurance_mapping import map_dimension_to_insurance
from erm_risk_financing_contract import build_risk_financing_input, validate_risk_financing_input
from erm_transfer_assessment import build_transfer_assessment, parse_risk_id

STRATEGY_IDS = (
    "risk_retention",
    "control_mitigation",
    "insurance_transfer",
    "hybrid",
)

APPLICABILITY = (
    "APPLICABLE",
    "CONDITIONAL",
    "NOT_RECOMMENDED",
    "INSUFFICIENT_DATA",
    "REQUIRES_REVIEW",
    "NOT_MAPPED",
    "OUT_OF_SCOPE",
)


def _strategy(
    strategy_id: str,
    applicability_status: str,
    *,
    rationale: List[str],
    known_data: List[str],
    missing_data: List[str],
    assumptions: List[str],
    limitations: List[str],
    next_steps: List[str],
    human_review_required: bool = True,
) -> Dict[str, Any]:
    return {
        "strategy_id": strategy_id,
        "applicability_status": applicability_status,
        "rationale": rationale,
        "known_data": known_data,
        "missing_data": missing_data,
        "assumptions": assumptions,
        "limitations": limitations,
        "recommended_next_steps": next_steps,
        "human_review_required": human_review_required,
    }


def _loss_data_usable(fin_input: Dict[str, Any]) -> bool:
    gle = (fin_input.get("optional") or {}).get("gross_loss_estimate") or {}
    return gle.get("value") is not None and gle.get("quality") in ("verified", "reported", "estimated")


def _evaluate_retention(fin_input: Dict[str, Any]) -> Dict[str, Any]:
    inherent = fin_input.get("inherent_risk")
    status = fin_input.get("assessment_status")
    known = []
    missing = ["gross_loss_estimate", "retention_appetite", "cash_flow_capacity"]
    if inherent is not None:
        known.append(f"inherent_risk={inherent}")
    if status:
        known.append(f"assessment_status={status}")

    if inherent is None or status == "insufficient_data":
        return _strategy(
            "risk_retention",
            "INSUFFICIENT_DATA",
            rationale=["缺少完整固有风险评分，无法判断自留是否经济合理"],
            known_data=known,
            missing_data=missing,
            assumptions=[],
            limitations=["不得将风险评分当作可自留损失上限"],
            next_steps=["补全维度评分与企业自留政策/财务承受能力资料"],
        )

    if inherent < 2.5:
        app = "CONDITIONAL"
        rationale = [
            "固有风险评分相对较低，自留在理论上可能可行",
            "仍需损失量级与自留能力证据，不能仅依据评分决策",
        ]
    elif inherent >= 3.2:
        app = "REQUIRES_REVIEW"
        rationale = [
            "固有风险偏高，全额自留通常需董事会级风险承受论证",
            "缺少 verified/reported 损失估计，不能给出自留额度建议",
        ]
    else:
        app = "REQUIRES_REVIEW"
        rationale = ["中等固有风险，自留与部分转移需结合损失分布与现金流一并评估"]

    return _strategy(
        "risk_retention",
        app,
        rationale=rationale,
        known_data=known,
        missing_data=missing if not _loss_data_usable(fin_input) else ["retention_appetite"],
        assumptions=["企业具备基本风险识别与内部报告机制"],
        limitations=["未输出 numeric retention limit；非精算结论"],
        next_steps=["收集历史损失、预算与风险承受声明", "由 CFO/风控委员会确认自留层级"],
    )


def _evaluate_control(fin_input: Dict[str, Any]) -> Dict[str, Any]:
    ctrl = fin_input.get("control_effectiveness") or {}
    state = ctrl.get("state") or "not_assessed"
    evidence = fin_input.get("evidence_refs") or []
    known = [f"control_state={state}", f"evidence_refs_count={len(evidence)}"]
    missing = ["control_cost", "expected_loss_reduction", "implementation_timeline"]

    if state == "effective_with_evidence":
        return _strategy(
            "control_mitigation",
            "CONDITIONAL",
            rationale=["已有部分经证据支持的控制，重点在维持与监测而非新增投入"],
            known_data=known,
            missing_data=missing,
            assumptions=["现有控制持续有效"],
            limitations=["未验证边际控制投入 ROI"],
            next_steps=["安排控制有效性复核", "更新 KRI/监测阈值"],
        )
    if state in ("not_assessed", "implemented_unverified", "partially_effective") and evidence:
        return _strategy(
            "control_mitigation",
            "APPLICABLE",
            rationale=[
                "存在风险发现且控制有效性未充分验证，优先评估缓释措施",
                "在缺少成本与减损量化前，不得宣称确定经济收益",
            ],
            known_data=known,
            missing_data=missing,
            assumptions=["管理层愿意投入可控资源改善控制"],
            limitations=["不得输出伪精确的 ROI 或回收期"],
            next_steps=["列出候选控制措施与责任方", "估算控制成本区间并设定验证指标"],
        )
    if not evidence:
        return _strategy(
            "control_mitigation",
            "INSUFFICIENT_DATA",
            rationale=["缺少可操作的发现/证据，无法提出具体控制路径"],
            known_data=known,
            missing_data=missing + ["evidence_refs"],
            assumptions=[],
            limitations=[],
            next_steps=["补充评估发现与控制措施清单"],
        )
    return _strategy(
        "control_mitigation",
        "REQUIRES_REVIEW",
        rationale=[ctrl.get("note") or "控制状态需人工解读"],
        known_data=known,
        missing_data=missing,
        assumptions=[],
        limitations=["控制有效性未独立审计"],
        next_steps=["开展控制测试或 walkthrough"],
    )


def _evaluate_insurance_transfer(
    fin_input: Dict[str, Any],
    transfer: Dict[str, Any],
) -> Dict[str, Any]:
    dim_name = str(fin_input.get("risk_dimension") or "")
    mapping = map_dimension_to_insurance(dim_name)
    map_status = mapping.get("mapping_status") or "unknown"
    known = [
        f"mapping_status={map_status}",
        f"transfer_hint={transfer.get('transfer_status')}",
    ]
    missing = [
        "gross_loss_estimate",
        "existing_insurance verified limits",
        "underwriting constraints",
        "PML/exposure schedule",
    ]
    lines = mapping.get("candidate_insurance_lines") or []
    if lines:
        known.append(f"candidate_lines={','.join(lines[:5])}")

    if map_status in ("unknown_dimension",) or mapping.get("erm_dimension_id") is None:
        return _strategy(
            "insurance_transfer",
            "NOT_MAPPED",
            rationale=["ERM 维度尚无可靠险种映射，不得推断可保性"],
            known_data=known,
            missing_data=missing + ["erm_insurance_mapping"],
            assumptions=[],
            limitations=["非承保确认；非报价"],
            next_steps=["维护 mapping v1", "由经纪/核保人工映射险种"],
        )

    inherent = fin_input.get("inherent_risk")
    if inherent is None:
        return _strategy(
            "insurance_transfer",
            "INSUFFICIENT_DATA",
            rationale=["缺少固有风险输入，不能启动转移路径分析"],
            known_data=known,
            missing_data=missing,
            assumptions=[],
            limitations=["不得仅凭行业或维度名称认定承保"],
            next_steps=["完成维度风险评估"],
        )

    # 绝不因评分 alone 返回 APPLICABLE
    hint = transfer.get("transfer_status")
    if hint in ("candidate_for_transfer", "conditional"):
        app = "REQUIRES_REVIEW"
        rationale = [
            "存在候选险种映射且 ERM 提示可进一步研究转移路径",
            "仍缺损失暴露、现有保单与核保约束，不能认定一定可保或应买",
        ]
    elif hint == "not_recommended":
        app = "CONDITIONAL"
        rationale=[
            "ERM 评分对转移优先级不高，但特殊暴露或合同要求仍可能触发询价",
            "需个案复核，非禁止保险",
        ]
    else:
        app = "REQUIRES_REVIEW"
        rationale=["转移适用性信息不足，默认人工复核"]

    return _strategy(
        "insurance_transfer",
        app,
        rationale=rationale,
        known_data=known,
        missing_data=missing,
        assumptions=["市场存在可询价渠道（未验证）"],
        limitations=list(mapping.get("limitations") or [])
        + ["限额/费率/免赔未核验；不得自动 RFQ 或投保"],
        next_steps=[
            "准备 RFQ 证据清单（见 transfer-assessment）",
            "经纪复核候选险种与除外责任",
        ],
    )


def _evaluate_hybrid(strategies: List[Dict[str, Any]]) -> Dict[str, Any]:
    statuses = [s.get("applicability_status") for s in strategies if s.get("strategy_id") != "hybrid"]
    if all(st == "INSUFFICIENT_DATA" for st in statuses):
        return _strategy(
            "hybrid",
            "INSUFFICIENT_DATA",
            rationale=["单项策略均数据不足，无法设计组合方案"],
            known_data=[f"peer_statuses={statuses}"],
            missing_data=["loss_estimate", "retention_appetite", "verified controls"],
            assumptions=[],
            limitations=[],
            next_steps=["先补齐 Task 1 可选字段与 Phase 1 闭环"],
        )
    return _strategy(
        "hybrid",
        "REQUIRES_REVIEW",
        rationale=[
            "多数企业采用自留+控制+转移组合",
            "组合比例须基于损失曲线、资本成本与保单条款，当前数据不支持自动配比",
        ],
        known_data=[f"peer_statuses={statuses}"],
        missing_data=["verified loss distribution", "premium/indemnity scenarios"],
        assumptions=["组合方案需三方（企业/经纪/核保）共识"],
        limitations=["不输出最优组合比例；非精算认证"],
        next_steps=["召开风险融资 workshop", "对 REQUIRES_REVIEW 策略逐项关闭缺口"],
    )


def _ranking(fin_input: Dict[str, Any], strategies: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not _loss_data_usable(fin_input):
        return {
            "ranking_status": "INSUFFICIENT_DATA",
            "ordered_strategy_ids": None,
            "note": "缺少可信损失估计，不对策略排序",
        }
    appetite = (fin_input.get("optional") or {}).get("retention_appetite") or {}
    if appetite.get("quality") not in ("verified", "reported", "estimated"):
        return {
            "ranking_status": "REQUIRES_REVIEW",
            "ordered_strategy_ids": None,
            "note": "有损失线索但自留意愿未核验，仅建议人工排序",
        }
    # 仍不给伪精确顺序：仅 provisional 提示
    order = []
    for sid in ("control_mitigation", "insurance_transfer", "risk_retention", "hybrid"):
        st = next((s for s in strategies if s["strategy_id"] == sid), {})
        if st.get("applicability_status") not in ("INSUFFICIENT_DATA", "NOT_MAPPED", "OUT_OF_SCOPE"):
            order.append(sid)
    return {
        "ranking_status": "provisional_suggestion",
        "ordered_strategy_ids": order or None,
        "note": "provisionally ordered for discussion only — not statistically optimal",
    }


def build_risk_financing_strategies(
    record: dict,
    *,
    risk_id: str,
    dim_slug: Optional[str] = None,
) -> Dict[str, Any]:
    fin_input = build_risk_financing_input(record, risk_id=risk_id, dim_slug=dim_slug)
    validation = validate_risk_financing_input(fin_input)
    _, parsed_slug = parse_risk_id(risk_id)
    slug = dim_slug or parsed_slug
    transfer = build_transfer_assessment(record, risk_id=risk_id, dim_slug=slug)

    strategies = [
        _evaluate_retention(fin_input),
        _evaluate_control(fin_input),
        _evaluate_insurance_transfer(fin_input, transfer),
    ]
    strategies.append(_evaluate_hybrid(strategies))
    ranking = _ranking(fin_input, strategies)

    return {
        "ok": True,
        "engine_version": "phase2-strategy-v1",
        "risk_id": risk_id,
        "enterprise_id": fin_input.get("enterprise_id"),
        "risk_dimension": fin_input.get("risk_dimension"),
        "input_validation_status": validation.get("validation_status"),
        "strategies": strategies,
        "ranking": ranking,
        "disclaimer": "市场参考决策支持；非报价、非承保、非投保指令；全部策略默认需人工复核",
        "review_status": "pending_review",
    }
