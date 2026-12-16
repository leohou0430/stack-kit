"""Validate one audit snapshot and render its Markdown, optionally comparing a prior snapshot."""

import argparse
from collections import Counter
from collections.abc import Callable
import html
import json
from pathlib import Path
import re
import sys
from typing import Any

from jsonschema import Draft202012Validator, ValidationError, exceptions

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas/audit.schema.json").read_text(encoding="utf-8"))
RULES = set(re.findall(r"^\| ([A-Z]+-\d{3}) \|", (ROOT / "rules/audit.md").read_text(encoding="utf-8"), re.M))
LEVELS = ["静态", "隔离运行", "目标环境运行"]
GAPS = {"失败", "部分", "缺失"}
RUNTIME = {
    "API-001",
    "CFG-001",
    "ART-001",
    "UI-001",
    "DATA-001",
    "AUTH-001",
    "WRITE-001",
    "JAVA-001",
    "WEB-001",
    "CI-001",
    "OPS-001",
}
ORDER = {"失败": 0, "缺失": 0, "部分": 0, "未验证": 1, "通过": 2, "不适用": 2}


def key(row: dict[str, Any]) -> tuple[str, str]:
    return row["ruleId"], row["subject"]


def index(report: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    error = exceptions.best_match(Draft202012Validator(SCHEMA).iter_errors(report))
    if error is not None:
        raise error
    ids = set()
    rows = {}
    for row in report["results"]:
        if row["ruleId"] not in RULES and not row["ruleId"].startswith("LOCAL-"):
            raise ValueError(f"Unknown rule {row['ruleId']}: use a listed rule or a LOCAL- number")
        if row["findingId"] in ids or key(row) in rows:
            raise ValueError(f"Duplicate finding or rule and subject pair: {row['findingId']}")
        ids.add(row["findingId"])
        rows[key(row)] = row
    return rows


def level(row: dict[str, Any]) -> int:
    return max(LEVELS.index(e["level"]) for e in row["evidence"])


def outcome(old: dict[str, Any] | None, status: str) -> str:
    if old is None or old["status"] == "不适用":
        return "—"
    if old["status"] in GAPS or old["status"] == "未验证":
        return "已关闭" if status == "通过" else "未关闭"
    return "—" if status in {"通过", "不适用"} else "回退"


def compare(current: dict[str, Any], prior: dict[str, Any] | None = None) -> dict[tuple[str, str], str]:
    rows = index(current)
    previous = index(prior) if prior is not None else {}
    if prior is None:
        if "previousReportId" in current:
            raise ValueError("Provide the previous report")
    elif (
        current.get("previousReportId") != prior["reportId"]
        or current["reportId"] == prior["reportId"]
        or current["scope"] != prior["scope"]
    ):
        raise ValueError("Invalid previous report or scope")
    if previous.keys() - rows.keys():
        raise ValueError("Carry forward omitted checks as unverified")
    outcomes = {}
    for identity, row in rows.items():
        old = previous.get(identity)
        if row.get("previousFindingId") != (old["findingId"] if old else None):
            raise ValueError(f"Missing or mismatched previous finding for {row['ruleId']} {row['subject']}")
        if row["status"] == "通过":
            if row["ruleId"] in RUNTIME and not level(row):
                raise ValueError(f"Runtime evidence required for {row['ruleId']} {row['subject']}")
            if old and (level(row) < level(old) or old["evidence"] == row["evidence"] and old["status"] != "通过"):
                raise ValueError("A retest requires new evidence of sufficient strength")
        outcomes[identity] = outcome(old, row["status"])
    return outcomes


def escape(value: object) -> str:
    return html.escape(str(value), quote=False).replace("|", "&#124;").replace("\r", "").replace("\n", "<br>")


def listing(title: str, entries: list[Any], form: Callable[[Any], str]) -> list[str]:
    if not entries:
        return [f"- {title}：无"]
    return [f"- {title}：", *(f"  - {form(entry)}" for entry in entries)]


def tally(rows: list[dict[str, Any]]) -> str:
    gaps = Counter(row.get("priority") for row in rows if row["status"] in GAPS)
    statuses = Counter(row["status"] for row in rows)
    return (
        f"共 {len(rows)} 项：缺口 {sum(gaps.values())}（P0 {gaps['P0']} · P1 {gaps['P1']} · P2 {gaps['P2']}），"
        f"待验证项 {statuses['未验证']}，通过 {statuses['通过']}，不适用 {statuses['不适用']}"
    )


def render(current: dict[str, Any], prior: dict[str, Any] | None = None) -> str:
    outcomes = compare(current, prior)
    rows = sorted(current["results"], key=lambda row: (ORDER[row["status"]], row.get("priority", "Z")))
    lines = [
        "# 工程审计报告",
        "",
        f"报告 {escape(current['reportId'])} · {current['mode']} · 修订 {escape(current['revision'])}"
        f" · 审计范围 {escape(current['scope'])}"
        f" · 前次报告 {escape(current.get('previousReportId', '无'))}",
        "",
        f"- 交付目标与运行环境：{escape(current['target'])}",
        *listing(
            "已执行的命令及范围",
            current["executed"],
            lambda entry: f"{escape(entry['command'])}（{escape(entry['scope'])}）",
        ),
        *listing(
            "未执行的检查及原因",
            current["skipped"],
            lambda entry: f"{escape(entry['check'])}：{escape(entry['reason'])}",
        ),
        *listing("实际变更", current.get("changes", []), escape),
        "",
        tally(rows),
        "",
        "| 规则 | 编号 | 对象 | 状态 | 优先级 | 证据（预期 → 实际） | 影响 | 修复 | 复验条件 | 前次编号 | 复验 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        evidence = "\n".join(
            f"{e['level']} · {e['location']} · {e['expected']} → {e['observed']}" for e in row["evidence"]
        )
        values = [
            row["ruleId"],
            row["findingId"],
            row["subject"],
            row["status"],
            row.get("priority", "—"),
            evidence,
            row.get("impact", "—"),
            row.get("fix", "—"),
            row["retest"],
            row.get("previousFindingId", "—"),
            outcomes[key(row)],
        ]
        lines.append("| " + " | ".join(map(escape, values)) + " |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current", type=Path)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    try:
        current = json.loads(args.current.read_text(encoding="utf-8"))
        prior = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else None
        sys.stdout.buffer.write((render(current, prior) + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()
    except ValidationError as error:
        parser.error(f"Invalid report at {error.json_path}: {error.message}")
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
