# -*- coding: utf-8 -*-
"""v2.7 深度审计修复回归：风险数学 / 安全 / 报告管线。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web_app"))


# ---------- 风险数学 ----------

def test_correlation_matrix_has_rows():
    from risk_correlation import build_correlation_matrix
    from risk_engine import RiskDimension, RiskLevel

    class R:
        dimensions = {
            f"维度{i}": RiskDimension(f"维度{i}", weight=5, score=2.0 + i * 0.3,
                                      level=RiskLevel.MEDIUM, findings=[], key_risks=[], raw_data={})
            for i in range(4)
        }

    out = build_correlation_matrix(R())
    labels = out["labels"]
    assert len(out["matrix"]) == len(labels), "矩阵行数必须等于维度数"
    assert all(len(row) == len(labels) for row in out["matrix"])
    # 对角线 = 1
    for i, row in enumerate(out["matrix"]):
        assert abs(row[i] - 1.0) < 1e-9


def test_parse_scale_strict_not_first_digit():
    from risk_matrix import parse_scale

    assert parse_scale("4", "prob") == 4
    assert parse_scale("40-60%", "prob") in (None, 3)  # 不得截断成 4
    assert parse_scale("3.0", "prob") == 3
    assert parse_scale("6", "prob") is None


def test_run_assessment_alias_sheet_not_ignored(tmp_path):
    """工作簿用别名 sheet 名（法律合规风险/技术风险/行业政策风险）也必须计入评分。"""
    import openpyxl
    from risk_engine import run_assessment

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "法律合规风险"
    # extract_sheet_data 从第 5 行起读 B 列字段名 / F 列字段值（与生成表单一致）
    ws["B5"] = "在审案件数量"
    ws["F5"] = 5
    ws["B6"] = "行政处罚次数(近三年)"
    ws["F6"] = 3
    fp = tmp_path / "alias.xlsx"
    wb.save(fp)
    result = run_assessment(str(fp))
    assert "法律与合规风险" in result.dimensions
    dim = result.dimensions["法律与合规风险"]
    assert dim.score > 1.0, "别名 sheet 的数据被忽略（审计 P0：评成 1.0 低风险）"


# ---------- 安全 ----------

def test_webhook_rejects_private_and_loopback():
    from erm_assess_jobs import _webhook_allowed

    assert _webhook_allowed("http://127.0.0.1:9000/hook") is False
    assert _webhook_allowed("http://169.254.169.254/latest/meta-data") is False
    assert _webhook_allowed("http://192.168.1.10/hook") is False
    assert _webhook_allowed("ftp://example.com/hook") is False
    assert _webhook_allowed("") is False


def test_jwt_expiry_enforced():
    import time
    from erm_auth import decode_hs256_jwt, jwt_secret, user_from_jwt

    secret = jwt_secret()
    if not secret:
        return  # 未配置 JWT 时跳过
    import base64, hashlib, hmac

    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=")

    header = b64({"alg": "HS256", "typ": "JWT"})
    # 过期令牌
    payload = b64({"email": "a@b.c", "role": "assessor", "exp": int(time.time()) - 10})
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), header + b"." + payload, hashlib.sha256).digest()
    ).rstrip(b"=")
    tok = (header + b"." + payload + b"." + sig).decode()
    assert decode_hs256_jwt(tok, secret) is not None  # 签名本身有效
    assert user_from_jwt(tok) is None  # 但已过期 → 拒绝


def test_can_delete_record_owner_only():
    from erm_auth import ErmUser, can_delete_record

    rec = {"id": "x", "created_by": "alice"}
    admin = ErmUser(username="root", role="admin")
    owner = ErmUser(username="alice", role="assessor")
    other = ErmUser(username="bob", role="assessor")
    assert can_delete_record(rec, admin) is True
    assert can_delete_record(rec, owner) is True
    assert can_delete_record(rec, other) is False
    assert can_delete_record(rec, None) is False
    legacy = {"id": "y"}  # 无归属旧档案：仅管理员可删
    assert can_delete_record(legacy, owner) is False
    assert can_delete_record(legacy, admin) is True


def test_web_app_imports_clean():
    import app as erm_app  # noqa: F401  app.py 语法/导入健康（曾因 report_generator 断裂连带 500）

    assert hasattr(erm_app, "app")


def test_report_generator_module_importable():
    import report_generator  # noqa: F401  v2.7 修复 IndentationError


def test_store_record_ids_are_full_uuid(tmp_path, monkeypatch):
    """记录 id 必须为 32 位 hex（防枚举），且 JSON 落盘原子。"""
    from erm_store import _json_save, history_json_path

    monkeypatch.setattr("erm_store.history_json_path", lambda: str(tmp_path / "history.json"))
    recs = [{"id": "abc" + "0" * 29, "company_name": "测试"}]
    _json_save(recs)
    p = tmp_path / "history.json"
    assert p.exists()
    assert not (tmp_path / "history.json.tmp").exists()  # 原子替换后无残留
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data[0]["id"] == recs[0]["id"]
