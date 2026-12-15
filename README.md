# academic-research-assistant ｜ 学术论文科研助手

一个面向本科生、研究生与科研人员的 Agent Skill，把「选题 → 文献 → 设计 → 分析 → 写作 → 修改 → 审稿」串成一条可复用的流水线，而不是一堆互不相干的润色指令。

采用通用 Agent Skill 结构（`SKILL.md` + YAML frontmatter + 按需加载的 `references/`），零依赖、不调用外部服务，仅在需要核验文献时联网。

## 它解决什么问题

单点工具的通病是「你问一句它答一句」：写摘要时不知道你的 RQ，改逻辑时不看你的方法，审稿时不查你的数据。结果每段都通顺，整体却不成立。

这个技能的处理方式是先定位你在流水线的哪一环，再加载那一环该用的判据：

```
Research Question → Hypothesis → Method → Data → Result → Discussion → Conclusion
```

每进入一个环节都要求「完成标准」，缺失的环节标为 `【缺口】`，而不是用漂亮话填满。所有结论必须能落回这条链上的某一格。

## 十个模式

| 模式 | 你说什么 | 它交付什么 |
|---|---|---|
| M1 选题 | 这个方向还有什么可做 / 我的想法值不值得做 | 候选选题表 + Research Gap 清单 + SMART 研究问题 + SWOT |
| M2 文献 | 总结这篇 / 找高影响力文献 / 写综述大纲 | 文献矩阵 + 主题聚类 + 综述大纲 |
| M3 方法 | 该用定量还是定性 / 这个方法合适吗 | 方法推荐表 + 实施步骤 + 比较矩阵 |
| M4 实验设计 | 怎么验证这个假设 / 样本量多少 | 15 要素实验方案 + 变量表 + 统计计划 + 风险控制 |
| M5 数据分析 | 帮我跑统计 / 这个相关显著吗 | 六段式分析（发现→证据→图表→解释→RQ 关系→替代解释） |
| M6 结果解释 | 这个结果说明什么 / 支持假设吗 | 支持度判定 + 事实/推测分层 + 文献对照 |
| M7 写作 | 写摘要 / 写引言 / 起标题 | 符合目标期刊格式的正文或大纲 + 备选方案 |
| M8 润色 | 润色这段 / 降重 / 改得更学术 | 原文 / 修改后 / 修改理由 三列对照 |
| M9 审稿 | 帮我审一遍 / 能投吗 / 审稿意见怎么回 | 十五维度评审报告 + 优先级清单 + 逐条回复 |
| M10 逻辑检查 | 有没有漏洞 / 结论站得住吗 | 逻辑链映射表 + 漏洞清单（分级）+ 改进方案 |
| M11 Word 排版与导出 | Word 排版 / 转成 docx / 三线表 / 公式编号 / 学位论文格式 | 对应载体 Word 规范参数 + 一键导出规范 `.docx` |

路由规则、每个模式的输入要求与输出契约见 `references/modes.md`。

## 通用工作流

| 步骤 | 做什么 | 完成标准 |
|---|---|---|
| 1 建立研究坐标 | 确认对象、问题、目标、数据、阶段 | 能用一句话复述你的 RQ，否则给候选 RQ 并标注待确认 |
| 2 画证据链映射 | RQ → 假设 → 方法 → 数据 → 结果 → 讨论 → 结论 | 每格有内容或明确标 `【缺口】` |
| 3 执行模式任务 | 按路由加载对应资源 | 满足该模式的输出契约 |
| 4 对抗式自检 | 找反例、替代解释、混杂因素、过度推广 | 至少 1 条局限或替代解释 |
| 5 结构化输出 | 表格、分层、对比、修改前后 | 关键结论都有证据或推理链 |
| 6 标注不确定性 | 不可核验项一律标记 | 所有动态信息带 `【待验证】` |
| 7 给出下一步 | 1–3 个可立即执行的动作 | 你不用再问「那我该做什么」 |

## 三条不可越过的线

1. **不伪造。** 数据、调查结果、文献、作者、期刊、年份、DOI、引用次数、统计显著性，一项都不编。
2. **不混淆。** 预期不能写成实测，推测不能写成事实，相关不能写成因果，`p > 0.05` 不能写成「证明无差异」。
3. **不越权。** 代写论文、伪造数据、规避查重一律拒绝，改为提供结构建议、方法指导与自查清单。

没有真实数据时，唯一允许的产物是显式标注的示例：

```
【预期/模拟，非实测数据】以下数据用于说明分析流程与产出形式，不可作为研究结果使用。
```

标注约定、引用格式（APA 7 / IEEE / GB-T 7714）、可复现性与 AI 使用声明见 `references/integrity.md`。

## 附带工具：draft_lint

`scripts/draft_lint.py` 是投稿前的一次确定性扫描，纯标准库、无网络、可复现。它按以下维度扫描，共 13 个检查项：

