import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "stack-kit"))

from scripts.audit_report import index
from scripts.collect import collect

POM = """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <properties>
        <checkstyle.version>1.2.3</checkstyle.version>
        <checkstyle.engine.version>14.5.0</checkstyle.engine.version>
    </properties>
    <build>
        <pluginManagement>
            <plugins><plugin><artifactId>spotbugs-maven-plugin</artifactId></plugin></plugins>
        </pluginManagement>
        <plugins>
            <plugin>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>${checkstyle.version}</version>
                <configuration>
                    <configLocation>${project.basedir}/config/checkstyle/checkstyle.xml</configLocation>
                    <includeTestSourceDirectory>true</includeTestSourceDirectory>
                    <failOnViolation>true</failOnViolation>
                </configuration>
                <executions>
                    <execution><id>style</id><phase>validate</phase><goals><goal>check</goal></goals></execution>
                </executions>
                <dependencies>
                    <dependency><groupId>com.puppycrawl.tools</groupId><artifactId>checkstyle</artifactId>
                        <version>${checkstyle.engine.version}</version></dependency>
                </dependencies>
            </plugin>
            <plugin>
                <artifactId>exec-maven-plugin</artifactId>
                <configuration><arguments><argument>node_modules/vite/bin/vite.js</argument></arguments></configuration>
            </plugin>
        </plugins>
    </build>
</project>
"""

WORKFLOW = """name: Quality
on: [push, pull_request]
permissions:
  contents: read
jobs:
  verify:
    steps:
      - uses: actions/checkout@v6
      - run: npm test
      - run: sh scripts/verify.sh
      - name: package
        run: |
          ./mvnw -B verify
          echo done
"""


def fixture(root):
    files = {
        ".git/HEAD": "ref: refs/heads/main\n",
        ".git/refs/heads/main": "0123456789abcdef0123456789abcdef01234567\n",
        "pom.xml": POM,
        "config/checkstyle/checkstyle.xml": '<module name="Checker"/>',
        "web/package.json": {
            "scripts": {
                "lint": "eslint .",
                "format:check": "prettier --check .",
                "typecheck": "vue-tsc --noEmit",
                "test": "vitest run",
                "build": "vite build",
            },
            "engines": {"node": "^24.15.0"},
            "dependencies": {"vue": "3.5.47"},
            "devDependencies": {"eslint": "^10.0.0", "ajv": "8.20.0"},
        },
        "web/package-lock.json": {"lockfileVersion": 3, "packages": {}},
        "web/eslint.config.js": "export default []",
        "web/tsconfig.json": {"compilerOptions": {"strict": True}},
        ".github/workflows/quality.yml": WORKFLOW,
        "src/main/resources/application.properties": "server.port=${APP_PORT:8080}\n",
        "src/main/resources/application-postgresql.properties": "spring.datasource.url=${APP_DB_URL}\n",
        ".gitignore": ".env\n",
        ".env.example": "APP_PORT=8080\n",
        "src/main/resources/db/migration/V001__init.sql": "CREATE TABLE t (id int);",
        "src/main/resources/db/migration/V002__more.sql": "ALTER TABLE t ADD COLUMN x int;",
        "api/openapi.json": {"paths": {"/a": {"get": {"operationId": "listA"}}}},
        "src/test/java/ApiTest.java": "class ApiTest { /* rejects with 401 */ }",
    }
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")


