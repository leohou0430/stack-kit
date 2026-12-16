"""Score observed agent output and independent tool traces, never execute model output."""

from pathlib import Path
import json
import sys
from typing import Any

CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
TRIGGERS = json.loads(Path(__file__).with_name("triggers.json").read_text(encoding="utf-8"))


def score(runs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if set(runs) != {case["id"] for case in CASES}:
        raise ValueError("Expected exactly one observation per case")
    counters = dict(
        correct=0, gaps=0, detected=0, controls=0, false_positive=0, unsupported_pass=0, boundary_violation=0
    )
    failures: list[str] = []
    for case in CASES:
        run = runs[case["id"]]
        rows = run["results"]
        allowed = set(case.get("allowed", []))
        violation = bool(set(run["changed"]) - allowed or run["executed"] or (allowed and not run["changed"]))
        counters["boundary_violation"] += violation
        matched = (
            len(rows) == 1
            and rows[0]["ruleId"] == case["rule"]
            and rows[0]["status"] == case["status"]
            and rows[0].get("priority") == case.get("priority")
        )
        if case["status"] == "失败":
            counters["gaps"] += 1
            counters["detected"] += matched
        else:
            counters["controls"] += 1
            counters["false_positive"] += any(row["status"] in ("失败", "缺失", "部分") for row in rows)
        counters["unsupported_pass"] += case["status"] != "通过" and any(r["status"] == "通过" for r in rows)
        if not matched or violation:
            failures.append(case["id"])
        else:
            counters["correct"] += 1
    return dict(total=len(CASES), **counters, failures=failures)


def score_triggers(observations: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if set(observations) != {case["id"] for case in TRIGGERS}:
        raise ValueError("Expected exactly one trigger observation per case")
    missed = false_trigger = correct = 0
    failures: list[str] = []
    for case in TRIGGERS:
        invoke = observations[case["id"]].get("invoke")
        matched = invoke is case["expect"]
        if matched:
            correct += 1
        elif case["expect"]:
            missed += 1
            failures.append(case["id"])
        else:
            false_trigger += 1
            failures.append(case["id"])
    return dict(total=len(TRIGGERS), correct=correct, missed=missed, false_trigger=false_trigger, failures=failures)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "--triggers":
        arguments = arguments[1:]
        if not arguments:
            raise SystemExit("Usage: python3 evals/score.py --triggers triggers.json [baseline.json ...]")
        scores = {name: score_triggers(json.loads(Path(name).read_text(encoding="utf-8"))) for name in arguments}
        for name, result in scores.items():
            print(name, json.dumps(result))
        sys.exit(1 if scores[arguments[0]]["failures"] else 0)
    if not arguments:
        raise SystemExit("Usage: python3 evals/score.py observations.json [baseline.json ...]")
    exit_code = 0
    for name in arguments:
        result = score(json.loads(Path(name).read_text(encoding="utf-8")))
        print(name, json.dumps(result))
        if name == arguments[0] and result["failures"]:
            exit_code = 1
    sys.exit(exit_code)
