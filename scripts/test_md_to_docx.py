"""md_to_docx 单元测试（需安装 python-docx）。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import md_to_docx  # noqa: E402

try:
    from docx import Document
    from docx.oxml.ns import qn
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False


SAMPLE_MD = """# 基于改进控制策略的无人机轨迹跟踪研究

## 摘要

针对复杂扰动下四旋翼无人机轨迹跟踪精度不足的问题，提出一种自适应滑模控制方法。

## 1 引言

无人机在复杂环境下的轨迹跟踪误差满足：

$$e(t) = x_d(t) - x(t) \\tag{1-1}$$

| 方法 | RMSE / m | 耗时 / ms |
|---|---|---|
| PID | 0.245 | **1.2** |
| 本文方法 | **0.082** | 2.1 |

```text
Algorithm 1: Adaptive SMC
1: Initialize gains k1, k2
2: Update control law u(t)
```
"""


@unittest.skipUnless(HAS_DOCX, "python-docx not installed")
class MdToDocxTest(unittest.TestCase):
    def test_zh_thesis_generates_sections_fonts_table_and_equation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "thesis.docx"
            md_to_docx.convert_markdown_to_docx(SAMPLE_MD, out, profile_name="zh-thesis")
            self.assertTrue(out.is_file())

            doc = Document(str(out))
            # 摘要节 + 正文节 = 2 节
            self.assertEqual(len(doc.sections), 2)
            pg0 = doc.sections[0]._sectPr.find(qn("w:pgNumType"))
            pg1 = doc.sections[1]._sectPr.find(qn("w:pgNumType"))
            self.assertEqual(pg0.get(qn("w:fmt")), "upperRoman")
            self.assertEqual(pg1.get(qn("w:fmt")), "decimal")

            # 全局样式中英混排字体
            rFonts = doc.styles["Normal"].element.rPr.rFonts
            self.assertEqual(rFonts.get(qn("w:ascii")), "Times New Roman")
            self.assertEqual(rFonts.get(qn("w:eastAsia")), "宋体")

            # 2 个表格：第 1 个为公式 3 列无边框表，第 2 个为三线表
            self.assertEqual(len(doc.tables), 2)
            eq_table, data_table = doc.tables
            self.assertEqual(len(eq_table.columns), 3)
            self.assertIn("(1-1)", eq_table.cell(0, 2).text)

            tbl_borders = data_table._tbl.tblPr.find(qn("w:tblBorders"))
            self.assertEqual(tbl_borders.find(qn("w:top")).get(qn("w:sz")), "12")
            self.assertEqual(tbl_borders.find(qn("w:bottom")).get(qn("w:sz")), "12")
            self.assertEqual(tbl_borders.find(qn("w:insideV")).get(qn("w:val")), "nil")
            self.assertEqual(tbl_borders.find(qn("w:insideH")).get(qn("w:val")), "nil")

    def test_all_profiles_render_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for profile in ("zh-thesis", "zh-journal", "ieee", "elsevier"):
                out = Path(tmp) / f"{profile}.docx"
                md_to_docx.convert_markdown_to_docx(SAMPLE_MD, out, profile_name=profile)
                self.assertTrue(out.is_file(), f"Failed for profile {profile}")

            ieee_doc = Document(str(Path(tmp) / "ieee.docx"))
            self.assertEqual(len(ieee_doc.sections), 2)
            cols = ieee_doc.sections[1]._sectPr.find(qn("w:cols"))
            self.assertEqual(cols.get(qn("w:num")), "2")


if __name__ == "__main__":
    unittest.main()