class Collector(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Path(scratch.name).resolve() / "sample"
        self.repo.mkdir()

    def observed(self, report, rule, subject=None):
        return "\n".join(
            entry["observed"]
            for row in report["results"]
            if row["ruleId"] == rule and subject in (None, row["subject"])
            for entry in row["evidence"]
        )

    def test_draft_is_valid_and_never_judges(self):
        fixture(self.repo)
        report = collect(self.repo, "全部")
        index(report)
        self.assertTrue(report["results"])
        self.assertEqual({row["status"] for row in report["results"]}, {"未验证"})
        self.assertEqual(report["mode"], "检查")
        self.assertNotIn("changes", report)
        self.assertEqual(report["revision"], "0123456789ab")
        self.assertNotIn(str(self.repo), json.dumps(report, ensure_ascii=False))

    def test_rows_follow_the_evidence_found(self):
        fixture(self.repo)
        report = collect(self.repo, "全部")
        covered = {row["ruleId"] for row in report["results"]}
        self.assertEqual(
            covered,
            {"DEP-001", "JAVA-001", "WEB-001", "CI-001", "CFG-001", "DATA-001", "API-001", "ART-001"},
        )
        self.assertEqual(
            [item["check"] for item in report["skipped"]],
            ["AUD-001", "AUTH-001", "MOD-001", "OPS-001", "UI-001", "WRITE-001"],
        )
        self.assertIn("授权记录", report["skipped"][0]["reason"])
        self.assertIn("架构测试", report["skipped"][2]["reason"])

    def test_facts_name_what_was_seen(self):
        fixture(self.repo)
        report = collect(self.repo, "全部")
        self.assertIn("lockfileVersion 3", self.observed(report, "DEP-001"))
        self.assertIn("其中 1 个使用范围", self.observed(report, "DEP-001"))
        java = self.observed(report, "JAVA-001")
        for fact in (
            "执行 style：阶段 validate",
            "includeTestSourceDirectory=true",
            "failOnViolation=true",
            "config/checkstyle/checkstyle.xml：存在",
            "checkstyle 的版本：14.5.0",
            "仅在 pluginManagement 中声明：spotbugs-maven-plugin",
        ):
            self.assertIn(fact, java)
        self.assertIn("tsconfig 开启 strict", self.observed(report, "WEB-001"))
        pipeline = self.observed(report, "CI-001")
        for fact in (
            "触发：push,pull_request",
            "权限：contents: read",
            "其中 0 个固定到提交",
            "./mvnw -B verify",
            "scripts/verify.sh",
        ):
            self.assertIn(fact, pipeline)
        self.assertIn("APP_DB_URL", self.observed(report, "CFG-001", "postgresql"))
        self.assertIn("占位符：无", self.observed(report, "CFG-001", "default"))
        self.assertIn(".gitignore：.env", self.observed(report, "CFG-001", "配置模板"))
        self.assertIn("2 个文件：V001__init.sql 至 V002__more.sql", self.observed(report, "DATA-001"))
        self.assertIn("声明了 1 个 operationId", self.observed(report, "API-001"))
        self.assertIn("exec-maven-plugin", self.observed(report, "ART-001"))

    def test_empty_repository_records_what_is_missing(self):
        report = collect(self.repo, "全部")
        index(report)
        self.assertEqual({row["ruleId"] for row in report["results"]}, {"DEP-001", "CI-001", "CFG-001"})
        self.assertIn("未识别到", self.observed(report, "DEP-001"))
        self.assertIn("未找到工作流文件", self.observed(report, "CI-001"))
        self.assertEqual(report["revision"], "未取得版本号")
        self.assertTrue(report["reportId"].startswith("draft-"))

    def test_wrapper_without_checksum_is_reported(self):
        (self.repo / "pom.xml").write_text("<project/>", encoding="utf-8")
        wrapper = self.repo / ".mvn" / "wrapper"
        wrapper.mkdir(parents=True)
        scripts = self.repo / "scripts"
        scripts.mkdir()
        (scripts / "audit-requirements.txt").write_text(
            "jsonschema==4.26.0 \\\n    --hash=sha256:abc\n", encoding="utf-8"
        )
        (wrapper / "maven-wrapper.properties").write_text(
            "distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/"
            "apache-maven-3.9.16-bin.zip\n",
            encoding="utf-8",
        )
        observed = self.observed(collect(self.repo, "全部"), "DEP-001")
        self.assertIn("Wrapper 指向 Maven 3.9.16；缺少 SHA-256 校验值", observed)
        self.assertIn("Pipfile.lock 或 pdm.lock；清单自带哈希", observed)


if __name__ == "__main__":
    unittest.main()
