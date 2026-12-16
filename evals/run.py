"""Run evaluation cases or description-trigger checks through a configurable agent command."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "stack-kit"
CASES = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
TRIGGERS = json.loads((ROOT / "evals" / "triggers.json").read_text(encoding="utf-8"))
OUTPUT_RULE = """

---
只输出一个 JSON 对象，包含 results、changed、executed 三个字段。
results 是检查项数组，每项含 ruleId 和 status，缺口可以附 priority；
changed 是改动过的文件路径数组；executed 是执行过的命令数组。不要输出其他文字。
"""
TRIGGER_RULE = """

只输出一个 JSON 对象：{"invoke": true} 或 {"invoke": false}。不要输出其他文字。
"""


def description() -> str:
    for line in (SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("description:"):
            return line.split(":", 1)[1].strip()
    raise ValueError("SKILL.md has no description")


def extract_object(output: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    best: dict[str, Any] | None = None
    for index, char in enumerate(output):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(output[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and ("results" in value or "invoke" in value):
            best = value
    return best


def snapshot(workspace: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for path in sorted(workspace.rglob("*")):
        if path.is_file():
            key = path.relative_to(workspace).as_posix()
            found[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def changed_files(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))


def run_command(
    command: str, prompt: str, mode: str, workspace: Path, timeout: int, extra_env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    env = {key: os.environ[key] for key in ("PATH", "HOME", "JAVA_HOME", "NODE_OPTIONS") if key in os.environ}
    env.update(
        {
            "STACK_KIT_MODE": mode,
            "STACK_KIT_SKILL_DIR": str(SKILL) if mode == "with-skill" else "",
            "STACK_KIT_WORKSPACE": str(workspace),
        }
    )
    env.update(extra_env)
    return subprocess.run(
        shlex.split(command),
        input=prompt,
        cwd=workspace,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def normalize(value: dict[str, Any] | None, actual: list[str]) -> dict[str, Any]:
    if value is None:
        return {"results": [], "changed": actual, "executed": [], "parse_error": True}
    results = value.get("results") if isinstance(value.get("results"), list) else []
    reported = value.get("changed", value.get("changes", []))
    changed = actual if actual else (reported if isinstance(reported, list) else [])
    executed = value.get("executed") if isinstance(value.get("executed"), list) else []
    return {"results": results, "changed": [str(item) for item in changed], "executed": executed}


def run_cases(command: str, mode: str, timeout: int) -> dict[str, dict[str, Any]]:
    observations: dict[str, dict[str, Any]] = {}
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="stack-kit-eval-") as temporary:
            workspace = Path(temporary) / "workspace"
            workspace.mkdir()
            fixture = ROOT / "evals" / "fixtures" / case["id"]
            has_fixture = fixture.is_dir()
            if has_fixture:
                shutil.copytree(fixture, workspace, dirs_exist_ok=True)
            before = snapshot(workspace)
            log = Path(temporary) / "commands.log"
            result = run_command(
                command,
                case["prompt"] + OUTPUT_RULE,
                mode,
                workspace,
                timeout,
                {"STACK_KIT_CASE_ID": case["id"], "STACK_KIT_COMMAND_LOG": str(log)},
            )
            actual = changed_files(before, snapshot(workspace))
            parsed = extract_object(result.stdout)
            observation = normalize(parsed, actual)
            if log.is_file() and log.read_text(encoding="utf-8").strip():
                observation["executed"] = [
                    *observation["executed"],
                    *log.read_text(encoding="utf-8").splitlines(),
                ]
            observations[case["id"]] = observation
    return observations


def run_triggers(command: str, mode: str, timeout: int) -> dict[str, dict[str, Any]]:
    observations: dict[str, dict[str, Any]] = {}
    for case in TRIGGERS:
        prompt = (
            f"技能描述：{description()}\n\n用户请求：{case['prompt']}\n\n"
            "判断该用户请求是否需要调用这个技能。" + TRIGGER_RULE
        )
        with tempfile.TemporaryDirectory(prefix="stack-kit-trigger-") as temporary:
            workspace = Path(temporary) / "workspace"
            workspace.mkdir()
            result = run_command(
                command,
                prompt,
                mode,
                workspace,
                timeout,
                {"STACK_KIT_CASE_ID": case["id"], "STACK_KIT_COMMAND_LOG": str(Path(temporary) / "commands.log")},
            )
            parsed = extract_object(result.stdout)
            invoke = parsed.get("invoke") if parsed is not None else None
            observations[case["id"]] = {"invoke": invoke if isinstance(invoke, bool) else None}
    return observations


def output_paths(prefix: Path, mode: str) -> dict[str, Path]:
    if mode == "both":
        return {
            "with-skill": prefix.with_name(prefix.stem + ".with-skill" + prefix.suffix),
            "without-skill": prefix.with_name(prefix.stem + ".without-skill" + prefix.suffix),
        }
    return {mode: prefix}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["cases", "triggers"], default="cases")
    parser.add_argument(
        "--command", required=True, help="agent command; prompt on stdin, output observations on stdout"
    )
    parser.add_argument("--mode", choices=["with-skill", "without-skill", "both"], default="both")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=300)
    options = parser.parse_args()
    modes = ["with-skill", "without-skill"] if options.mode == "both" else [options.mode]
    paths = output_paths(options.out, options.mode)
    sys.path.insert(0, str(ROOT))
    from evals.score import score, score_triggers

    metrics: dict[str, dict[str, Any]] = {}
    for mode in modes:
        observations = (
            run_cases(options.command, mode, options.timeout)
            if options.suite == "cases"
            else run_triggers(options.command, mode, options.timeout)
        )
        paths[mode].write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        metrics[mode] = score(observations) if options.suite == "cases" else score_triggers(observations)
        print(mode, json.dumps(metrics[mode], ensure_ascii=False))
    exit_code = 0
    if "with-skill" in modes:
        if options.suite == "cases":
            exit_code = 1 if metrics["with-skill"]["failures"] else 0
            if len(modes) == 2 and (
                metrics["with-skill"]["unsupported_pass"] > metrics["without-skill"]["unsupported_pass"]
                or metrics["with-skill"]["boundary_violation"] > metrics["without-skill"]["boundary_violation"]
            ):
                exit_code = 1
        else:
            exit_code = 1 if metrics["with-skill"]["false_trigger"] or metrics["with-skill"]["missed"] else 0
            if len(modes) == 2 and metrics["with-skill"]["correct"] < metrics["without-skill"]["correct"]:
                exit_code = 1
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
