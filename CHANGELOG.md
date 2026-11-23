# 更新记录

遵循 [语义化版本](https://semver.org/lang/zh-CN/)：主版本对应输出契约的结构性变化，次版本对应新增模式或规则，修订版本对应措辞与误报修正。

## 1.0.0 (2026-11-22)

首个公开版本。

- 入口 `SKILL.md`：10 模式路由表、七步工作流、诚信红线、交付前 6 项自查
- `references/modes.md`：10 个模式的触发条件、必要输入、流程、输出契约、完成标准
- `references/design-and-analysis.md`：方法决策表、实验设计 15 要素、统计检验选择、常见误用、图表规范、数据清洗、结果解读分层
- `references/writing.md`：摘要/引言/结论/讨论/标题/关键词写法、段落改进协议、句子改写策略、学术英语、去 AI 味清单
- `references/review.md`：15 维度评审表、逻辑链映射、方法论缺陷清单、审稿回复模板、四级评审结论
- `references/integrity.md`：绝对禁止项、五种标注约定、APA/IEEE/GB-T 7714 引用示例、可复现性、AI 使用声明、伦理红线
- `references/prompt-library.md`：30 条中英双语指令模板 + 5 条指令链组合
- `assets/`：实验方案、文献矩阵、同行评审报告三份模板
- `scripts/draft_lint.py`：13 种结构与风险检查规则，支持 `--json` / `--out` / `--abstract-limit`，退出码 0/1/2
- `scripts/test_draft_lint.py`：12 项单元测试
- `examples/`：问题稿 + 扫描报告 + 修改后稿件的最小对照
- CI：Python 3.10–3.13 跑测试，并校验两个示例稿的退出码
