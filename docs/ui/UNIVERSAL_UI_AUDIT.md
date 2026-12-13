# Universal UI Audit — ERM（enterprise-risk-assessment）

**审计日期：** 2026-10-15  
**生产入口：** https://sentinel-risk.cn/erm/data-entry（Nginx Basic Auth + 应用 RBAC）  
**代码路径：** `D:\_Work\01_Projects\enterprise-risk-assessment\web_app`

## 1. 技术栈（真实）

| 层 | 技术 |
|----|------|
| 后端 | Flask `web_app/app.py` |
| 模板 | Jinja2：`base.html` + 子页 |
| 样式 | 单文件 `static/css/common.css`（~1050 行，含多轮主题叠加） |
| 脚本 | `static/js/common.js` + 页内脚本 |
| 图表 | Chart.js CDN |
| 字体 | Inter + Noto Sans SC（Google Fonts） |

## 2. 页面清单

| 路由 | 模板 | 类型 |
|------|------|------|
| `/` | index.html | 仪表盘 |
| `/data-entry` | data_entry.html | 表单 / 工作流（高密度） |
| `/report` | report.html | 报告 / 图表 |
| `/solution` | solution.html | 方案 / 行动项 |
| `/login` | login.html | 认证 |

## 3. 发现的问题（基线）

| ID | 严重度 | 问题 |
|----|--------|------|
| U1 | 中 | `common.css` 存在多套 `:root` 与 `!important` 叠加，维护成本高 |
| U2 | 中 | `data_entry.html` 大量 inline style，通知区视觉噪音 |
| U3 | 低 | 录入页集成区（ERP/OAuth/推送）默认全展开，首屏信息过载 |
| U4 | 低 | 登录页未使用独立布局类，与侧栏壳层共存 |
| U5 | 已缓解 | v8 / Clean Matrix 已引入浅色侧栏与表格规范，但与顶部旧规则仍部分冲突 |
| U6 | 信息 | 生产需 Basic Auth，浏览器自动化需凭据 |

## 4. UI 质量评分（本系统，审计时）

| 维度 | 分（1–5） | 说明 |
|------|-----------|------|
| 排版与层级 | 3.5 | 表格/卡片已统一；录入页标题重复 |
| 组件一致性 | 3.5 | btn/card/notice 已对齐 accent |
| 信息密度 | 3.0 | data-entry 偏重 |
| 响应式 | 3.0 | 768px 侧栏折叠已有 |
| 可访问性 | 2.5 | focus 部分有；未全站 audit |
| **综合** | **3.2** | 可投产，需录入页与文档化令牌 |

## 5. 未覆盖（诚实）

- 本仓库外系统：insurance-proposal、RiskOS3、zhongjin-hk 等 **未在本轮改码**
- 生产像素级截图：受 Basic Auth 限制，以本地模板 + VPS 静态资源为准

## 6. 本轮改造范围（Batch 1）

- 新增 `erm-design-tokens.css`、`erm-ui-pages.css`
- 优化 `data_entry.html` 首屏结构（通知栈、集成区折叠、进度条）
- 优化 `login.html` 认证布局
- `base.html` 接入设计令牌