| 类别 | 具体项 |
|---|---|
| 结构 | 摘要/引言/方法/结果/讨论/结论/参考文献 是否缺失 |
| 长度 | 摘要字数是否超出期刊上限或过短 |
| 残留 | `TODO` / `待补充` / `???` 等占位符是否清理 |
| 研究问题 | 全文是否存在明确的研究问题陈述 |
| 因果 | 无实验或对照设计却使用「导致 / 证明 / 证实」类措辞 |
| 统计 | 声称「显著」但全文没有 p 值、置信区间或效应量 |
| 引用 | 「已有研究表明…」这类论断没有引用标记 |
| 标注 | 出现预期/模拟内容却未标明非实测 |
| 待验证 | 内容标为「待验证 / 待定」，提交前需处理 |
| 局限性 | 全文未讨论局限 |
| 展望 | 全文未提未来研究方向 |
| 参考文献 | 条目缺年份 |

```bash
python scripts/draft_lint.py 你的稿件.md
python scripts/draft_lint.py 你的稿件.md --abstract-limit 300 --json
python scripts/draft_lint.py 你的稿件.md --out report.txt
```

退出码：`0` 无高风险项 / `1` 存在高风险项 / `2` 参数错误、稿件读取失败或报告写入失败。

对 `examples/demo-draft.md` 的真实输出：

```text
稿件扫描：examples\demo-draft.md
规模：23 行 / 约 403 字（中文 402 字，英文 1 词）
检测到的章节：abstract, introduction, methods, results, discussion, conclusion

【高风险】2 项
- (missing_section | 全文) 未检测到章节：references（参考文献）
- (placeholder | 第 3 行) 1 处占位符未清理（首处见第 3 行）

【中风险】5 项
- (uncited_claim | 第 7 行) 文献型论断缺少引用标记：已有研究表明数字化转型能够提升企业竞争力
- (causal_overclaim | 第 7 行) 出现因果措辞但未见实验/对照/因果识别设计线索，需改为相关表述或补充设计依据：因此可以证明数字化投入导致创新绩效提升
- (uncited_claim | 第 15 行) 文献型论断缺少引用标记：回归结果显示，数字化投入的系数显著为正，说明数字化投入越高，企业创新绩效越好
- (significance_without_stats | 全文) 正文出现显著性措辞但未见 p 值、置信区间或效应量等统计证据
- (missing_limitations | 全文) 全文未检测到局限性讨论

【低风险】1 项
- (missing_future_research | 全文) 全文未检测到未来研究方向或展望

提示：以上为启发式线索，需人工复核后再决定是否修改；扫描不构成查重或审稿结论。
```

按报告修改后，可复扫 `examples/after-revision.md`。它应以退出码 `0` 结束，表示没有高风险项。这两个示例可用于验证本机的运行环境。

## 目录结构

```
academic-research-assistant/
├── SKILL.md                      入口：模式路由、七步工作流、诚信红线、交付前自查
├── references/
│   ├── modes.md                  10 个模式：触发 / 输入 / 流程 / 输出契约 / 完成标准
│   ├── design-and-analysis.md    方法决策表、实验设计 15 要素、统计检验选择、图表规范、结果解读
│   ├── writing.md                摘要/引言/结论/讨论写法、段落改进协议、学术英语、去 AI 味
│   ├── review.md                 15 维度评审表、逻辑链检查、缺陷清单、审稿回复模板
│   ├── integrity.md              诚信边界、标注约定、引用格式、可复现性、AI 使用声明
│   ├── word-formatting.md        工科论文 Word 排版规范（学位论文/核心期刊/IEEE/Elsevier）
│   └── prompt-library.md         30 条中英双语指令模板 + 指令链组合
├── assets/
│   ├── experiment-plan.md        实验设计方案模板（15 要素）
│   ├── literature-matrix.md      文献对比矩阵与综述大纲模板
│   └── peer-review-report.md     同行评审报告模板
├── examples/
│   ├── demo-draft.md             故意留问题的示例稿
│   ├── demo-draft.report.txt     上述稿件的扫描报告
│   └── after-revision.md         按报告修改后的版本（复扫无高风险项）
├── scripts/
│   ├── draft_lint.py             稿件结构与风险扫描
│   ├── test_draft_lint.py        13 项单元测试
│   ├── md_to_docx.py             Markdown 一键导出工科规范 Word (.docx)
│   └── test_md_to_docx.py        Word 导出与三线表/公式/分节单元测试
└── .github/workflows/ci.yml      多版本 Python 跑测试
```

`references/` 只在命中模式时加载，不预读；`assets/` 只提供骨架，不承载规则。

## 安装

