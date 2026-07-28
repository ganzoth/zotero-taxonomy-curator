#!/usr/bin/env python3
"""Build a plugin-free WPT literature comparison page from note frontmatter."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    import yaml  # type: ignore
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyYAML is required: pip install pyyaml") from exc


def frontmatter(path: Path) -> Optional[Dict[str, Any]]:
    text = path.read_text(encoding="utf-8-sig")
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) != 3:
        return None
    data = yaml.safe_load(parts[1]) or {}
    return data if isinstance(data, dict) else None


def as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def notes(paths: Iterable[Path]) -> Iterable[Tuple[Path, Dict[str, Any]]]:
    for root in paths:
        candidates = root.rglob("*.md") if root.is_dir() else [root]
        for path in sorted(candidates):
            fm = frontmatter(path)
            if not fm:
                continue
            tags = {str(x) for x in as_list(fm.get("tags"))}
            if "literature-note" in tags and "wpt-paper" in tags:
                yield path, fm


def cell(value: Any, suffix: str = "") -> str:
    if value in (None, "", []):
        return "待核实"
    if isinstance(value, list):
        text = "、".join(str(x) for x in value)
    else:
        text = str(value)
    return f"{text}{suffix}".replace("|", "\\|").replace("\n", " ")


def note_link(path: Path) -> str:
    return f"[[{path.stem}]]"


def make_page(rows: List[Tuple[Path, Dict[str, Any]]]) -> str:
    header = """---
title: "WPT 文献对比总表"
tags:
  - literature-dashboard
  - wpt-paper
updated: "{updated}"
---

# WPT 文献对比总表

> [!info] 使用说明
> 本页由精读笔记的 YAML 字段生成，不依赖 Dataview。`待核实`表示原文证据不足或尚未录入，不代表数值为零。重新精读或修改参数后，应再次运行比较表生成脚本。

## 核心工程参数

| 文献 | 年份 | 拓扑 | PT实现域 / 增益 | 样机功率 | 频率 | 临界耦合 | 最大稳定距离 | 效率及口径 |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
""".format(updated=date.today().isoformat())

    lines = [header.rstrip()]
    for path, fm in rows:
        domain_gain = "；".join(
            x
            for x in (
                cell(fm.get("pt_implementation_domain")),
                cell(fm.get("gain_implementation")),
            )
            if x != "待核实"
        ) or "待核实"
        efficiency = cell(fm.get("efficiency_pct"), "%")
        boundary = cell(fm.get("efficiency_boundary"))
        if boundary != "待核实":
            efficiency += f"（{boundary}）"
        values = (
            note_link(path),
            cell(fm.get("year")),
            cell(fm.get("wpt_topology")),
            domain_gain,
            cell(fm.get("prototype_output_power_w"), " W"),
            cell(fm.get("frequency_khz"), " kHz"),
            cell(fm.get("critical_coupling")),
            cell(fm.get("stable_distance_mm"), " mm"),
            efficiency,
        )
        lines.append("| " + " | ".join(values) + " |")

    lines.extend(
        [
            "",
            "## 稳定性、控制与复现状态",
            "",
            "| 文献 | 稳定变量 | 负载验证 | 控制方法 | 响应时间 | 300W相关性 | 阅读 / 复现 / 引用状态 |",
            "| --- | --- | --- | --- | ---: | --- | --- |",
        ]
    )
    for path, fm in rows:
        status = (
            f"{cell(fm.get('reading_status'))} / "
            f"{cell(fm.get('reproduction_status'))} / "
            f"{'可引用' if fm.get('citation_ready') else '暂不可正式引用'}"
        )
        values = (
            note_link(path),
            cell(fm.get("stability_variables")),
            cell(fm.get("load_test_range_ohm")),
            cell(fm.get("control_method")),
            cell(fm.get("response_time_ms"), " ms"),
            cell(fm.get("target_system_relevance")),
            status,
        )
        lines.append("| " + " | ".join(values) + " |")

    lines.extend(
        [
            "",
            "## 当前研究缺口",
            "",
            "- 尚缺300W级PT-WPT样机证据。",
            "- 需要统一直流输入到负载/电池端的效率口径。",
            "- 需要把空间位移—互感矩阵—PT稳定边界—控制带宽放入同一验证框架。",
            "- 需要真实运动、参数温漂、金属环境、失耦保护与热设计证据。",
            "",
            "## 维护",
            "",
            "```powershell",
            "python '.\\examples\\wpt\\build_wpt_comparison.py' --notes '.\\notes\\literature' --output '.\\notes\\literature\\WPT Literature Comparison.md'",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notes", nargs="+", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    rows = list(notes(args.notes))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(make_page(rows), encoding="utf-8")
    print(f"WROTE: {args.output} ({len(rows)} paper(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
