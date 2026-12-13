# UI Acceptance Report — Batch 1（2026-10-15）

## 已完成

| 项 | 状态 |
|----|------|
| `docs/ui/UNIVERSAL_UI_AUDIT.md` | ✅ |
| `docs/ui/UNIVERSAL_DESIGN_SYSTEM.md` | ✅ |
| `docs/ui/UI_QUALITY_CHECKLIST.md` | ✅ |
| `docs/ui/UI_MIGRATION_PLAN.md` | ✅ |
| 设计令牌 `erm-design-tokens.css` | ✅ |
| 页面样式 `erm-ui-pages.css` | ✅ |
| `base.html` 接入三层 CSS | ✅ |
| `data_entry.html` 首屏 / 通知栈 / 进度条 / 管理员折叠 | ✅ |
| `login.html` 居中认证布局 `layout-auth` | ✅ |

## 覆盖页面

| 页面 | 改造 |
|------|------|
| `/data-entry` | Batch A |
| `/login` | Batch A |
| `/` 仪表盘 | **Batch B** page-intro + section 卡片 + 粘性导航 |
| `/report` | **Batch B** page-intro + TOC 粘性 |
| `/solution` | **Batch B** page-intro + TOC 粘性 |

## 测试

```bash
cd D:\_Work\01_Projects\enterprise-risk-assessment
py -3 -m pytest tests/ -q --tb=line
```

- 预期：ERM 后端测试全部通过（UI 无自动化 E2E）。

## 生产部署

需将以下文件同步至 `/opt/enterprise-risk-assessment/web_app/` 并 `systemctl restart erm-assessment`：

- `static/css/erm-design-tokens.css`
- `static/css/erm-ui-pages.css`
- `templates/base.html`, `data_entry.html`, `login.html`
- 可选：`common.css` 未改，仅 query 版本 bump 在 base

**Nginx Basic Auth** 不变；应用 RBAC 不变。

## 未覆盖

- insurance-proposal、RiskOS3、zhongjin-hk
- `common.css` 多 `:root` 合并（Phase B）
- 全站 Playwright 视觉回归

## 回滚

见 `UI_MIGRATION_PLAN.md`

## 其他系统接入

1. 阅读 `UNIVERSAL_DESIGN_SYSTEM.md`
2. 复制 tokens + checklist
3. 按页面类型追加 `*-ui-pages.css`，勿复制 ERM 侧栏结构到营销站
