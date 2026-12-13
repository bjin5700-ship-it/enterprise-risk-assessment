# -*- coding: utf-8 -*-
"""v2.9 门禁封面 + 演示数据回归。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))

import pytest  # noqa: E402
from web_app.app import app as flask_app  # noqa: E402


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("INSURANCE_GATE_PASSWORD", "123456")
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as c:
        yield c


def test_pages_redirect_to_gate_without_cookie(client):
    for path in ("/", "/data-entry", "/report", "/solution"):
        r = client.get(path)
        assert r.status_code == 302, (path, r.status_code)
        assert "/gate" in r.headers.get("Location", ""), path


def test_gate_cover_renders_wallstreet_page(client):
    r = client.get("/gate")
    assert r.status_code == 200
    assert "CONFIDENTIAL" in r.text
    assert "CIRI" in r.text
    assert r.headers.get("Cache-Control", "").startswith("no-store")


def test_wrong_password_rejected(client):
    r = client.post("/gate", data={"password": "bad", "next": "/"}, follow_redirects=False)
    assert r.status_code == 303
    assert "error=1" in r.headers.get("Location", "")
    assert "erm_gate" not in (r.headers.get("Set-Cookie") or "")


def test_correct_password_enters(client):
    r = client.post("/gate", data={"password": "123456", "next": "/"}, follow_redirects=False)
    assert r.status_code == 303
    assert "erm_gate" in (r.headers.get("Set-Cookie") or "")
    page = client.get("/")
    assert page.status_code == 200
    assert "仪表盘" in page.data.decode("utf-8", "ignore") or "风险" in page.data.decode("utf-8", "ignore")


def test_open_redirect_protected(client):
    r = client.post("/gate", data={"password": "123456", "next": "//evil.example"}, follow_redirects=False)
    assert r.headers.get("Location", "").endswith("/")


def test_api_endpoints_not_gated(client):
    # API 层有自己的 RBAC；门禁只挡 UI 页面
    r = client.get("/api/health")
    assert r.status_code == 200


def test_demo_record_carries_v28_analytics():
    """刷新脚本后 demo 档案必须携带损失量化（全模拟数据展示）。"""
    import json

    data = json.loads((ROOT / "web_app" / "data" / "history.json").read_text(encoding="utf-8"))
    records = data.get("records") if isinstance(data, dict) else data
    demo = next((r for r in records if r.get("id") == "demo-mfg"), None)
    assert demo, "demo-mfg 档案缺失"
    analytics = (demo.get("assessment") or {}).get("analytics") or {}
    fq = analytics.get("loss_quantification") or {}
    assert fq.get("ok") is True, "demo-mfg 未注入 FAIR-lite 损失量化"
    assert (fq.get("risks") or []) and fq.get("total_expected_wan", 0) > 0
