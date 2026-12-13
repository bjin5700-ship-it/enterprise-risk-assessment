# Transfer Assessment API 契约

**Route:** `GET /api/risks/{risk_id}/transfer-assessment`

**risk_id:** `{record_id}` 或 `{record_id}__{erm_dimension_id}`

**Auth:** 与 history 相同（匿名仅 demo 档案）

**Nullable by design:** `limit_suggestion.suggested_limit`, `retention_analysis.recommended_retention`, `residual_risk_score`

**Errors:** 400 invalid_risk_id · 404 record_not_found · 401 ERR-ERM-AUTH

**transfer_status enum:** candidate_for_transfer | conditional | not_recommended | insufficient_data | …
