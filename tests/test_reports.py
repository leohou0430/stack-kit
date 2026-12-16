from copy import deepcopy
import json
import sys
import unittest
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "stack-kit"))

from scripts.audit_report import ROOT, SCHEMA, compare, render


class Reports(unittest.TestCase):
    def setUp(self):
        self.old = json.loads((ROOT / "assets/audit-example.json").read_text(encoding="utf-8"))
        self.new = deepcopy(self.old)
        self.new.update(
            previousReportId="sample-1",
            reportId="sample-2",
            mode="修复",
            revision="sample-v2",
            changes=["web/contract.ts：按结构定义校验字段类型"],
        )
        self.row = self.new["results"][0]
        self.row.update(previousFindingId="F-001", findingId="F-002", status="通过")
        for key in ("priority", "impact", "fix"):
            del self.row[key]
        self.row["evidence"][0]["observed"] = "原契约通过 | 错误类型被拒绝"

    def test_schema_and_retest(self):
        Draft202012Validator.check_schema(SCHEMA)
        first = render(self.old)
        self.assertIn("检查 · 修订 sample-v1", first)
        self.assertIn("node web/contract.ts", first)
        self.assertIn("浏览器复验：合成示例未执行", first)
        self.assertIn("P1", first)
        output = render(self.new, self.old)
        self.assertIn("修复 · 修订 sample-v2", output)
        self.assertIn("已关闭", output)
        self.assertIn("&#124;", output)
        self.assertIn("F-001", output)
        self.assertEqual(self.old["results"][0]["status"], "失败")

    def test_no_false_closure(self):
        for status in ("未验证", "不适用"):
            self.row["status"] = status
            self.assertIn("未关闭", render(self.new, self.old))
        self.row["status"] = "通过"
        self.row["evidence"][0]["level"] = "静态"
        with self.assertRaises(ValueError):
            compare(self.new, self.old)

    def test_rejections(self):
        changes: dict[str, Any]
        for changes in (
            {"previousFindingId": "unknown"},
            {"subject": "other"},
            {"evidence": []},
            {"ruleId": "UNKNOWN-002"},
            {"status": "失败"},
            {"evidence": self.old["results"][0]["evidence"]},
        ):
            with self.subTest(changes=changes), self.assertRaises((ValueError, ValidationError)):
                candidate = deepcopy(self.new)
                candidate["results"][0].update(changes)
                compare(candidate, self.old)
        with self.assertRaises(ValueError):
            compare(self.new)
        with self.assertRaises(ValueError):
            compare(dict(self.new, scope="other"), self.old)

    def test_modes(self):
        checking = deepcopy(self.old)
        checking["changes"] = ["web/contract.ts"]
        with self.assertRaises(ValidationError):
            compare(checking)
        for mode in ("创建", "修复"):
            candidate = deepcopy(self.old)
            candidate["mode"] = mode
            with self.subTest(mode=mode), self.assertRaises(ValidationError):
                compare(candidate)
            candidate = deepcopy(self.new)
            candidate.update(mode=mode, executed=[])
            with self.subTest(mode=mode, executed=[]), self.assertRaises(ValidationError):
                compare(candidate)

    def test_regression_is_flagged(self):
        current = deepcopy(self.new)
        current.update(previousReportId="sample-2", reportId="sample-3", revision="sample-v3")
        current["results"][0].update(
            previousFindingId="F-002",
            findingId="F-003",
            status="失败",
            priority="P1",
            impact="错误的返回类型可能进入发布包",
            fix="恢复类型校验",
        )
        output = render(current, self.new)
        self.assertIn("回退", output)
        self.assertNotIn("已关闭", output)
        current["results"][0]["status"] = "不适用"
        for key in ("priority", "impact", "fix"):
            current["results"][0].pop(key)
        self.assertNotIn("回退", render(current, self.new))

    def test_gaps_precede_unverified_and_passes(self):
        report = deepcopy(self.old)
        base = report["results"][0]
        shapes = [
            ("F-1", "getExhibit", "失败", "P2"),
            ("F-2", "health", "未验证", None),
            ("F-3", "home", "通过", None),
            ("F-4", "search", "失败", "P0"),
        ]
        report["results"] = []
        for finding, subject, status, priority in shapes:
            row = deepcopy(base)
            row.update(findingId=finding, subject=subject, status=status)
            row.pop("priority", None)
            row.pop("impact", None)
            row.pop("fix", None)
            if priority:
                row.update(priority=priority, impact="影响", fix="修复")
            report["results"].append(row)
        body = render(report).splitlines()
        order = [
            next(index for index, line in enumerate(body) if f" {finding} " in line)
            for finding in ("F-4", "F-1", "F-2", "F-3")
        ]
        self.assertEqual(order, sorted(order))
        self.assertIn("共 4 项：缺口 2（P0 1 · P1 0 · P2 1），待验证项 1，通过 1，不适用 0", render(report))
