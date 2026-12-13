# -*- coding: utf-8 -*-
"""ERM 维度 → 保险险种候选（v1 契约，只读映射，非承保确认）。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_ROOT = Path(__file__).resolve().parent
_CONFIG = _ROOT / "config" / "erm_insurance_mapping_v1.json"


@lru_cache(maxsize=1)
def load_mapping_config() -> Dict[str, Any]:
    if not _CONFIG.exists():
        return {"mapping_version": "v1", "dimensions": {}}
    return json.loads(_CONFIG.read_text(encoding="utf-8"))


def _alias_index(cfg: Dict[str, Any]) -> Dict[str, str]:
    idx: Dict[str, str] = {}
    for name, row in (cfg.get("dimensions") or {}).items():
        idx[name] = name
        for alias in row.get("aliases") or []:
            idx[str(alias)] = name
    return idx


def resolve_dimension_name(raw_name: str) -> Tuple[str, Optional[Dict[str, Any]]]:
    """返回 (canonical_name, row|None)。"""
    name = (raw_name or "").strip()
    if not name:
        return "", None
    cfg = load_mapping_config()
    idx = _alias_index(cfg)
    canon = idx.get(name)
    if not canon:
        return name, None
    return canon, (cfg.get("dimensions") or {}).get(canon)


def map_dimension_to_insurance(raw_name: str) -> Dict[str, Any]:
    canon, row = resolve_dimension_name(raw_name)
    cfg = load_mapping_config()
    if not row:
        return {
            "mapping_version": cfg.get("mapping_version", "v1"),
            "erm_dimension_id": None,
            "erm_dimension_name": raw_name,
            "canonical_name": canon or raw_name,
            "candidate_insurance_lines": [],
            "mapping_status": "unknown_dimension",
            "evidence_refs": [],
            "limitations": ["维度未在 erm_insurance_mapping_v1.json 登记，需人工复核"],
        }
    return {
        "mapping_version": cfg.get("mapping_version", "v1"),
        "erm_dimension_id": row.get("erm_dimension_id"),
        "erm_dimension_name": canon,
        "canonical_name": canon,
        "candidate_insurance_lines": list(row.get("candidate_insurance_lines") or []),
        "mapping_status": row.get("mapping_status") or "mapped",
        "evidence_refs": [],
        "limitations": ["候选险种非承保承诺；须经纪人/核保确认"],
    }


def all_scorer_dimension_names() -> List[str]:
    from risk_engine import SHEET_SCORERS

    return sorted(set(SHEET_SCORERS.keys()))


def validate_mapping_coverage() -> List[str]:
    """返回未覆盖的 scorer 维度名。"""
    cfg = load_mapping_config()
    known = set((cfg.get("dimensions") or {}).keys())
    for name in all_scorer_dimension_names():
        for alias in (cfg.get("dimensions") or {}).get(name, {}).get("aliases") or []:
            known.add(alias)
    missing = [n for n in all_scorer_dimension_names() if n not in known]
    return missing
