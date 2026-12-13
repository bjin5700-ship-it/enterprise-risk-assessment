# -*- coding: utf-8 -*-
"""v2.10 技术深化回归：证据似然比·真贝叶斯 · 回测框架 · FAIR 对数正态 · 天眼查错误暴露。"""
from __future__ import annotations

import math
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))


# ---------- 证据似然比 + 真贝叶斯 ----------

def test_evidence_flat_prior_is_identity():
    from evidence_likelihood import compute_evidence_posterior
    # 未查证（None）= 无信息 → 后验恒等于先验
    out = compute_evidence_posterior({"lawsuit": None, "dishonest": None, "penalty": None}, 2.5)
    assert out["ok"] is True
    assert abs(out["total_likelihood_ratio"] - 1.0) < 1e-6
    assert abs(out["reference_score"] - 2.5) < 0.05
    assert all(s["observed"] is False for s in out["streams"])
    assert out["does_not_score"] is True and out["requires_human_confirm"] is True


def test_evidence_confirmed_zero_is_favorable_evidence():
    """「查过且确认零命中」是合法利好证据（与未查证严格区分）。"""
    from evidence_likelihood import compute_evidence_posterior
    out = compute_evidence_posterior({"lawsuit": 0, "dishonest": 0, "penalty": 0}, 2.5)
    assert out["total_likelihood_ratio"] < 1.0
    assert out["reference_score"] < 2.5
    assert all(s["observed"] is True for s in out["streams"])


def test_evidence_monotonic_in_counts():
    from evidence_likelihood import compute_evidence_posterior
    # 单流（其余未查证）：严格递增（取未饱和区段）
    prev = None
    for k in (0, 4, 6, 8):
        out = compute_evidence_posterior({"lawsuit": k, "dishonest": None, "penalty": None}, 2.5)
        assert out["reference_score"] > (prev if prev is not None else 0)
        prev = out["reference_score"]
    assert out["reference_score"] > 2.5
    # 全流确认零/计数：单调不减，两端可饱和
    seq = [compute_evidence_posterior({"lawsuit": k, "dishonest": 0, "penalty": 0}, 2.5)["reference_score"]
           for k in (0, 3, 8, 20)]
    assert seq[0] <= seq[1] <= seq[2] <= seq[3]
    assert seq[0] == seq[1] == 1.0  # 低位饱和（对数几率下限 + 分数下限）
    assert seq[3] == 5.0            # 高位饱和


def test_evidence_rare_event_is_strong_evidence():
    """失信（λ_lo=0.04/年）出现 1 条的证据力应远超第 1 条诉讼。"""
    from evidence_likelihood import compute_evidence_posterior
    lr_dishonest = compute_evidence_posterior({"lawsuit": 0, "dishonest": 1, "penalty": 0}, 2.5)
    lr_lawsuit = compute_evidence_posterior({"lawsuit": 1, "dishonest": 0, "penalty": 0}, 2.5)
    assert lr_dishonest["total_likelihood_ratio"] > lr_lawsuit["total_likelihood_ratio"]


def test_evidence_log_odds_cap_bounds_extreme_counts():
    """海量计数：单流 LR 如实报告，总漂移封顶 ±8（对应 1–5 全量程）。"""
    import math
    from evidence_likelihood import compute_evidence_posterior, LOG_ODDS_CAP
    out = compute_evidence_posterior({"lawsuit": 500, "dishonest": 500, "penalty": 500}, 2.5)
    assert out["total_likelihood_ratio"] <= math.exp(LOG_ODDS_CAP) + 1.0
    assert out["log_odds_cap_applied"] is True
    assert out["reference_score"] <= 5.0
    # 未触发封顶时 flag 应为 False
    mid = compute_evidence_posterior({"lawsuit": 2, "dishonest": None, "penalty": None}, 2.5)
    assert mid["log_odds_cap_applied"] is False


