"""Collect static facts about a repository into a draft audit report.

The collector only reads files. It never judges: every check stays unverified until the agent
adds its own judgement and runtime evidence.
"""

from collections.abc import Sequence
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any
import xml.etree.ElementTree as ElementTree

ROOT = Path(__file__).resolve().parents[1]
# Build manifests grouped by ecosystem, for example {"maven": [PurePosixPath("pom.xml")]}.
Manifests = dict[str, list[PurePosixPath]]
SKIP_DIRS = {
    ".git",
    ".gradle",
    ".idea",
    ".next",
    ".terraform",
    ".venv",
    ".vscode",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "out",
    "target",
    "venv",
}
# Rules whose minimum evidence is a run; the reason tells the agent what is missing.
NEEDS_A_RUN = {
    "AUD-001": "只读边界只能由本次会话的授权记录和前后差异证明",
    "MOD-001": "依赖方向需要架构测试或依赖分析的运行结果",
    "UI-001": "异步界面行为需要运行组件测试或浏览器",
    "WRITE-001": "幂等与并发需要重复请求和并发请求的运行结果",
    "OPS-001": "恢复能力需要隔离恢复演练",
}
NPM_LOCKS = ("package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb")
PYTHON_LOCKS = ("uv.lock", "poetry.lock", "Pipfile.lock", "pdm.lock")
JAVA_ANALYZERS = {
    "maven-checkstyle-plugin",
    "spotless-maven-plugin",
    "maven-pmd-plugin",
    "spotbugs-maven-plugin",
    "error-prone",
    "archunit-junit5",
}
WEB_SCRIPTS = ("lint", "format:check", "format", "typecheck", "type-check", "test", "check", "build")
WEB_CONFIGS = re.compile(
    r"^(?:eslint\.config\..*|\.eslintrc(?:\..*)?|\.prettierrc(?:\..*)?|prettier\.config\..*"
    r"|tsconfig.*\.json|biome\.jsonc?)$"
)
AUTH_LIBRARIES = re.compile(
    r"spring-boot-starter-security|spring-security-|oauth2|oidc|jsonwebtoken|jjwt|nimbus-jose"
    r"|passport|next-auth|@auth/|openid-client|keycloak|authlib|django-allauth",
    re.I,
)
AUTH_TESTS = re.compile(
    r"@WithMockUser|@WithJwtAuth|spring-security-test|WithUserDetails|jwt\(\)|SecurityMockMvc|oauth2|oidc"
    "|force_login|sign_in"
)
TEST_WORDS = re.compile(
    r"\b(?:mvnw?|gradlew?|npm|pnpm|yarn|bun|pytest|tox|nox|go test|cargo test|vitest|jest"
    r"|playwright|ruff|eslint|vue-tsc|tsc|unittest|verify|smoke|check|audit)\b"
)
CONTRACT_TOOLS = re.compile(
    r"ajv|zod|openapi-typescript|openapi-generator|springdoc|swagger-|prism|schemathesis"
    r"|dredd|orval|@hey-api|pact|spectral",
    re.I,
)
LOCAL_SCRIPT = re.compile(r"\b(?:sh|bash|python3?|node|make|ruby)\s+((?:[\w.-]+/)*[\w.-]+\.(?:sh|py|mjs|js))\b")
FLYWAY = re.compile(r"V(\d+(?:[._]\d+)*)__.*\.(?:sql|java|kt)$")
MIGRATION_DIRS = re.compile(r"(?:^|/)(?:db/migration|db/changelog|alembic/versions|prisma/migrations|migrations)$")


