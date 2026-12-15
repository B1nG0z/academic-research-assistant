#!/usr/bin/env python3
"""draft_lint 的聚焦测试：python test_draft_lint.py"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from draft_lint import detect_sections, lint  # noqa: E402

CLEAN_DRAFT = """\
# 摘要
针对[研究主题]中样本不足的问题，本研究基于 2020 至 2024 年的面板数据估计了处理效应，
结果显示效应量为 0.32（95% CI [0.11, 0.53]），表明该干预在特定情境下有效。

# 1 引言
近年来该领域研究不断积累，但现有工作多集中于单一情境，尚未回答跨情境的效应稳定性问题。
据此，本文提出研究问题：该干预在不同制度环境下是否具有稳定效应？

# 2 研究方法
本研究采用准实验设计，设置处理组与对照组，使用双重差分方法识别因果效应。

# 3 结果
处理组均值提高 12.4%，p = 0.021，效应量 Cohen's d = 0.32。

# 4 讨论
上述结果与 Chen 等（2022）的结论一致，但与其机制解释存在差异。

# 5 结论
本文回答了研究问题，并指出样本仅覆盖两个省份这一局限，未来研究可扩展至更多情境。

# 参考文献
[1] Chen L, Wang H. Panel evidence on policy effects[J]. Journal of Policy, 2022, 8(2): 45-67.
"""

RISKY_DRAFT = """\
# 摘要
本文研究某问题，采用某方法，得到某结论，具有重要的理论意义和实践价值。

# 1 引言
已有研究表明该干预显著有效，因此可以证明 A 导致 B。
TODO: 补充样本量与数据来源。
预期结果显示干预组优于对照组。
"""


class SectionDetectionTest(unittest.TestCase):
    def test_detects_all_core_sections(self):
        sections = detect_sections(CLEAN_DRAFT.splitlines())
        for name in ("abstract", "introduction", "methods", "results", "discussion", "conclusion", "references"):
            self.assertIn(name, sections, f"缺少章节 {name}")

    def test_clean_draft_has_no_high_findings(self):
        result = lint(CLEAN_DRAFT)
        highs = [f for f in result["findings"] if f["severity"] == "high"]
        self.assertEqual(highs, [], f"干净稿件出现高风险项：{highs}")

    def test_risky_draft_triggers_expected_codes(self):
        result = lint(RISKY_DRAFT)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("placeholder", codes)
        self.assertIn("causal_overclaim", codes)
        self.assertIn("uncited_claim", codes)
        self.assertIn("significance_without_stats", codes)
        self.assertIn("missing_limitations", codes)
        self.assertIn("missing_future_research", codes)
        self.assertIn("missing_section", codes)

    def test_unlabeled_simulation_is_high_risk(self):
        result = lint("预期结果显示干预组更优。")
        codes = {f["code"]: f["severity"] for f in result["findings"]}
        self.assertEqual(codes.get("unlabeled_simulation"), "high")

    def test_labeled_simulation_is_not_flagged(self):
        text = "【预期，非实测数据】预期结果显示干预组更优。"
        result = lint(text)
        codes = {f["code"] for f in result["findings"]}
        self.assertNotIn("unlabeled_simulation", codes)

    def test_abstract_limit_is_configurable(self):
        short_draft = "# 摘要\n本文研究某问题。\n"
        self.assertNotIn(
            "abstract_length",
            {f["code"] for f in lint(short_draft, abstract_limit=20)["findings"]},
        )
        self.assertIn(
            "abstract_length",
            {f["code"] for f in lint(short_draft, abstract_limit=1)["findings"]},
        )

    def test_result_is_json_serializable(self):
        payload = json.dumps(lint(CLEAN_DRAFT), ensure_ascii=False)
        self.assertIn("severity_counts", payload)
        self.assertEqual(lint(CLEAN_DRAFT)["file"], "<text>")

    def test_self_reported_findings_are_not_uncited(self):
        result = lint("# 3 结果\n本研究结果显示处理组均值更高。")
        self.assertNotIn("uncited_claim", {f["code"] for f in result["findings"]})

    def test_causal_claim_allowed_when_design_present(self):
        result = lint("# 2 研究方法\n本研究采用随机对照试验，结果表明该干预导致效应提升。")
        self.assertNotIn("causal_overclaim", {f["code"] for f in result["findings"]})

    def test_reference_missing_year_flagged(self):
        result = lint("# 参考文献\n[1] 王某. 某主题研究进展[J]. 某期刊, 12(3): 45-67.")
        self.assertIn("reference_missing_year", {f["code"] for f in result["findings"]})

    def test_chinese_numbered_headings_are_detected(self):
        draft = (
            "# 摘要\n本文研究某问题。\n"
            "# 一、引言\n该领域尚存空白，本文提出研究问题。\n"
            "# 二、研究方法\n采用准实验设计，设置对照组。\n"
            "# 三、结果\n系数为正，p = 0.04。\n"
            "# 四、讨论\n与 Chen 等（2021）一致。\n"
            "# 五、结论\n本文回答研究问题，局限在于样本单一，未来研究可扩展。\n"
            "# 参考文献\n[1] 王某. 题名[J]. 期刊, 2020, 1(1): 1-2.\n"
        )
        sections = detect_sections(draft.splitlines())
        for name in ("abstract", "introduction", "methods", "results", "discussion", "conclusion", "references"):
            self.assertIn(name, sections, f"中文序号标题未识别：{name}")

    def test_english_numbered_headings_are_detected(self):
        draft = (
            "## Abstract\nThis study examines X.\n"
            "## 1. Introduction\nBackground text.\n"
            "## 2. Literature Review\nPrior work.\n"
            "## 3. Methodology\nDesign text.\n"
            "## 4. Results\nFindings.\n"
            "## 5. Discussion\nInterpretation.\n"
            "## 6. Conclusion\nSummary.\n"
            "## References\n[1] A. Author, \"Title,\" Journal, 2020.\n"
        )
        sections = detect_sections(draft.splitlines())
        for name in ("abstract", "introduction", "literature", "methods", "results", "discussion", "conclusion", "references"):
            self.assertIn(name, sections, f"英文序号标题未识别：{name}")

    def test_engineering_headings_and_ablation_design_are_recognized(self):
        draft = (
            "## 摘要\n本文针对轨迹跟踪误差提出改进控制方法，在基准测试中 RMSE 降低 32%。\n"
            "## 1 引言\n研究问题为如何在强扰动下保持稳定。\n"
            "## 2 系统设计与算法设计\n提出自适应滑模控制律，并给出消融与基线对比实验。\n"
            "## 3 仿真实验与性能评估\n结果表明该策略使得稳态误差降低，耗时 2.1 ms。\n"
            "## 4 讨论\n与已有研究对比。\n"
            "## 5 结论\n局限在于未做实机飞行测试，未来研究将开展硬件在环验证。\n"
            "## 参考文献\n[1] 张三. 控制方法[J]. 自动化学报, 2023, 49(1): 1-10.\n"
        )
        sections = detect_sections(draft.splitlines())
        self.assertIn("methods", sections)
        self.assertIn("results", sections)
        result = lint(draft)
        codes = {f["code"] for f in result["findings"]}
        self.assertNotIn("causal_overclaim", codes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
