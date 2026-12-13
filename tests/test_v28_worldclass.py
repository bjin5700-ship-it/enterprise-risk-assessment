# -*- coding: utf-8 -*-
"""v2.8 世界级对齐回归：FAIR-lite · 场景库 · 集团传导 · 财报接入 · 模型验证 · EN 报告 · KRI 直推 · 租户绑定。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))


# ---------- A2 FAIR-lite ----------

def test_loss_quantification_outputs_money_bands():
    from risk_fair import run_loss_quantification
    from risk_engine import RiskDimension, RiskLevel

    class R:
        overall_score = 2.4
        dimensions = {
            "财务风险": RiskDimension("财务风险", weight=18, score=3.2, level=RiskLevel.HIGH, findings=[], key_risks=[], raw_data={}),
            "供应链风险": RiskDimension("供应链风险", weight=10, score=2.6, level=RiskLevel.MEDIUM, findings=[], key_risks=[], raw_data={}),
        }

    out = run_loss_quantification(R(), {"企业基本信息": {"年营业额(万元)": 80000}})
    assert out["ok"] is True
    assert out["total_ale_p90_wan"] >= out["total_ale_p50_wan"] >= 0
    assert out["risks"], "应至少输出一个维度的损失行"
    assert out["size_factor"] > 0 and "年营业额" in out["size_basis"]
    assert any("非精算" in c for c in out["caveats"])


def test_loss_quantification_gate_blocks_low_confidence():
    from risk_fair import run_loss_quantification
    from risk_engine import RiskDimension, RiskLevel

    class R:
        overall_score = 2.0
        dimensions = {"经营风险": RiskDimension("经营风险", weight=10, score=2.8, level=RiskLevel.MEDIUM, findings=[], key_risks=[], raw_data={})}

    out = run_loss_quantification(R(), {}, confidence_pct=20.0)
    assert out["gate_blocked"] is True
    assert any("禁止引用" in c for c in out["caveats"])


# ---------- B10 场景库 ----------

def test_scenario_library_and_apply():
    from scenario_library import list_scenarios, get_scenario, apply_scenario
    from risk_engine import RiskDimension, RiskLevel

    lib = list_scenarios(industry="制造业")
    assert lib["total"] >= 30
    assert lib["matched"] >= 1
    s = get_scenario("ransomware-full")
    assert s and "技术与信息安全风险" in s["shock"]

    class R:
        overall_score = 2.0
        dimensions = {
            "技术与信息安全风险": RiskDimension("技术与信息安全风险", weight=8, score=2.0, level=RiskLevel.MEDIUM, findings=[], key_risks=[], raw_data={}),
            "无关维度": RiskDimension("无关维度", weight=5, score=1.2, level=RiskLevel.LOW, findings=[], key_risks=[], raw_data={}),
        }

    out = apply_scenario(R(), "ransomware-full", 1.0)
    assert out["ok"] and out["overall_after"] > out["overall_before"]
    bumped = [d for d in out["shocked_dimensions"] if d["dimension"] == "技术与信息安全风险"]
    assert bumped and bumped[0]["after"] > 2.0
    assert any("非预测" in d["disclaimer"] for d in [out])


# ---------- B7 集团传导 ----------

def test_group_graph_propagation(tmp_path):
    from erm_group_graph import load_group_config, propagate

    cfg = {
        "entities": [
            {"id": "hq", "name": "集团总部", "type": "parent", "overall_score": 3.0},
            {"id": "sub", "name": "子公司", "type": "subsidiary", "overall_score": 1.5},
        ],
        "edges": [
            {"from": "hq", "to": "sub", "kind": "equity", "weight": 1.0},
            {"from": "sub", "to": "hq", "kind": "supply", "weight": 0.5},
        ],
    }
    p = tmp_path / "group.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    loaded = load_group_config(str(p))
    out = propagate(loaded)
    assert out["ok"] and out["entity_count"] == 2
    sub = next(n for n in out["nodes"] if n["id"] == "sub")
    assert sub["propagation_delta"] > 0, "母公司高风险应向子公司传导"
    assert out["group_score_after"] >= out["group_score_before"]
    assert out["top_propagation_paths"]


def test_group_graph_empty_config_ok():
    from erm_group_graph import load_group_config, propagate
    out = propagate(load_group_config(str(Path(__file__).resolve().parents[1] / "config" / "__nonexistent__.json")))
    assert out["ok"] is False and "无集团实体配置" in out["error"]


# ---------- A1 财报接入 ----------

def test_financial_import_text_derives_ratios():
    from data_financials import import_financials

    text = """资产总计 85,600万元
