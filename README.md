# Stack Kit

An agent skill for building and auditing the engineering baseline of full-stack web apps. The skill lives in [`skills/stack-kit/`](skills/stack-kit/); everything else in this repository exists to develop, test and ship it. Skill documentation is in Chinese.

## English

Stack Kit helps coding agents create a verifiable engineering baseline for a full-stack application, or audit an existing project for gaps in dependencies, module boundaries, configuration, static gates, UI state, API contracts, auth, migrations, idempotent writes, CI, artifacts and recovery. It is a set of instructions, reference rules, templates and a report validator that the agent reads and applies with its own tools; it is not a background scanner.

- Install: `npx skills add leohou0430/stack-kit --skill stack-kit`
- Skill docs: [README](skills/stack-kit/README.md) · [SKILL.md](skills/stack-kit/SKILL.md) · [glossary](skills/stack-kit/CONTEXT.md)
- Runnable sample: Spring Boot 4, Maven, Vue 3, TypeScript and Vite, with static gates, CI, health and metadata checks, a browser smoke test, Flyway migration/repository/idempotent-write and synthetic-identity slices
- License: MIT

## 这是什么

Stack Kit 是面向编码代理的全栈工程技能：为前后端应用建立可验证的工程基线，或按规则号审计现有项目的工程缺口。它由指令、参考规则、模板和一个报告校验器组成，由代理读取后用自己的工具执行，不是安装后自动扫描的后台服务。用法见[技能说明](skills/stack-kit/README.md)。

## 仓库布局

| 路径 | 内容 |
|---|---|
| `skills/stack-kit/` | 技能本体；随技能分发的全部文件都在这里 |
| `evals/` | 评测用例、描述触发用例、自动 runner、基线对照和评分器，见[评测说明](evals/README.md) |
| `tests/` | 分发包、校验器、评分器和样板的测试 |
| `docs/adr/` | 架构决策记录 |
| `.claude-plugin/` | Claude Code 插件清单 |
| `.github/` | CI、发布工作流、OpenSSF Scorecard 和 Dependabot |
| `ruff.toml` | 仓库自身 Python 代码的 lint 和格式规则 |

技能放在子目录里，是为了让安装工具只分发技能本身：`npx skills add` 会复制技能所在的整个目录，而 `evals/`、`tests/` 和 CI 配置只属于开发。取舍见 [ADR 0001](docs/adr/0001-skill-in-subdirectory.md)。

## 开发

需要 Python 3（CI 使用 3.13）和 [uv](https://docs.astral.sh/uv/)。运行样板还需要 JDK 21 及以上、Node 24 或 26，以及 PostgreSQL 服务端工具。

```bash
# 单元测试：分发包、校验器和评分器
uv run --no-project --with-requirements skills/stack-kit/scripts/audit-requirements.txt python -m unittest discover -s tests -v

# 类型检查
uvx mypy

# lint 和格式检查
uvx ruff check .
uvx ruff format --check .

# 官方 Agent Skills 校验器和公共文件校验
uvx --from "git+https://github.com/agentskills/agentskills.git@83021e2be457a9b6679148719c1f6074f0ad975e#subdirectory=skills-ref" skills-ref validate skills/stack-kit
python3 skills/stack-kit/scripts/package_skill.py
```

改动样板后还要在解出的副本里运行完整样板验收：`sh scripts/verify.sh --all`（包含基础、PostgreSQL 和身份切片）。

完整验证与 CI 相同：把技能打成 ZIP，解包后在解出的副本里构建样板并运行烟测，确保验证的是分发内容而不是工作树。

```bash
python3 skills/stack-kit/scripts/package_skill.py dist/stack-kit.zip
unzip -q dist/stack-kit.zip -d dist
(cd dist/stack-kit/assets/java-vue && sh scripts/verify.sh --all)
python3 tests/inventory.py dist/stack-kit.zip > dist/inventory.json
PYTHONPATH=dist/stack-kit/assets/java-vue/scripts python3 tests/regression.py
```

新增随技能分发的文件时，同步更新 [公共文件清单](skills/stack-kit/scripts/public-files.txt)；测试会检查 `assets`、`references`、`rules`、`schemas`、`agents` 下的文件都已在清单里。

校验器的依赖用带哈希的锁文件固定。修改 `audit-requirements.in` 后重新生成并提交两个文件：

```bash
cd skills/stack-kit/scripts
uv pip compile --generate-hashes --universal --python-version 3.10 audit-requirements.in -o audit-requirements.txt
```

依赖更新由 Dependabot 提出，版本更新设有冷静期。工作流和样板依赖变更后，由 CI 在干净环境里重新验证；OpenSSF Scorecard 每周检查仓库自身的安全配置，结果上传到代码扫描。

## 分发与版本

- `npx skills add leohou0430/stack-kit --skill stack-kit` 只安装 `skills/stack-kit/`。
- Claude Code 可通过本仓库的插件清单安装：`/plugin install stack-kit --marketplace leohou0430/stack-kit`。
- ZIP 分发包按公共文件清单生成，内容与 `skills/stack-kit/` 相同。

版本写在 `skills/stack-kit/SKILL.md` 的 `metadata.version`，插件清单版本与它一致，变更记录见 [CHANGELOG.md](CHANGELOG.md)。发布时更新版本和变更记录并推送 `v<version>` 标签：`release.yml` 校验标签与 `metadata.version` 一致，重新运行校验和测试，生成 ZIP 与 `inventory.json`，附带构建来源证明并创建 GitHub Release。

## 许可证

本仓库内容采用 [MIT 许可证](LICENSE)。随包的 Maven Wrapper 文件使用 Apache-2.0，许可与声明位于 `skills/stack-kit/assets/java-vue/`。外部依赖遵循各自的许可证。