def test_evidence_negative_evidence_pulls_score_down():
    from evidence_likelihood import compute_evidence_posterior
    out = compute_evidence_posterior({"lawsuit": 0, "dishonest": 0, "penalty": 0}, 3.2)
    # λ_hi ≫ λ_lo：零计数是「未观测到抬升迹象」的证据（P(no event|H+) < P(no event|H-)）
    assert out["total_likelihood_ratio"] < 1.0
    assert out["reference_score"] < 3.2


def test_evidence_summarize_counts_categories():
    from evidence_likelihood import summarize_external_evidence
    evidence = [{"category": "lawsuit"}, {"category": "lawsuit"},
                {"category": "dishonest"}, {"category": "penalty"}]
    out = summarize_external_evidence(evidence, 2.8, industry="建筑")
    by = {s["stream"]: s["count"] for s in out["streams"]}
    assert by == {"lawsuit": 2, "dishonest": 1, "penalty": 1}
    assert out["industry_multiplier"] == 1.5


# ---------- 回测框架 ----------

def _write_outcomes(tmp_path: Path, rows):
    import json
    p = tmp_path / "outcomes.json"
    p.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return str(tmp_path)


def test_backtest_outcome_validation(tmp_path):
    from erm_backtest import record_outcome
    try:
        record_outcome(str(tmp_path), {"occurred": True})
        assert False, "缺 company_name 应报错"
    except ValueError:
        pass
    try:
        record_outcome(str(tmp_path), {"company_name": "甲公司"})
        assert False, "缺 occurred 应报错"
    except ValueError:
        pass
    try:
        record_outcome(str(tmp_path), {"company_name": "甲公司", "occurred": True})
        assert False, "occurred=true 缺 occurred_at 应报错"
    except ValueError:
        pass
    entry = record_outcome(str(tmp_path), {"company_name": "甲公司", "occurred": False,
                                           "note": "观察期满未出事"})
    assert entry["occurred"] is False and entry["id"].startswith("oc-")


def test_backtest_auc_on_synthetic_signal(tmp_path):
    """有判别力的合成样本：AUC 应显著 > 0.5；全负类：AUC 应为 None。"""
    from erm_backtest import compute_backtest_metrics, score_to_prob

    history, outcomes = [], []
    for i in range(40):
        score = 2.0 + (i % 10) * 0.3  # 2.0–4.7 有梯度
        history.append({"id": f"r{i}", "company_name": f"公司{i}",
                        "overall_score": round(score, 2),
                        "assessed_at": "2026-01-15T00:00:00+00:00"})
        if score >= 3.2:  # 高分企业更常出事
            outcomes.append({"company_name": f"公司{i}", "occurred": True,
                             "occurred_at": "2026-06-01", "category": "penalty"})
        else:
            outcomes.append({"company_name": f"公司{i}", "occurred": False,
                             "note": "未出事", "created_at": "2027-01-15T00:00:00+00:00"})
    m = compute_backtest_metrics(history, outcomes, data_root=str(tmp_path))
    assert m["ok"] is True
    assert m["n_assessments_used"] == 40
    assert m["auc"] is not None and m["auc"] > 0.7
    assert 0.0 <= m["brier"] <= 1.0
    assert m["calibration_table"] and len(m["calibration_table"]) == 5
    # 工件落盘
    assert (tmp_path / "backtest_latest.json").is_file()

    only_neg = compute_backtest_metrics(history, [], data_root="")
    assert only_neg["auc"] is None and only_neg["n_assessments_used"] == 0


