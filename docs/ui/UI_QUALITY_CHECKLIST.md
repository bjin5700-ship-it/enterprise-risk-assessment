# UI Quality Checklist（ERM · 每页发布前）

- [ ] 标题层级：每页仅一个主标题语义（`h1` 或 `.page-title`）
- [ ] 字号：正文 14–16px，辅助 ≥12px
- [ ] 间距：区块间距 ≥16px（`--space-4`）
- [ ] 按钮：同一操作区主按钮 ≤1 个 `.btn-primary`
- [ ] 表格：表头对比度足够，行 hover 可读
- [ ] 表单：focus 环可见；错误态 `.has-error`
- [ ] 移动端：768px 无横向滚动（除矩阵表 intentional scroll）
- [ ] 无新增 inline `style=` 大块（优先 utility 类）
- [ ] API / 表单 `id` 未改名
- [ ] `pytest tests/` 通过
- [ ] 浏览器打开目标路由目视检查
