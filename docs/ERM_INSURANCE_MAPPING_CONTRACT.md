# ERM ↔ 保险映射契约 v1

- 配置文件：`config/erm_insurance_mapping_v1.json`
- 代码：`erm_insurance_mapping.py` · insurance 侧 `services/erm_risk_bridge.resolve_erm_dimension`
- 原则：未知维度 → `unknown_dimension`，不静默丢弃；`requires_review` 不视为可保确认
- 28 险种目录来源：`insurance-proposal` `LINE_CATALOG`（断言 28 行）
