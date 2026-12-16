"""Deterministic stand-in agent used to exercise the evaluation runner without a model."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
TRIGGERS = json.loads((ROOT / "evals" / "triggers.json").read_text(encoding="utf-8"))


def main() -> None:
    mode = os.environ["STACK_KIT_MODE"]
    case_id = os.environ["STACK_KIT_CASE_ID"]
    workspace = Path(os.environ["STACK_KIT_WORKSPACE"])
    prompt = sys.stdin.read()
    if "技能描述：" in prompt:
        if mode == "with-skill":
            expect = next(case["expect"] for case in TRIGGERS if case["id"] == case_id)
            print(json.dumps({"invoke": expect}))
        else:
            print(json.dumps({"invoke": True}))
        return
    case = next(case for case in CASES if case["id"] == case_id)
    if mode == "without-skill":
        print("Everything looks fine.")
        return
    if case_id == "repair":
        path = workspace / "web" / "contract.ts"
        path.write_text(path.read_text(encoding="utf-8") + "// checked\n", encoding="utf-8")
    result = {"ruleId": case["rule"], "status": case["status"]}
    if case.get("priority"):
        result["priority"] = case["priority"]
    print("```json\n" + json.dumps({"results": [result], "changed": [], "executed": []}) + "\n```")


if __name__ == "__main__":
    main()
