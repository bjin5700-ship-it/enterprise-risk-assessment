# -*- coding: utf-8 -*-
"""集团实体风险传导图（v2.8）——把「租户汇总」升级为「依赖图上的风险传导」。

实体与边来自 config/group_entities_v1.json：
{
  "entities": [
    {"id": "hq", "name": "集团总部", "tenant_id": "hq", "type": "parent",
     "latest_record_id": "…", "overall_score": 1.9},
    {"id": "sub-a", "name": "子公司A", "type": "subsidiary", "overall_score": 2.6}
  ],
  "edges": [
    {"from": "hq", "to": "sub-a", "kind": "equity", "weight": 1.0, "note": "100% 控股"},
    {"from": "sub-a", "to": "hq",  "kind": "supply", "weight": 0.6, "note": "A 向总部供货占比 60%"}
  ]
}

传导模型（透明加权，非黑箱）：
- equity 边：母公司治理/财务风险向子公司传导（weight=持股强度）
- supply 边：供应商实体风险按依赖占比传导至下游
- 实体「受传导后评分」= clip(自身评分 + Σ 上游分数增量 × weight × kind_factor, 1, 4)
- kind_factor：equity=0.25（治理/担保通道），supply=0.35（断供/应收通道）
- 集团综合 = 实体加权均值（parent 权重 2，其余 1），并输出 Top 传导路径
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "group_entities_v1.json"
KIND_FACTOR = {"equity": 0.25, "supply": 0.35, "guarantee": 0.30, "data": 0.20}

GRAPH_VERSION = "v1"


def load_group_config(path: Optional[str] = None) -> Dict[str, Any]:
    p = Path(path) if path else CONFIG_PATH
    if not p.exists():
        return {"entities": [], "edges": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {
            "entities": [e for e in (data.get("entities") or []) if isinstance(e, dict) and e.get("id")],
            "edges": [e for e in (data.get("edges") or []) if isinstance(e, dict) and e.get("from") and e.get("to")],
        }
    except (json.JSONDecodeError, OSError):
        return {"entities": [], "edges": []}


def save_group_config(data: Dict[str, Any], path: Optional[str] = None) -> None:
    p = Path(path) if path else CONFIG_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = str(p) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _entity_score(e: Dict[str, Any]) -> float:
    try:
        return float(e.get("overall_score") or 0)
    except (TypeError, ValueError):
        return 0.0


def propagate(cfg: Dict[str, Any], rounds: int = 3) -> Dict[str, Any]:
    """多轮传导直到收敛（分数增量沿边流动，rounds 上限防环）。"""
    entities = {e["id"]: dict(e) for e in cfg.get("entities") or []}
    edges = cfg.get("edges") or []
    if not entities:
        return {"ok": False, "error": "无集团实体配置（config/group_entities_v1.json）"}

    scores = {eid: _entity_score(e) or 1.0 for eid, e in entities.items()}
    base_scores = dict(scores)
    paths: Dict[str, List[str]] = {eid: [] for eid in entities}

    for _ in range(max(1, int(rounds))):
        deltas: Dict[str, float] = {}
        for edge in edges:
            src, dst = edge["from"], edge["to"]
            if src not in entities or dst not in entities or src == dst:
                continue
            factor = KIND_FACTOR.get(edge.get("kind") or "", 0.25)
            weight = float(edge.get("weight", 1.0))
            inc = (scores[src] - 1.0) * factor * weight * 0.5  # 传导增量 = 上游超额风险 × 通道 × 权重
            deltas[dst] = deltas.get(dst, 0.0) + inc
            if not paths[dst] or src not in paths[dst]:
                paths[dst] = paths.get(src, [src]) + [dst]
        if not deltas:
            break
        for eid, inc in deltas.items():
            scores[eid] = min(4.0, scores[eid] + inc)

    nodes = []
    for eid, e in entities.items():
        before = base_scores.get(eid, 1.0)
        after = round(scores[eid], 2)
        nodes.append({
            "id": eid,
            "name": e.get("name") or eid,
            "type": e.get("type") or "entity",
            "tenant_id": e.get("tenant_id") or "",
            "score_before": round(before, 2),
            "score_after": after,
            "propagation_delta": round(after - before, 2),
            "latest_record_id": e.get("latest_record_id") or "",
        })

    # 集团综合：parent 权重 2、其余 1
    wsum = sum(2.0 if n["type"] == "parent" else 1.0 for n in nodes) or 1.0
    group_before = sum((2.0 if n["type"] == "parent" else 1.0) * n["score_before"] for n in nodes) / wsum
    group_after = sum((2.0 if n["type"] == "parent" else 1.0) * n["score_after"] for n in nodes) / wsum

    # Top 传导路径（受传导增量最大的实体）
    top = sorted(nodes, key=lambda n: n["propagation_delta"], reverse=True)[:3]
    top_paths = [
        {
            "to": n["name"],
            "delta": n["propagation_delta"],
            "path": " → ".join(entities.get(pid, {}).get("name") or pid for pid in paths.get(n["id"], [n["id"]])),
        }
        for n in top if n["propagation_delta"] > 0.01
    ]

    return {
        "ok": True,
        "graph_version": GRAPH_VERSION,
        "entity_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes,
        "edges": edges,
        "group_score_before": round(group_before, 2),
        "group_score_after": round(group_after, 2),
        "group_delta": round(group_after - group_before, 2),
        "top_propagation_paths": top_paths,
        "methodology": "受传导评分 = 自身评分 + Σ 上游超额风险 × 通道因子(equity .25 / supply .35) × 边权重；多轮至收敛（≤3 轮）",
        "caveats": ["实体评分为各租户最新评估；未评估实体按 1.0（低风险）参与传导，可能低估。",
                    "依赖权重为配置值，建议每年与股权/采购占比复核。"],
    }


def run_group_graph(path: Optional[str] = None) -> Dict[str, Any]:
    cfg = load_group_config(path)
    return propagate(cfg)