def rule_table() -> dict[str, str]:
    body = (ROOT / "rules/audit.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| ([A-Z]+-\d{3}) \| .+? \| .+? \| (.+?) \|$", body, re.M)
    return {rule: re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", retest) for rule, retest in rows}


RULES = rule_table()


class Draft:
    """Evidence gathered per rule and subject."""

    def __init__(self) -> None:
        self.facts: dict[tuple[str, str], list[dict[str, str]]] = {}

    def note(self, rule: str, subject: str, location: str, expected: str, observed: str) -> None:
        self.facts.setdefault((rule, subject), []).append(
            {"level": "静态", "location": location or ".", "expected": expected, "observed": observed}
        )

    def report(self, repo: Path, scope: str) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for (rule, subject), evidence in sorted(self.facts.items()):
            results.append(
                {
                    "ruleId": rule,
                    "findingId": f"draft-{len(results) + 1}",
                    "subject": subject,
                    "status": "未验证",
                    "evidence": evidence,
                    "retest": RULES[rule],
                }
            )
        seen = {row["ruleId"] for row in results}
        skipped = [
            {"check": rule, "reason": NEEDS_A_RUN.get(rule, "静态采集没有找到与此规则相关的文件")}
            for rule in sorted(RULES)
            if rule not in seen
        ]
        name = re.sub(r"[^\w.-]+", "-", repo.name).strip("-") or "repository"
        return {
            "schemaVersion": "1.1",
            "reportId": f"draft-{name}",
            "mode": "检查",
            "revision": revision(repo),
            "scope": scope,
            "target": "未确定：静态采集没有运行目标项目",
            "executed": [],
            "skipped": skipped,
            "results": results,
        }


def text(path: Path) -> str:
    try:
        if path.stat().st_size > 1_000_000:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def load(path: Path) -> dict[str, Any]:
    try:
        return json.loads(text(path))
    except ValueError:
        return {}


def listing(items: Sequence[object], limit: int = 6) -> str:
    shown = [str(item) for item in items[:limit]]
    return "、".join(shown) + ("…" if len(items) > limit else "")


def walk(repo: Path) -> list[PurePosixPath]:
    files: list[PurePosixPath] = []
    for directory, names, members in os.walk(repo):
        names[:] = sorted(name for name in names if name not in SKIP_DIRS)
        for member in sorted(members):
            path = Path(directory) / member
            if not path.is_symlink():
                files.append(PurePosixPath(path.relative_to(repo).as_posix()))
    return files[:20000]


def revision(repo: Path) -> str:
    try:
        head = (repo / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head[:12]
        ref = head[5:].strip()
        loose = repo / ".git" / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip()[:12]
        for line in (repo / ".git" / "packed-refs").read_text(encoding="utf-8").splitlines():
            name, _, tip = line.partition(" ")
            if name == ref:
                return tip[:12]
    except OSError:
        pass
    return "未取得版本号"


def ecosystems(files: list[PurePosixPath]) -> dict[str, list[PurePosixPath]]:
    found: dict[str, list[PurePosixPath]] = {}
    for path in files:
        name = path.name
        if name == "pom.xml":
            kind = "maven"
        elif name in {"build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"}:
            kind = "gradle"
        elif name == "package.json":
            kind = "npm"
        elif name == "go.mod":
            kind = "go"
        elif name == "Cargo.toml":
            kind = "rust"
        elif name in {"pyproject.toml", "setup.py", "Pipfile"} or re.fullmatch(
            r"[\w-]*requirements[\w-]*\.(?:txt|in)", name
        ):
            kind = "python"
        else:
            continue
        found.setdefault(kind, []).append(path)
    return found


def declared(kind: str, manifest: Path) -> list[str]:
    """Names a manifest declares; other build files are scanned token by token."""
    if kind == "npm":
        data = load(manifest)
        return list({**data.get("dependencies", {}), **data.get("devDependencies", {})})
    return re.findall(r"[A-Za-z0-9@/._-]+", text(manifest))


def matched(kind: str, manifests: list[PurePosixPath], repo: Path, pattern: re.Pattern[str]) -> set[str]:
    found: set[str] = set()
    for manifest in manifests[:5]:
        found.update(name for name in declared(kind, repo / manifest) if pattern.search(name))
    return found


def dependencies(repo: Path, found: Manifests, draft: Draft) -> None:
    subject = "依赖清单"
    if not found:
        draft.note(
            "DEP-001", subject, ".", "存在受支持的构建清单", "未识别到 Maven、Gradle、npm、Python、Go 或 Rust 的清单"
        )
        return
    summary = "；".join(f"{kind} {len(paths)} 份" for kind, paths in sorted(found.items()))
    draft.note("DEP-001", subject, ".", "已识别的构建系统", summary)
    for manifest in found.get("npm", [])[:5]:
        data = load(repo / manifest)
        declared = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        floating = sum(
            1 for version in declared.values() if re.match(r"^[\^~*xX]|^>=|^latest$|^workspace:", str(version))
        )
        directory = repo / manifest.parent
        locks = [name for name in NPM_LOCKS if (directory / name).is_file()]
        locked = ""
        if "package-lock.json" in locks:
            locked = f"（lockfileVersion {load(directory / 'package-lock.json').get('lockfileVersion', '?')}）"
        draft.note(
            "DEP-001",
            subject,
            str(manifest),
            "直接依赖的版本写法与锁文件",
            f"{len(declared)} 个直接依赖，其中 {floating} 个使用范围；锁文件：{', '.join(locks) or '未找到'}{locked}",
        )
        pins = {key: data[key] for key in ("engines", "packageManager") if data.get(key)}
        npmrc = directory / ".npmrc"
        keys = [
            line.split("=", 1)[0].strip()
            for line in text(npmrc).splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        if pins or keys:
            draft.note(
                "DEP-001",
                subject,
                str(manifest),
                "工具链与 npm 配置",
                f"{json.dumps(pins, ensure_ascii=False) if pins else '未声明 engines 或 packageManager'}"
                f"；.npmrc 的键：{', '.join(keys) or '无'}",
            )
    for manifest in found.get("maven", [])[:5]:
        props = repo / manifest.parent / ".mvn" / "wrapper" / "maven-wrapper.properties"
        if not props.is_file():
            draft.note(
                "DEP-001", subject, str(manifest), "Maven 版本与完整性", "没有 Maven Wrapper，Maven 版本由环境决定"
            )
            continue
        entries = dict(
            line.split("=", 1) for line in text(props).splitlines() if "=" in line and not line.startswith("#")
        )
        version = re.search(r"apache-maven/([^/]+)/", entries.get("distributionUrl", ""))
        checksum = "带" if entries.get("distributionSha256Sum") else "缺少"
        draft.note(
            "DEP-001",
            subject,
            props.relative_to(repo).as_posix(),
            "Maven 版本与完整性",
            f"Wrapper 指向 Maven {version.group(1) if version else '未解析'}；{checksum} SHA-256 校验值",
        )
    for manifest in found.get("python", [])[:5]:
        locks = [name for name in PYTHON_LOCKS if (repo / manifest.parent / name).is_file()]
        hashed = bool(re.fullmatch(r"[\w-]*requirements[\w-]*\.txt", manifest.name)) and "--hash=" in text(
            repo / manifest
        )
        observed = f"锁文件：{', '.join(locks)}" if locks else "未发现 uv.lock、poetry.lock、Pipfile.lock 或 pdm.lock"
        draft.note("DEP-001", subject, str(manifest), "Python 锁文件", observed + ("；清单自带哈希" if hashed else ""))


def block_items(lines: list[str], index: int, rest: str) -> str:
    """Value of a top-level key: its inline form or the child lines directly below it."""
    rest = rest.split("#", 1)[0].strip()
    if rest:
        return rest.strip("[]{}").replace(" ", "") or "未声明"
    items: list[str] = []
    level: int | None = None
    for line in lines[index + 1 :]:
        stripped = line.split("#", 1)[0].rstrip()
        indent = len(stripped) - len(stripped.lstrip())
        if not stripped or indent == 0:
            if not stripped:
                continue
            break
        level = indent if level is None else level
        if indent == level:
            items.append(stripped.strip().lstrip("- ").rstrip(":")[:80])
    return "、".join(items) or "未声明"


def workflow_policy(body: str) -> tuple[str, str]:
    lines = body.splitlines()
    triggers = permissions = "未声明"
    for index, line in enumerate(lines):
        if not line or line[0] in " #":
            continue
        key, _, rest = line.partition(":")
        key = key.strip().strip("\"'")
        if key == "on":
            triggers = block_items(lines, index, rest)
        elif key == "permissions":
            permissions = block_items(lines, index, rest)
    return triggers, permissions


def workflow_steps(body: str) -> tuple[list[str], list[str]]:
    lines = body.splitlines()
    uses: list[str] = []
    runs: list[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        found = re.match(r"^(?:- )?uses:\s*[\"']?([^\"'\s#]+)", stripped)
        if found:
            uses.append(found.group(1))
            continue
        run = re.match(r"^(?:- )?run:\s*(.*)$", stripped)
        if not run:
            continue
        rest = run.group(1).strip()
        if rest and rest[0] not in "|>":
            runs.append(rest.strip("\"'"))
            continue
        indent = len(line) - len(line.lstrip())
        for follow in lines[index + 1 :]:
            if follow.strip() and len(follow) - len(follow.lstrip()) <= indent:
                break
            if follow.strip():
                runs.append(follow.strip())
    return uses, runs


def workflows(repo: Path, files: list[PurePosixPath], draft: Draft) -> None:
    definitions = [
        path for path in files if path.parts[:2] == (".github", "workflows") and path.suffix in {".yml", ".yaml"}
    ]
    definitions += [path for path in files if path.name in {".gitlab-ci.yml", ".gitlab-ci.yaml", "Jenkinsfile"}]
    if not definitions:
        draft.note("CI-001", "流水线", ".github/workflows", "存在工作流定义", "未找到工作流文件")
    for path in definitions[:10]:
        body = text(repo / path)
        triggers, permissions = workflow_policy(body)
        uses, runs = workflow_steps(body)
        pinned = sum(1 for ref in uses if re.fullmatch(r"[0-9a-f]{40}", ref.rsplit("@", 1)[-1]))
        checks = [line for line in runs if TEST_WORDS.search(line)]
        scripts = sorted({found.group(1) for line in runs for found in LOCAL_SCRIPT.finditer(line)})
        draft.note("CI-001", path.name, str(path), "触发条件与权限", f"触发：{triggers}；权限：{permissions}")
        draft.note(
            "CI-001",
            path.name,
            str(path),
            "动作引用及其固定方式",
            f"{len(uses)} 个引用，其中 {pinned} 个固定到提交；引用：{listing(sorted(set(uses)), 12) or '无'}",
        )
        observed = listing(checks, 8) or "未识别到测试或检查命令"
        observed += f"；调用的本地脚本：{listing(scripts)}" if scripts else ""
        draft.note("CI-001", path.name, str(path), "疑似测试或检查的命令", observed)


def nodes(element: ElementTree.Element, *path: str) -> list[ElementTree.Element]:
    current = [element]
    for name in path:
        current = [child for node in current for child in node if local(child.tag) == name]
    return current


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def value(node: ElementTree.Element, name: str, properties: dict[str, str]) -> str | None:
    child = next(iter(nodes(node, name)), None)
    if child is None:
        return None
    return re.sub(r"\$\{([^}]+)\}", lambda m: properties.get(m.group(1), m.group(0)), (child.text or "").strip())


def setting(plugin: ElementTree.Element, key: str, properties: dict[str, str]) -> str | None:
    """Value of a key in the plugin's <configuration>, with POM properties resolved."""
    configuration = next(iter(nodes(plugin, "configuration")), None)
    return value(configuration, key, properties) if configuration is not None else None


def plugins(project: ElementTree.Element, container: list[str]) -> list[ElementTree.Element]:
    """Plugin nodes under <build> or any profile's <build>, inside the given container path."""
    builds = nodes(project, "build") + [
        build for profile in nodes(project, "profiles", "profile") for build in nodes(profile, "build")
    ]
    return [plugin for build in builds for scope in nodes(build, *container) for plugin in nodes(scope, "plugin")]


def java_gates(repo: Path, found: Manifests, draft: Draft) -> None:
    for manifest in found.get("maven", [])[:10]:
        subject = str(manifest)
        body = text(repo / manifest)
        problem = "文件为空、过大或含 DTD" if not body or "<!DOCTYPE" in body or "<!ENTITY" in body else None
        try:
            project = ElementTree.fromstring(body) if problem is None else None
        except ElementTree.ParseError as error:
            project, problem = None, str(error)
        if problem or project is None:
            draft.note("JAVA-001", subject, subject, "可解析的 POM", f"未解析：{problem or '未知解析错误'}")
            continue
        properties = {
            local(node.tag): (node.text or "").strip()
            for container in nodes(project, "properties")
            for node in container
        }
        declared = plugins(project, ["plugins"])
        managed = plugins(project, ["pluginManagement", "plugins"])
        artifacts: dict[ElementTree.Element, str] = {}
        for plugin in declared + managed:
            name = value(plugin, "artifactId", properties)
            if name:
                artifacts[plugin] = name
        static = sorted({artifacts[plugin] for plugin in declared if artifacts.get(plugin) in JAVA_ANALYZERS})
        only_managed = sorted(
            {artifacts[plugin] for plugin in managed if artifacts.get(plugin) in JAVA_ANALYZERS} - set(static)
        )
        found_text = ("声明了 " + listing(static)) if static else "未发现 Checkstyle 或等效插件"
        found_text += f"；仅在 pluginManagement 中声明：{listing(only_managed)}" if only_managed else ""
        draft.note("JAVA-001", subject, subject, "构建中声明的静态检查插件", found_text)
        for plugin in declared:
            if artifacts.get(plugin) != "maven-checkstyle-plugin":
                continue
            for execution in nodes(plugin, "executions", "execution"):
                goals = "、".join((goal.text or "").strip() for goal in nodes(execution, "goals", "goal"))
                phase = value(execution, "phase", properties) or "默认"
                bound = f"执行 {value(execution, 'id', properties) or 'default'}：阶段 {phase}，目标 {goals or '无'}"
                draft.note("JAVA-001", subject, subject, "Checkstyle 的执行绑定", bound)
            keys = ("includeTestSourceDirectory", "failOnViolation", "maxAllowedViolations", "violationSeverity")
            policy = "；".join(
                f"{key}={item}" for key in keys if (item := setting(plugin, key, properties)) is not None
            )
            draft.note("JAVA-001", subject, subject, "Checkstyle 的覆盖与失败策略", policy or "未设置，使用插件默认值")
            location = setting(plugin, "configLocation", properties)
            if location:
                relative = re.sub(r"\$\{(?:project\.)?basedir\}", str(manifest.parent), location)
                if PurePosixPath(relative).is_absolute():
                    state = "绝对路径，换一台机器可能失效"
                else:
                    state = "存在" if (repo / relative).is_file() else "未找到"
                draft.note("JAVA-001", subject, subject, "Checkstyle 规则文件", f"{relative}：{state}")
            for dependency in nodes(plugin, "dependencies", "dependency"):
                if value(dependency, "artifactId", properties) == "checkstyle":
                    engine = value(dependency, "version", properties) or "由插件默认决定"
                    draft.note(
                        "JAVA-001", subject, subject, "Checkstyle 引擎版本", f"插件依赖 checkstyle 的版本：{engine}"
                    )


def web_gates(repo: Path, files: list[PurePosixPath], found: Manifests, draft: Draft) -> None:
    siblings: dict[PurePosixPath, list[str]] = {}
    for path in files:
        siblings.setdefault(path.parent, []).append(path.name)
    for manifest in found.get("npm", [])[:5]:
        data = load(repo / manifest)
        present = [name for name in WEB_SCRIPTS if name in data.get("scripts", {})]
        draft.note(
            "WEB-001",
            str(manifest),
            str(manifest),
            "lint、格式、类型、测试和构建入口",
            "脚本：" + ("、".join(present) or "没有定义 lint、format:check、typecheck、test 或 build"),
        )
        configs = sorted(name for name in siblings.get(manifest.parent, []) if WEB_CONFIGS.match(name))
        strict = [
            name
            for name in configs
            if name.startswith("tsconfig") and re.search(r'"strict"\s*:\s*true', text(repo / manifest.parent / name))
        ]
        draft.note(
            "WEB-001",
            str(manifest),
            str(manifest),
            "lint、格式和类型检查的配置",
            ("配置文件：" + listing(configs) if configs else "未找到 ESLint、Prettier、Biome 或 tsconfig 文件")
            + ("；tsconfig 开启 strict" if strict else ""),
        )


def configuration(repo: Path, files: list[PurePosixPath], draft: Draft) -> None:
    named = re.compile(r"application(?:-([\w-]+))?\.(?:properties|ya?ml)")
    for path in [p for p in files if named.fullmatch(p.name)][:10]:
        match = named.fullmatch(path.name)
        profile = match.group(1) if match and match.group(1) else "default"
        required = sorted(set(re.findall(r"\$\{([A-Za-z_][\w.-]*)\}", text(repo / path))))
        draft.note(
            "CFG-001",
            profile,
            str(path),
            "启用该 profile 所需的变量",
            "无默认值的占位符：" + ("、".join(required) if required else "无"),
        )
    examples = [path for path in files if path.name == ".env.example"]
    ignored = [
        f"{path}：{line.strip()}"
        for path in files
        if path.name == ".gitignore"
        for line in text(repo / path).splitlines()
        if ".env" in line and not line.strip().startswith("#") and "example" not in line
    ]
    draft.note(
        "CFG-001",
        "配置模板",
        ".gitignore",
        "真实配置被忽略，示例模板存在",
        f"忽略规则：{listing(ignored, 4) or '没有针对 .env 的规则'}；示例文件：{listing(examples, 4) or '未找到'}",
    )


def migrations(repo: Path, files: list[PurePosixPath], draft: Draft) -> None:
    groups: dict[str, list[PurePosixPath]] = {}
    for path in files:
        if FLYWAY.match(path.name) or MIGRATION_DIRS.search(str(path.parent)):
            groups.setdefault(str(path.parent), []).append(path)
    for directory, paths in sorted(groups.items())[:10]:
        paths.sort()
        versions = [match.group(1).replace("_", ".") for match in map(FLYWAY.match, map(str, paths)) if match]
        duplicates = sorted({version for version in versions if versions.count(version) > 1})
        draft.note(
            "DATA-001",
            directory,
            directory,
            "迁移脚本及其版本",
            f"{len(paths)} 个文件：{paths[0].name} 至 {paths[-1].name}"
            + (f"；重复版本：{'、'.join(duplicates)}" if duplicates else ""),
        )
    tests = [
        path
        for path in files
        if re.search(r"(?i)test", path.name)
        and path.suffix in {".java", ".kt", ".py", ".ts", ".js", ".mjs", ".go", ".rs"}
    ]
    backed = [
        path
        for path in tests[:2000]
        if re.search(r"Testcontainers|Flyway|testcontainers|alembic|initdb|pg_ctl", text(repo / path))
    ]
    if groups:
        draft.note(
            "DATA-001",
            "迁移验证",
            "tests",
            "有测试在真实数据库上执行迁移",
            "引用 Testcontainers、Flyway 或临时数据库实例的测试：" + (listing(backed, 8) or "未找到"),
        )


def packaging(repo: Path, files: list[PurePosixPath], found: Manifests, draft: Draft) -> None:
    if "npm" not in found or not found.keys() & {"maven", "gradle"}:
        return
    bundles = [
        f"{manifest}：{plugin}"
        for kind in ("maven", "gradle")
        for manifest in found.get(kind, [])[:10]
        for plugin in ("frontend-maven-plugin", "exec-maven-plugin", "node-gradle-plugin")
        if plugin in text(repo / manifest) and re.search(r"vite|npm|npx|node", text(repo / manifest))
    ]
    static = sorted(
        {
            str(path.parent)
            for path in files
            if set(path.parts) & {"static", "public"} and path.suffix in {".html", ".js", ".css"}
        }
    )
    draft.note(
        "ART-001",
        "前端资源打包",
        ".",
        "前端产物随最终制品一起构建",
        f"后端构建中调用前端构建的插件：{listing(bundles) or '未发现'}；"
        f"仓库内的静态资源目录：{listing(static) or '未发现'}",
    )


def contracts(repo: Path, files: list[PurePosixPath], found: Manifests, draft: Draft) -> None:
    specs = [path for path in files if re.search(r"(?:^|/)(?:openapi|swagger)[\w.-]*\.(?:json|ya?ml)$", str(path))]
    tools = sorted(
        {tool for kind, manifests in found.items() for tool in matched(kind, manifests, repo, CONTRACT_TOOLS)}
    )
    for path in specs[:10]:
        body = text(repo / path)
        operations = re.findall(r'"operationId"\s*:\s*"([^"]+)"', body) or re.findall(
            r"^\s*operationId:\s*([\w.-]+)", body, re.M
        )
        draft.note(
            "API-001",
            str(path),
            str(path),
            "契约文件与操作",
            f"声明了 {len(operations)} 个 operationId" + ("：" + listing(operations, 8) if operations else ""),
        )
    if specs:
        draft.note(
            "API-001",
            str(specs[0]),
            "构建清单",
            "契约校验或生成工具",
            "构建清单或脚本中出现的工具：" + (listing(tools) or "未发现"),
        )


def identity(repo: Path, files: list[PurePosixPath], found: Manifests, draft: Draft) -> None:
    libraries = sorted(
        {name for kind, manifests in found.items() for name in matched(kind, manifests, repo, AUTH_LIBRARIES)}
    )
    tests = [
        path
        for path in files
        if re.search(r"(?i)test", path.name)
        and path.suffix in {".java", ".kt", ".py", ".ts", ".js", ".mjs", ".go", ".rs"}
        and AUTH_TESTS.search(text(repo / path))
    ]
    if libraries or tests:
        draft.note(
            "AUTH-001",
            "服务端授权",
            "构建清单与测试",
            "身份相关的依赖和授权测试",
            f"身份相关依赖：{listing(libraries, 8) or '未发现'}；"
            f"涉及身份或 401、403 的测试：{listing(tests, 8) or '未发现'}",
        )


def collect(repo: Path, scope: str) -> dict[str, Any]:
    files = walk(repo)
    found = ecosystems(files)
    draft = Draft()
    dependencies(repo, found, draft)
    workflows(repo, files, draft)
    java_gates(repo, found, draft)
    web_gates(repo, files, found, draft)
    configuration(repo, files, draft)
    migrations(repo, files, draft)
    packaging(repo, files, found, draft)
    contracts(repo, files, found, draft)
    identity(repo, files, found, draft)
    return draft.report(repo, scope)


def write_stdout(text: str) -> None:
    """Write UTF-8 even when the console uses another code page, such as on Windows."""
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="repository to read; nothing in it is executed")
    parser.add_argument("--scope", default="全仓库静态采集", help="audit scope recorded in the draft")
    parser.add_argument("--out", type=Path, help="write the draft here instead of standard output")
    options = parser.parse_args()
    repo = options.repo.resolve()
    if not repo.is_dir():
        parser.error("Repository must be a directory")
    draft = json.dumps(collect(repo, options.scope), ensure_ascii=False, indent=2) + "\n"
    if options.out:
        options.out.write_text(draft, encoding="utf-8")
        print(f"Wrote a draft with unverified checks for {repo.name}.")
    else:
        write_stdout(draft)


if __name__ == "__main__":
    main()
