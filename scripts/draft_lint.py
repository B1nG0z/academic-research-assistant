#!/usr/bin/env python3
"""稿件结构与风险扫描（启发式，非查重、非审稿替代品）。

用途：在 M9/M10（模拟审稿、逻辑与缺陷检查）中，对用户提供的论文草稿做一次
确定性扫描，输出可复现的线索清单，供人工判断使用。所有规则都是启发式的，
报告中的每一项都必须由人复核后再采信。

检查项：
  - 章节缺失（摘要/引言/方法/结果/讨论/结论/参考文献）
  - 摘要字数（超限或过短）
  - 占位符未清理（TODO / 待补充 / ??? 等）
  - 因果过度断言（无实验或对照设计却使用 导致/证明 类措辞）
  - 声称"显著"但全文缺少统计证据（p 值 / 置信区间 / 效应量）
  - 无引用支撑的文献型论断（已有研究表明 …… 且无引用标记）
  - 预期或模拟内容未显式标注
  - 缺少局限性讨论、缺少未来研究方向
  - 参考文献条目缺少年份

用法：
    python draft_lint.py <稿件文件> [--abstract-limit 250] [--json]

退出码：0 = 无高风险项；1 = 存在高风险项；2 = 参数或读取错误。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SECTION_KEYWORDS = {
    "abstract": ["abstract", "摘要"],
    "introduction": ["introduction", "引言", "绪论", "引论"],
    "literature": ["literature review", "related work", "文献综述", "相关工作"],
    "methods": [
        "method",
        "methods",
        "methodology",
        "materials and methods",
        "data and methods",
        "proposed method",
        "system model",
        "problem formulation",
        "architecture",
        "algorithm",
        "研究方法",
        "实验方法",
        "研究设计",
        "实验设计",
        "材料与方法",
        "材料和方法",
        "系统设计",
        "系统架构",
        "算法设计",
        "问题建模",
        "方法",
    ],
    "results": [
        "results",
        "evaluation",
        "experiments",
        "experimental results",
        "ablation study",
        "结果",
        "实验结果",
        "实验与分析",
        "仿真实验",
        "消融实验",
        "性能评估",
    ],
    "discussion": ["discussion", "讨论"],
    "conclusion": ["conclusion", "conclusions", "结论", "结语", "总结与展望", "总结"],
    "references": ["references", "bibliography", "参考文献"],
}

REQUIRED_SEVERITY = {
    "methods": "high",
    "results": "high",
    "references": "high",
    "abstract": "medium",
    "introduction": "medium",
    "discussion": "medium",
    "conclusion": "medium",
}

HEADING_PATTERNS = [
    re.compile(r"^\s{0,3}#{1,6}\s+(?P<t>.+?)\s*#*\s*$"),
    re.compile(r"^\s*\*\*(?P<t>.+?)\*\*\s*$"),
    re.compile(r"^\s*(?:\d+(?:\.\d+)*)[\.、\)]?\s+(?P<t>.+)$"),
    re.compile(r"^\s*(?:[一二三四五六七八九十]+)\s*[、\.]\s*(?P<t>.+)$"),
]

PLACEHOLDER_HIGH = re.compile(
    r"TODO|TBD|FIXME|XXX|\?\?\?|待补充|待填|待补写|占位符|placeholder|\[insert",
    re.IGNORECASE,
)
PLACEHOLDER_MEDIUM = re.compile(r"待验证|待定|未核验|\[待")

CAUSAL_WORDS = re.compile(
    r"导致|造成|引起|证明了|证实了|决定了|使得.*(?:增加|降低|减少|提高)"
    r"|causes?\b|proves?\b|confirms?\b|leads?\s+to\b|establishes?\s+that\b",
    re.IGNORECASE,
)
DESIGN_EVIDENCE = re.compile(
    r"随机|对照|实验组|对照组|试验组|因果识别|双重差分|断点回归|工具变量"
    r"|消融|基线|仿真|基准测试|对比实验"
    r"|randomi[sz]ed|controlled\s+trial|control\s+group|experimental\s+group"
    r"|instrumental\s+variable|difference[- ]in[- ]differences"
    r"|ablation|baseline|benchmark|simulation|hardware[- ]in[- ]the[- ]loop",
    re.IGNORECASE,
)

SIGNIFICANCE_WORDS = re.compile(r"显著性?|significan", re.IGNORECASE)
STATS_EVIDENCE = re.compile(
    r"p\s*[=<>]\s*0?\.\d+|95\s*%\s*(?:CI|置信区间)|confidence\s+interval|置信区间"
    r"|效应量|effect\s+size|Cohen|η²|eta\s*squared|odds\s+ratio|OR\s*=",
    re.IGNORECASE,
)

CLAIM_WORDS = re.compile(
    r"研究表明|研究显示|研究指出|已有研究|文献表明|调查显示|数据表明|显示|表明|证实"
    r"|has\s+been\s+shown|studies\s+have\s+shown|research\s+(?:shows|indicates)"
    r"|evidence\s+suggests|prior\s+work",
    re.IGNORECASE,
)
SELF_REFERENCE = re.compile(r"本研究|本文|本实验|本课题|我们|our\s+(?:study|results|work)", re.IGNORECASE)
CITATION = re.compile(
    r"\[\s*\d+(?:\s*[-,–]\s*\d+)*\s*\]"
    r"|\(\s*[^()]{0,80}?(?:19|20)\d{2}[a-z]?[^()]{0,40}?\)"
    r"|（\s*[^（）]{0,80}?(?:19|20)\d{2}[a-z]?[^（）]{0,40}?）"
    r"|et\s+al\.|doi|https?://",
    re.IGNORECASE,
)

SIMULATION_WORDS = re.compile(
    r"预期结果|模拟数据|假设数据|预测结果|示例数据|示意数据"
    r"|simulated\s+data|expected\s+results|hypothetical\s+data",
    re.IGNORECASE,
)
SIMULATION_LABEL = re.compile(
    r"非实测|非真实数据|仅供说明|示意|预期，非|模拟，非|示例，非"
    r"|not\s+real\s+data|illustrative\s+only",
    re.IGNORECASE,
)

LIMITATION_WORDS = re.compile(r"局限|局限性|不足与|limitation", re.IGNORECASE)
FUTURE_WORDS = re.compile(r"未来研究|后续研究|进一步研究|研究展望|future\s+(?:research|work)|further\s+research", re.IGNORECASE)
YEAR = re.compile(r"(?:19|20)\d{2}")


def heading_text(line: str) -> str | None:
    """返回标题行中的标题文本，非标题返回 None。"""
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return None
    for pattern in HEADING_PATTERNS:
        match = pattern.match(line)
        if match:
            text = match.group("t").strip()
            return text or None
    if len(stripped) <= 40 and not re.search(r"[。！？；，,]$", stripped):
        return stripped
    return None


def normalize_heading(text: str) -> str:
    cleaned = re.sub(r"[\s\*#：:·\-—]+", " ", text).strip().lower()
    cleaned = re.sub(r"^第\s*[一二三四五六七八九十百零]+\s*(?:章|节|部分)?\s*[、\.:：]?\s*", "", cleaned)
    cleaned = re.sub(r"^[一二三四五六七八九十百零]+\s*[、\.\)）]\s*", "", cleaned)
    cleaned = re.sub(r"^\d+(?:\.\d+)*\s*[\.、\)）]?\s*", "", cleaned)
    cleaned = re.sub(r"^[ivx]+\.?\s+", "", cleaned)
    return cleaned.strip(" .:：")


def match_section(heading: str) -> str | None:
    norm = normalize_heading(heading)
    if not norm or len(norm) > 40:
        return None
    for section, keywords in SECTION_KEYWORDS.items():
        for keyword in keywords:
            if norm == keyword or norm.startswith(keyword):
                return section
    for section, keywords in SECTION_KEYWORDS.items():
        for keyword in keywords:
            if keyword in norm:
                return section
    return None


def detect_sections(lines: list[str]) -> dict[str, tuple[int, int]]:
    """返回 {section: (起始行号, 结束行号)}，行号从 1 开始，只取首次出现。"""
    starts: dict[str, int] = {}
    for index, line in enumerate(lines, start=1):
        text = heading_text(line)
        if not text:
            continue
        section = match_section(text)
        if section and section not in starts:
            starts[section] = index
    spans: dict[str, tuple[int, int]] = {}
    ordered = sorted(starts.items(), key=lambda item: item[1])
    for position, (section, start) in enumerate(ordered):
        end = ordered[position + 1][1] - 1 if position + 1 < len(ordered) else len(lines)
        spans[section] = (start, max(start, end))
    return spans


def count_units(text: str) -> tuple[int, int]:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z][A-Za-z\-']*", text))
    return cjk, latin


def split_sentences(line: str) -> list[str]:
    parts = re.split(r"[。！？!?；;]\s*", line)
    result: list[str] = []
    for part in parts:
        for piece in re.split(r"(?<=\.)\s+(?=[A-Z(])", part):
            piece = piece.strip()
            if piece:
                result.append(piece)
    return result


def lint(text: str, abstract_limit: int = 250, filename: str = "<text>") -> dict:
    lines = text.splitlines()
    sections = detect_sections(lines)
    findings: list[dict] = []

    def add(code: str, severity: str, line: int | None, message: str) -> None:
        findings.append({"code": code, "severity": severity, "line": line, "message": message})

    # 1. 章节完整性
    for section, severity in REQUIRED_SEVERITY.items():
        if section not in sections:
            add("missing_section", severity, None, f"未检测到章节：{section}（{SECTION_KEYWORDS[section][-1]}）")

    # 2. 摘要字数
    if "abstract" in sections:
        start, end = sections["abstract"]
        body = "\n".join(lines[start:end])
        cjk, latin = count_units(body)
        units = cjk + latin
        if units > abstract_limit:
            add("abstract_length", "medium", start, f"摘要约 {units} 字（含 {latin} 个英文词），超出设定上限 {abstract_limit}")
        elif units < 80:
            add("abstract_short", "low", start, f"摘要仅约 {units} 字，可能缺少研究问题/方法/发现/意义要素")

    # 3. 参考文献条目年份
    if "references" in sections:
        start, end = sections["references"]
        missing_year = 0
        for index in range(start, end):
            entry = lines[index].strip()
            if len(entry) < 15 or entry.startswith("#"):
                continue
            if not YEAR.search(entry):
                missing_year += 1
        if missing_year:
            add("reference_missing_year", "low", start, f"{missing_year} 条参考文献条目缺少年份，需核对格式")

    # 4. 逐行扫描
    has_stats = bool(STATS_EVIDENCE.search(text))
    has_significance_word = bool(SIGNIFICANCE_WORDS.search(text))
    design_section = ""
    if "methods" in sections:
        start, end = sections["methods"]
        design_section = "\n".join(lines[start:end])
    has_design_evidence = bool(DESIGN_EVIDENCE.search(design_section))
    has_simulation = bool(SIMULATION_WORDS.search(text))
    has_simulation_label = bool(SIMULATION_LABEL.search(text))
    placeholder_high_lines: list[int] = []
    placeholder_medium_lines: list[int] = []

    for number, line in enumerate(lines, start=1):
        if PLACEHOLDER_HIGH.search(line):
            placeholder_high_lines.append(number)
        if PLACEHOLDER_MEDIUM.search(line):
            placeholder_medium_lines.append(number)
        for sentence in split_sentences(line):
            if len(sentence) < 6:
                continue
            if CAUSAL_WORDS.search(sentence) and not (
                has_design_evidence or DESIGN_EVIDENCE.search(sentence)
            ):
                add(
                    "causal_overclaim",
                    "medium",
                    number,
                    f"出现因果措辞但未见实验/对照/因果识别设计线索，需改为相关表述或补充设计依据：{sentence[:60]}",
                )
            if (
                CLAIM_WORDS.search(sentence)
                and not CITATION.search(sentence)
                and not SELF_REFERENCE.search(sentence)
                and "待验证" not in sentence
            ):
                add("uncited_claim", "medium", number, f"文献型论断缺少引用标记：{sentence[:60]}")

    if placeholder_high_lines:
        add("placeholder", "high", placeholder_high_lines[0], f"{len(placeholder_high_lines)} 处占位符未清理（首处见第 {placeholder_high_lines[0]} 行）")
    if placeholder_medium_lines:
        add("unverified_marker", "medium", placeholder_medium_lines[0], f"{len(placeholder_medium_lines)} 处内容标注为待验证/待定，提交前需处理")

    if has_significance_word and not has_stats:
        add(
            "significance_without_stats",
            "medium",
            None,
            "正文出现显著性措辞但未见 p 值、置信区间或效应量等统计证据",
        )

    if has_simulation and not has_simulation_label:
        add(
            "unlabeled_simulation",
            "high",
            None,
            "存在预期/模拟数据相关表述但未显式标注为非实测数据",
        )

    if not LIMITATION_WORDS.search(text):
        add("missing_limitations", "medium", None, "全文未检测到局限性讨论")
    if not FUTURE_WORDS.search(text):
        add("missing_future_research", "low", None, "全文未检测到未来研究方向或展望")
    if not re.search(r"研究问题|研究目标|research\s+question|\bRQ\b", text, re.IGNORECASE):
        add("missing_research_question", "medium", None, "全文未检测到明确的研究问题陈述")

    cjk_total, latin_total = count_units(text)
    severity_counts = {"high": 0, "medium": 0, "low": 0}
    for finding in findings:
        severity_counts[finding["severity"]] += 1

    return {
        "file": filename,
        "counts": {
            "lines": len(lines),
            "cjk_chars": cjk_total,
            "latin_words": latin_total,
            "units": cjk_total + latin_total,
        },
        "sections": {name: {"start": span[0], "end": span[1]} for name, span in sorted(sections.items(), key=lambda item: item[1][0])},
        "severity_counts": severity_counts,
        "findings": findings,
    }


def render(result: dict) -> str:
    lines = [
        f"稿件扫描：{result['file']}",
        f"规模：{result['counts']['lines']} 行 / 约 {result['counts']['units']} 字（中文 {result['counts']['cjk_chars']} 字，英文 {result['counts']['latin_words']} 词）",
        "检测到的章节：" + (", ".join(result["sections"]) if result["sections"] else "无"),
        "",
    ]
    order = {"high": "高风险", "medium": "中风险", "low": "低风险"}
    for severity in ("high", "medium", "low"):
        items = [f for f in result["findings"] if f["severity"] == severity]
        lines.append(f"【{order[severity]}】{len(items)} 项")
        for item in items:
            location = f"第 {item['line']} 行" if item["line"] else "全文"
            lines.append(f"- ({item['code']} | {location}) {item['message']}")
        lines.append("")
    lines.append("提示：以上为启发式线索，需人工复核后再决定是否修改；扫描不构成查重或审稿结论。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="稿件结构与风险扫描（启发式）")
    parser.add_argument("path", help="稿件文件路径（.md / .txt 等文本文件）")
    parser.add_argument("--abstract-limit", type=int, default=250, help="摘要字数上限（中文按字、英文按词计算，默认 250）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument("--out", help="把报告写入指定文件（UTF-8），便于在编辑器或 Word 中查看")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass

    path = Path(args.path)
    if not path.is_file():
        print(f"[错误] 找不到文件：{path}", file=sys.stderr)
        return 2
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        print(f"[错误] 读取失败：{error}", file=sys.stderr)
        return 2

    result = lint(text, abstract_limit=args.abstract_limit, filename=str(path))
    if args.json:
        report = json.dumps(result, ensure_ascii=False, indent=2)
    else:
        report = render(result)
    print(report)
    if args.out:
        try:
            Path(args.out).write_text(report, encoding="utf-8")
        except OSError as error:
            print(f"[错误] 报告写入失败：{error}", file=sys.stderr)
            return 2
        print(f"报告已写入：{args.out}")
    return 1 if result["severity_counts"]["high"] else 0


if __name__ == "__main__":
    sys.exit(main())
