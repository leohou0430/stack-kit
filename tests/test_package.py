import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "stack-kit"))

from scripts import package_skill as pack


class Distribution(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()

    def build(self, name, entries="SKILL.md", content="# Sample"):
        root = self.base / name
        root.mkdir()
        (root / "SKILL.md").write_text(content)
        (root / "link").symlink_to(root / "SKILL.md")
        manifest = root / "manifest"
        manifest.write_text(entries)
        with patch.multiple(pack, ROOT=root, MANIFEST=manifest):
            members = pack.read_members()
            pack.check_links(members)
            pack.check_privacy(members)
            output = root / "result.zip"
            pack.write_archive(output, members)
            with ZipFile(output) as archive:
                self.assertEqual(archive.namelist(), ["stack-kit/SKILL.md"])
            return output.read_bytes()

    def test_portable(self):
        self.assertEqual(self.build("one"), self.build("two"))

    def test_invalid_manifest(self):
        for index, entry in enumerate(["missing", "link", "SKILL.md", "../outside", ".env"]):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                self.build(str(index), "SKILL.md\n" + entry)

    def test_section(self):
        self.build("valid", content="# 示例 + A\n[ok](#示例--a)")
        self.build("fenced", content="# Title\n```markdown\n# Fake\n```\n[ok](#title)")
        with self.assertRaisesRegex(ValueError, "Unknown section"):
            self.build("fenced-heading", content="# Title\n```\n# Fake\n```\n[bad](#fake)")
        with self.assertRaisesRegex(ValueError, "Unknown section"):
            self.build("bad", content="[bad](#removed)")

    def test_privacy(self):
        with self.assertRaisesRegex(ValueError, r"Privacy pattern \(local path\)") as caught:
            self.build("leak", content="# Sample\nCopied from /Users/someone/private/notes.md\n")
        self.assertNotIn("someone", str(caught.exception))

    def test_version_matches_plugin_manifest(self):
        skill = (pack.ROOT / "SKILL.md").read_text(encoding="utf-8")
        manifest = pack.ROOT.parents[1] / ".claude-plugin" / "plugin.json"
        plugin = json.loads(manifest.read_text(encoding="utf-8"))
        version = re.search(r'^  version: "([^"]+)"$', skill, re.M)
        self.assertIsNotNone(version, "SKILL.md needs metadata.version")
        assert version is not None
        self.assertRegex(version.group(1), r"^\d+\.\d+\.\d+$")
        self.assertEqual(plugin["version"], version.group(1))

    def test_manifest_matches_skill_tree(self):
        members = pack.read_members()
        expected = {
            path
            for path in pack.ROOT.rglob("*")
            if path.is_file() and not pack.EXCLUDED_PARTS.intersection(path.relative_to(pack.ROOT).parts)
        }
        self.assertEqual(expected, set(members))

    def test_repository_texts_have_no_privacy_patterns(self):
        repo = pack.ROOT.parents[1]
        definitions = {
            (pack.ROOT / "scripts/package_skill.py").resolve(),
            Path(__file__).resolve(),
        }
        ignored = {
            ".git",
            "node_modules",
            "target",
            "dist",
            "coverage",
            "__pycache__",
            ".mypy_cache",
            ".ruff_cache",
            ".venv",
        }
        for path in repo.rglob("*"):
            parts = path.relative_to(repo).parts
            if not path.is_file() or path.resolve() in definitions or ignored.intersection(parts):
                continue
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_bytes().decode("utf-8", errors="replace")
            for label, pattern in pack.PRIVACY:
                self.assertIsNone(pattern.search(text), f"Privacy pattern ({label}) in {path.relative_to(repo)}")

    def test_public_assets(self):
        members = pack.read_members()
        pack.check_links(members)
        for folder in ["assets", "references", "rules", "schemas", "agents"]:
            for path in (pack.ROOT / folder).rglob("*"):
                if path.is_file() and not pack.EXCLUDED_PARTS.intersection(path.relative_to(pack.ROOT).parts):
                    if path.name.startswith(".env") and path.name != ".env.example":
                        continue
                    self.assertIn(path, members)