负债合计 52,300万元
营业收入 41,200万元
净利润 3,150万元
流动资产 30,000万元
流动负债 20,000万元
经营活动产生的现金流量净额 5,800万元"""
    out = import_financials(text=text)
    assert out["ok"] is True
    f = out["fields"]
    assert f["资产负债率(%)"] == 61.1
    assert f["流动比率"] == 1.5
    assert f["净利率(%)"] == 7.65
    assert f["经营性现金流净额(万元)"] == 5800
    assert out["confidence"] >= 60
    # 亿折算
    out2 = import_financials(text="营业收入 4.12亿元")
    assert out2["fields"]["年营业额(万元)"] == 41200


def test_financial_import_empty_rejected():
    from data_financials import import_financials

    out = import_financials(text="无任何科目的文本 abc")
    assert out["ok"] is False


# ---------- A4 模型验证 ----------

def test_model_validation_report():
    from model_validation import run_validation

    rep = run_validation(save_artifact=False)
    assert rep["ok"] and rep["engine"]["dimensions"] >= 15
    assert rep["parameter_provenance"], "权重表必须可溯源"
    assert "max_overall_shift_by_dim" in rep["sensitivity"]
    assert len(rep["known_limitations"]) >= 5


# ---------- A5 EN 报告 ----------

def test_en_board_report_builds_html():
    from report_english import build_en_board_report

    result = {
        "company_name": "测试企业", "overall_score": 2.1, "overall_level": "中等风险",
        "assessed_at": "2026-12-13T00:00:00",
        "dimensions": {"财务风险": {"score": 3.0, "weight": 18, "level": "高风险", "key_risks": ["债务集中"]}},
        "analytics": {"confidence": {"score": 65}, "erm_maturity": {"level": 3},
                       "loss_quantification": {"total_ale_p50_wan": 12.5, "total_ale_p90_wan": 40.2,
                                                "top_contributor": "财务风险", "top_contributor_share_pct": 55.0,
                                                "assumptions": ["规模因子 ×1.0"], "risks": [
                                                    {"dimension": "财务风险", "driver": "流动性紧张", "lef_per_year": 0.3,
                                                     "ale_p50_wan": 12.5, "ale_p90_wan": 40.2}]},
                       "kri_dashboard": {"kris": [{"name": "资产负债率", "value": 61, "unit": "%", "target": "≤65", "status": "green"}]}},
    }
    out = build_en_board_report(result, analytics=result["analytics"])
    assert out["ok"] and "<html" in out["html"]
    assert "Financial" in out["html"] and "Moderate" in out["html"]
    assert "ALE P90" in out["html"] and "40.2" in out["html"]


# ---------- B8 KRI 直推 ----------

def test_kri_push_evaluates_and_records(tmp_path):
    import erm_kri_intake as ki

    db_path = str(tmp_path / "kpi_timeseries.json")
    out = ki.record_kri_push("测试企业", [
        {"kri": "资产负债率(%)", "value": 90},
        {"kri": "流动比率", "value": 0.8},
        {"kri": "净利率(%)", "value": 8},
    ], source="ERP", path=db_path)
    assert out["ok"] and out["accepted"] == 3
    statuses = {a["kri"]: a["status"] for a in out["alerts"]}
    assert statuses.get("资产负债率(%)") in ("amber", "red")  # 高负债率应越限
    assert statuses.get("流动比率") in ("amber", "red")      # 低流动比率应越限
    assert statuses.get("净利率(%)", "green") == "green" or "净利率(%)" not in statuses
    db = json.loads(Path(db_path).read_text(encoding="utf-8"))
    assert db["测试企业"]["snapshots"][0]["push_values"][0]["value"] == 90


# ---------- A3 租户绑定 ----------

def test_user_tenant_binding_filters_history(tmp_path):
    from erm_auth import ErmUser, filter_history, user_allowed_tenants

    recs = [
        {"id": "1", "tenant_id": "hq", "company_name": "A"},
        {"id": "2", "tenant_id": "sub", "company_name": "B"},
        {"id": "demo-x", "company_name": "DEMO-C", "note": ""},
    ]

    class U:
        username = "bound-user"
        role = "assessor"

        def can_admin(self):
            return False

    import erm_auth as ea

    monkey_users = {"users": [{"username": "bound-user", "role": "assessor", "tenants": ["hq"]}]}
    fixture = tmp_path / "users.json"
    fixture.write_text(json.dumps(monkey_users, ensure_ascii=False), encoding="utf-8")
    orig = ea.USERS_FILE
    ea.USERS_FILE = str(fixture)
    try:
        allowed = user_allowed_tenants(U())
        assert allowed == ["hq"]
        visible = filter_history(recs, U())
        ids = [r["id"] for r in visible]
        assert "1" in ids and "2" not in ids and "demo-x" in ids
    finally:
        ea.USERS_FILE = orig


def test_admin_sees_all_tenants(monkeypatch):
    from erm_auth import ErmUser, user_allowed_tenants

    admin = ErmUser(username="root", role="admin")
    assert user_allowed_tenants(admin) is None
