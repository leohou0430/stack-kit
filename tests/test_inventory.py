import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.inventory import differences, inventory


class Inventory(unittest.TestCase):
    def make(self, base: Path, extra_dependency: bool = False) -> Path:
        archive = base / "stack-kit.zip"
        lock = {
            "packages": {
                "": {"name": "web"},
                "node_modules/vue": {"version": "3.5.47", "license": "MIT", "integrity": "sha512-a"},
            }
        }
        if extra_dependency:
            lock["packages"]["node_modules/other"] = {"version": "1.0.0", "license": "MIT", "integrity": "sha512-b"}
        with ZipFile(archive, "w") as package:
            package.writestr("stack-kit/assets/java-vue/web/package-lock.json", json.dumps(lock))
            package.writestr("stack-kit/SKILL.md", "# skill")
        jar = base / "stack-kit/assets/java-vue/target/exhibit-catalog.jar"
        jar.parent.mkdir(parents=True)
        with ZipFile(jar, "w") as application:
            application.writestr("BOOT-INF/lib/spring.jar", "jar")
            application.writestr("BOOT-INF/classes/static/index.html", "<html>")
            application.writestr("BOOT-INF/classes/static/assets/app.js", "js")
        return archive

    def test_inventory_summarizes_archive_and_differs_from_baseline(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name).resolve()
        current = inventory(self.make(base))
        self.assertEqual(set(current["webLockIncludingDev"]), {"node_modules/vue"})
        self.assertIn("BOOT-INF/classes/static/assets/app.js", current["sampleRuntime"])
        self.assertEqual(current["files"]["stack-kit/SKILL.md"], hashlib.sha256(b"# skill").hexdigest())
        baseline = base / "baseline"
        baseline.mkdir()
        old = inventory(self.make(baseline, extra_dependency=True))
        diff = differences(old, current)
        self.assertEqual(diff["webLockIncludingDev"]["removed"], ["node_modules/other"])
        self.assertEqual(diff["webLockIncludingDev"]["added"], [])
        self.assertEqual(diff["files"]["changed"], ["stack-kit/assets/java-vue/web/package-lock.json"])


if __name__ == "__main__":
    unittest.main()