在本仓库的 GitHub 页面点击 **Code → Download ZIP**。解压后将 `academic-research-assistant-main`（或带其他分支名的目录）改名为 `academic-research-assistant`，再将整个目录放到对应的技能目录下。请保留 `SKILL.md`、`references/`、`assets/` 和 `scripts/` 的相对位置。

| 客户端 | 技能目录 |
|---|---|
| WorkBuddy | `~/.workbuddy/skills/` |
| Claude Code | `~/.claude/skills/` |
| DeepSeek Harness | 项目的 `.dsh/skills/` 或用户的 `~/.dsh/skills/`（若设置了 `DSH_HOME`，使用其下的 `skills/`） |

也可以从 **Code → HTTPS** 复制仓库地址，在 Bash 或 Git Bash 中运行下列命令并粘贴该地址。示例安装到 Claude Code，其他客户端可换成表中的目录。

```bash
read -r -p '粘贴仓库 HTTPS 地址：' repo_url
git clone "$repo_url" ~/.claude/skills/academic-research-assistant
```

安装后，在客户端的技能列表中确认 `academic-research-assistant` 已出现。只有附带的扫描脚本需要 Python 3.10+，无需安装额外依赖。

## 用法示例

| 你的输入 | 走哪个模式 | 你会拿到 |
|---|---|---|
| 「我是教育学硕士，想做县域中学教师流失，还有什么切口」 | M1 | 6 个候选选题 + Gap 清单 + 1 个可开题的 SMART RQ |
| 「这三篇文献帮我做成矩阵，再出个综述大纲」 | M2 | 按主题聚类的矩阵 + 「背景→已知→争议→不足→Gap→本研究」大纲 |
| 「问卷 213 份，想看不文明领导与离职倾向的关系」 | M3 → M5 | 方法匹配 + 描述统计 → 相关/回归 → 效应量 → 替代解释 |
| 「这段讨论太像 AI 写的，改掉」 | M8 | 三列对照 + 逐条修改理由（不动你的数据与结论） |
| 「投出去前帮我看一遍，能中吗」 | M9 + M10 | 15 维度评级 + 分级问题清单 + 逻辑链断点 + 优先级 |
| 「审稿人说样本量不足，怎么回」 | M9 | 逐条回复（Response + Changes + 位置），不回避难答的 |

建议一次只推一个环节，并给出稿件片段或数据；信息不足时它会在开头写明 `以下分析基于假设：…`，而不是停下来反问。

## 设计取舍

**为什么分 10 个模式，而不是一个万能提示词。** 选题和审稿的判据完全不同：前者要发散，后者要收束。合并成一个提示词，模型只会给出「既要创新又要可行」这类无信息量的建议。按模式切分后，每个模式有自己的输入要求与输出契约，缺什么一目了然。

**为什么强制标注，而不是让模型「尽量准确」。** 语言模型最容易在文献与统计上滑向看似合理的虚构。把「不可核验即标待验证」写成硬规则，比事后核对便宜得多。

**为什么脚本是启发式的，而不是「AI 审稿」。** 确定性扫描的价值在于可复现：同一份稿子跑两次结果一致，改完能对比。它负责把你可能忽略的显性风险摆到桌面上，判断留给人和审稿人。

## 已知边界

- `draft_lint.py` 是启发式规则，**会误报也漏报**。例如自报结果若写成「结果显示…」而非「本研究结果显示…」，可能被判为无引用论断；反过来，它也无法判断一篇引用齐全的稿子是否真的在歪曲文献。
- 它不做查重、不做语言润色、不判断创新性，不能替代导师与同行评审。
- 关键词匹配以中英文常见写法为主，其他语种或特殊排版（双栏 PDF 直接转文本）识别率会下降。
- 摘要字数按「中文字符 + 英文单词」计，与期刊的 word count 口径可能不同。
- 文献真实性、影响因子、分区等动态信息依赖联网核验；离线环境下这些内容一律标 `【待验证】`，不凭记忆给数字。

## 贡献

欢迎补充学科惯例、期刊格式差异与新的检查规则。改动前请阅读 `CONTRIBUTING.md`；核心约束是不得为了「看起来更强」而放松诚信红线或添加未经核验的示例数据。

## 许可

[MIT](LICENSE)

---

## English summary

An agent skill for the full academic research pipeline: topic selection, literature review, method and experiment design, data analysis, result interpretation, manuscript writing and polishing, simulated peer review, and logic-gap auditing.

It ships 10 routed modes, 30 bilingual prompt templates, 3 document templates, and a dependency-free `draft_lint.py` that flags structural gaps, causal overclaims, uncited claims, unlabeled simulated data, and missing limitations in a manuscript.

See the [installation guide](#安装) for WorkBuddy, Claude Code, and DeepSeek Harness. Only the optional lint script requires Python 3.10+. Licensed MIT.

**Hard rule:** the skill never fabricates data, references, DOIs, or statistical significance; anything unverifiable is marked `【待验证】`.
