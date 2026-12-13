# ERM 8091 ↔ RiskOS3 8030 规范契约 v1

- 配置：`config/erm_riskos3_mapping_v1.json`
- 只读适配：`erm_riskos3_adapter.py`（**write_allowed: false**）
- 探测：`GET /api/bridge/riskos3/status`
- 规范视图：`GET /api/bridge/riskos3/canonical/{record_id}?link_riskos3=1`

**NOT_VERIFIED：** 8030 全量字段与 8091 JSON 主存 **未** 自动双向同步；匹配按企业名称只读关联。
