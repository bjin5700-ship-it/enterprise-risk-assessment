# Phase 2 · 风险融资决策输入契约（v1）

**程序：** ERM-DATA-ENTRY-WORLD-CLASS · **工单：** ERM-20261015-05 Task 1  
**契约文件：** `config/erm_risk_financing_contract_v1.json`  
**实现：** `erm_risk_financing_contract.py`

## 目的

为「风险自留 / 控制 / 保险转移 / 混合方案」分析提供**可追溯、可校验**的输入包。  
**不是**报价、承保或投保指令。

## 核心输入（必填键，值可为 null）

复用 Phase 1 `erm_assessment_contract_v1` 维度行：

| 字段 | 说明 |
|------|------|
| enterprise_id | 档案 ID |
| risk_id | `{record_id}__{erm_dimension_id}` 或 record 级 |
| assessment_id | 同 record id |
| risk_dimension | 维度中文名 |
| inherent_risk | 1–4 引擎分，**非货币损失** |
| control_effectiveness | 控制有效性结构 |
| residual_risk | 剩余风险（常 null / pending） |
| evidence_refs | 发现/证据摘要 |
| assessment_timestamp | assessed_at |
| rule_version | 评分规则版本 |
| record_class | demo / production |
| assessment_status | complete / insufficient_data |
| source | 固定 `erm_8091` |

## 可选融资字段（默认 unknown）

均在 `optional` 对象下，采用 **qualified value** 形状：

`value`, `unit`, `currency`, `time_horizon`, `method`, `loss_type`, `source`, `as_of`, `quality`

| 字段 | 用途 |
|------|------|
| gross_loss_estimate | 毛损失估计（须声明 method 与 loss_type） |
| loss_frequency | 发生频率 |
| retention_appetite | 自留意愿/能力 |
| control_cost | 控制措施成本 |
| existing_insurance | 已有保单摘要（无核验则限额/免赔为 null） |
| exposure_horizon | 暴露时间范围 |
| data_confidence | 整体置信度与缺口 |

## 硬性规则

1. **不得**将 `inherent_risk` 等同于 `gross_loss_estimate.value`。  
2. **不得**将缺失损失默认设为 0。  
3. **不得**混用 historical / scenario / statistical_expected 而不标注 `loss_type`。  
4. 未经核验的限额、免赔、费率 **必须为 null**。  
5. Phase 1 限制（SCP 部署、保险 Git TLS、JSON 主存）**不**因 Phase 2 启动而视为已关闭。

## API（只读）

```
GET /api/risks/{risk_id}/risk-financing-input
```

鉴权与 `GET /api/risks/{risk_id}/transfer-assessment` 相同。

响应含 `validation` 块（`validation_status`: pass | pass_with_warnings | fail）。

## 验收产物

- `artifacts/erm_risk_financing_input_validation.json` — 由 `scripts/erm_risk_financing_input_validate.py` 生成
