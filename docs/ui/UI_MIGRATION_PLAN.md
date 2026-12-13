# UI Migration Plan — ERM

## Phase A（已完成 · Batch 1）

1. 抽取 `erm-design-tokens.css`
2. 新增 `erm-ui-pages.css`（录入 / 登录）
3. 调整 `data_entry.html` 首屏与集成区折叠
4. `base.html` 引入令牌 + 页样式，版本号 `erm-ui-20261015`

## Phase B（已完成 · 2026-10-16）

- `index.html`：page-intro、notice-stack、section 卡片化、粘性 section-nav
- `report.html` / `solution.html`：page-intro、报告目录 sticky、方案 TOC 增强
- CSS：`erm-ui-pages.css` Batch B 段 · 版本 `erm-ui-20261016b`

## Phase B+（待定）

- 合并 `common.css` 内重复 `:root`（需回归全站）
- 报告 TOC 滚动高亮（JS）

## Phase C（跨项目）

- insurance-proposal：独立 accent，复用 checklist
- 在 Cursor 工作区根目录添加规则引用 `docs/ui/UNIVERSAL_DESIGN_SYSTEM.md`

## 回滚

```bash
git checkout -- web_app/templates/data_entry.html web_app/templates/login.html web_app/templates/base.html
git checkout -- web_app/static/css/erm-design-tokens.css web_app/static/css/erm-ui-pages.css
# 重启 erm-assessment.service
```