def test_backtest_horizon_window_respected(tmp_path):
    """事件落在评估日之前或观察窗之外 → 不计为 y=1。"""
    from erm_backtest import compute_backtest_metrics
    history = [{"id": "r1", "company_name": "某公司", "overall_score": 4.0,
                "assessed_at": "2026-06-01T00:00:00+00:00"}]
    outcomes = [{"company_name": "某公司", "occurred": True, "occurred_at": "2025-01-01"}]
    m = compute_backtest_metrics(history, outcomes, data_root=str(tmp_path))
    # 事件早于评估日 → 落在观察窗之外 → 计 y=0（评估未预测到观察窗内事件）
    assert m["n_assessments_used"] == 1 and m["auc"] is None

    outcomes = [{"company_name": "某公司", "occurred": True, "occurred_at": "2028-01-01"}]
    m = compute_backtest_metrics(history, outcomes, data_root=str(tmp_path))
    assert m["n_assessments_used"] == 1 and m["auc"] is None  # 全负类


def test_backtest_verdict_requires_min_sample():
    from erm_backtest import compute_backtest_metrics
    m = compute_backtest_metrics([], [], data_root="")
    assert "样本不足" in m["verdict"]


# ---------- FAIR 对数正态 ----------

def test_fair_lognormal_params_recover_anchors():
    from risk_fair import _lognormal_params, _Z95
    mode, high = 500.0, 500.0 * 2.6
    mu, sigma = _lognormal_params(mode, high)
    # 众数锚点精确恢复：mode = exp(μ - σ²)
    assert abs(math.exp(mu - sigma * sigma) - mode) < 1e-6 * mode
    # P95 锚点恢复：exp(μ + z·σ) ≈ high
    assert abs(math.exp(mu + _Z95 * sigma) - high) < 1e-6 * high


def test_fair_loss_quantification_regression_and_tail():
    from risk_fair import run_loss_quantification
    from risk_engine import RiskDimension, RiskLevel

    class R:
        overall_score = 2.4
        dimensions = {
            "财务风险": RiskDimension("财务风险", weight=18, score=3.2, level=RiskLevel.HIGH,
                                      findings=[], key_risks=[], raw_data={}),
            "供应链风险": RiskDimension("供应链风险", weight=10, score=2.6, level=RiskLevel.MEDIUM,
                                        findings=[], key_risks=[], raw_data={}),
        }

    out = run_loss_quantification(R(), {"企业基本信息": {"年营业额(万元)": 80000}})
    assert out["ok"] is True
    assert out["total_ale_p90_wan"] >= out["total_ale_p50_wan"] >= 0
    assert out["risks"] and out["risks"][0]["severity_model"] == "lognormal"
    assert any("对数正态" in a for a in out["assumptions"])


# ---------- 天眼查适配器：错误必须暴露 ----------

class _FakeResp:
    def __init__(self, body: bytes):
        self._body = body
    def read(self):
        return self._body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def test_tianyancha_quota_error_surfaces(monkeypatch):
    """HTTP 200 + error_code=300007 必须 raise，不得静默返回空列表。"""
    import data_external_risk as der

    calls = {"n": 0}

    def fake_urlopen(req, timeout=0):
        calls["n"] += 1
        return _FakeResp(b'{"error_code":300007,"reason":"\\u5269\\u4f59\\u6b21\\u6570\\u4e0d\\u8db3"}')

    monkeypatch.setattr(der.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("TIANYANCHA_TOKEN", "dummy-token")
    try:
        der._fetch_tianyancha("测试公司")
        assert False, "error_code 应触发 RuntimeError"
    except RuntimeError as exc:
        assert "300007" in str(exc)
    assert calls["n"] == 1  # 首个端点即抛，不烧配额


def test_tianyancha_prefers_company_name_keyword(monkeypatch):
    import data_external_risk as der

    seen_keywords = []

    def fake_urlopen(req, timeout=0):
        from urllib.parse import urlparse, parse_qs
        seen_keywords.append(parse_qs(urlparse(req.full_url).query).get("keyword", [""])[0])
        return _FakeResp(b'{"result": {"result": []}}')

    monkeypatch.setattr(der.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("TIANYANCHA_TOKEN", "dummy-token")
    records = der._fetch_tianyancha("华为技术有限公司")
    assert records == []
    assert seen_keywords and seen_keywords[0] == "华为技术有限公司"
