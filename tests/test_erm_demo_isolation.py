# -*- coding: utf-8
from erm_auth import filter_history, is_demo_record


def test_anonymous_only_sees_demo():
    records = [
        {"id": "demo-mfg", "company_name": "DEMO-制造"},
        {"id": "92842f4e", "company_name": "万得集团", "record_class": "production"},
    ]
    out = filter_history(records, None)
    assert all(is_demo_record(r) for r in out)
    assert len(out) == 1


def test_logged_in_sees_all():
    from erm_auth import ErmUser

    records = [
        {"id": "demo-mfg", "company_name": "DEMO-制造"},
        {"id": "92842f4e", "company_name": "万得集团"},
    ]
    out = filter_history(records, ErmUser(username="a", role="assessor"))
    assert len(out) == 2
