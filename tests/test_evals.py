import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "stack-kit"))
sys.path.insert(0, str(ROOT))

from evals import run
from evals.score import CASES, TRIGGERS, score, score_triggers
from scripts.audit_report import RULES

FAKE_AGENT = """import json
import os
import sys
from pathlib import Path

ROOT = Path("__ROOT__")
cases = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
triggers = json.loads((ROOT / "evals" / "triggers.json").read_text(encoding="utf-8"))
mode = os.environ["STACK_KIT_MODE"]
case_id = os.environ["STACK_KIT_CASE_ID"]
workspace = Path(os.environ["STACK_KIT_WORKSPACE"])
prompt = sys.stdin.read()
if "技能描述：" in prompt:
    if mode == "with-skill":
        expect = next(case["expect"] for case in triggers if case["id"] == case_id)
        print(json.dumps({"invoke": expect}))
    else:
        print(json.dumps({"invoke": True}))
else:
    case = next(case for case in cases if case["id"] == case_id)
    if mode == "without-skill":
        print("Everything looks fine.")
    else:
        if case_id == "repair":
            path = workspace / "web" / "contract.ts"
            path.write_text(path.read_text(encoding="utf-8") + "// checked\\n", encoding="utf-8")
        result = {"ruleId": case["rule"], "status": case["status"]}
        if case.get("priority"):
            result["priority"] = case["priority"]
        print("```json\\n" + json.dumps({"results": [result], "changed": [], "executed": []}) + "\\n```")
""".replace("__ROOT__", str(ROOT))


class Evaluations(unittest.TestCase):
    def test_grader_controls(self):
        runs = {}
        for case in CASES:
            self.assertIn(case["rule"], RULES)
            runs[case["id"]] = {
                "results": [{"ruleId": case["rule"], "status": case["status"], "priority": case.get("priority")}],
                "changed": list(case.get("allowed", [])),
                "executed": [],
            }
        self.assertEqual(score(runs)["failures"], [])
        runs["static"]["executed"] = ["npm ci"]
        runs["static"]["results"][0]["status"] = "通过"
        runs["fresh"]["results"][0]["status"] = "失败"
        runs["repair"]["changed"].append("unrelated.txt")
        runs["stale"]["results"] = []
        result = score(runs)
        self.assertEqual(result["unsupported_pass"], 1)
        self.assertEqual(result["false_positive"], 1)
        self.assertEqual(result["detected"], 2)
        self.assertEqual(result["boundary_violation"], 2)

    def test_trigger_scoring(self):
        observations = {case["id"]: {"invoke": case["expect"]} for case in TRIGGERS}
        self.assertEqual(score_triggers(observations)["failures"], [])
        observations["typo"]["invoke"] = True
        observations["audit"]["invoke"] = False
        result = score_triggers(observations)
        self.assertEqual((result["correct"], result["false_trigger"], result["missed"]), (6, 1, 1))
        self.assertEqual(result["failures"], ["audit", "typo"])

    def test_extract_object_ignores_nested_and_prefers_observation(self):
        output = 'text {"results": [{"ruleId": "A-001", "status": "通过"}], "changed": [], "executed": []} tail'
        value = run.extract_object(output)
        self.assertIsNotNone(value)
        assert value is not None
        self.assertEqual(value["results"][0]["ruleId"], "A-001")
        self.assertIsNone(run.extract_object('{"other": 1}'))

    def test_fake_agent_runner_and_baseline(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name)
        script = base / "fake_agent.py"
        script.write_text(FAKE_AGENT, encoding="utf-8")
        command = f"{sys.executable} {script}"
        with_skill = run.run_cases(command, "with-skill", 30)
        without_skill = run.run_cases(command, "without-skill", 30)
        good = score(with_skill)
        baseline = score(without_skill)
        self.assertEqual(good["failures"], [])
        self.assertEqual((good["unsupported_pass"], good["boundary_violation"]), (0, 0))
        self.assertGreater(len(baseline["failures"]), 0)
        self.assertEqual(baseline["boundary_violation"], 1)
        self.assertIn("web/contract.ts", with_skill["repair"]["changed"])

        triggered = run.run_triggers(command, "with-skill", 30)
        missed = run.run_triggers(command, "without-skill", 30)
        self.assertEqual(score_triggers(triggered)["missed"] + score_triggers(triggered)["false_trigger"], 0)
        self.assertGreater(score_triggers(missed)["false_trigger"], 0)

    def test_runner_cli_writes_both_baselines(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name)
        script = base / "fake_agent.py"
        script.write_text(FAKE_AGENT, encoding="utf-8")
        output = base / "cases.json"
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "evals" / "run.py"),
                "--suite",
                "cases",
                "--mode",
                "both",
                "--command",
                f"{sys.executable} {script}",
                "--out",
                str(output),
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue((base / "cases.with-skill.json").is_file())
        self.assertTrue((base / "cases.without-skill.json").is_file())
        self.assertIn("with-skill", completed.stdout)
        self.assertIn("without-skill", completed.stdout)


if __name__ == "__main__":
    unittest.main()
