# GET /api/risks/{risk_id}/transfer-assessment

**只读** · 非报价/非承保

**risk_id：** `{record_id}` 或 `{record_id}__{erm_dimension_id}`（如 `92842f4e__financial`）

**响应字段：** transfer_status、candidate_insurance_lines、limit_suggestion（无数值时 null）、rfq_evidence_checklist、limitations、review_status

**实现：** `erm_transfer_assessment.py` · 路由 `web_app/app.py`
