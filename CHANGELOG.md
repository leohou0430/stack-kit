# 变更记录

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循[语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

## [2.0.1] - 2026-12-17

### 新增

- 真实模型评测包装脚本 `evals/agents/claude.py` 和首份 Claude Sonnet 基线记录。
- 清单测试确保公共文件清单与技能目录内容一致。

### 变更

- 公共文件清单加入 `scripts/audit-requirements.in`，ZIP 分发包与 `npx skills add` 安装内容保持一致。
- 依赖更新：Maven Wrapper 3.3.4、build-helper-maven-plugin 3.9.0，GitHub Actions 升级到当前主版本并继续固定提交哈希。
- Dependabot 忽略与最低 Node 24 基线冲突的 `@types/node` 主版本和当前工具链不兼容的 TypeScript 主版本。

## [2.0.0] - 2026-12-16

### 新增

- 规则号与复验协议：规则表、审计报告的 JSON 结构定义和校验器。
- 评测用例、自动 runner、描述触发用例、with-skill/without-skill 基线对照和评分器，以及分发包与校验器的测试、样板的回归测试和 CI。
- 规则号 WEB-001（前端静态门禁）。
- 术语表 `CONTEXT.md`，随技能分发。
- 分发包的隐私扫描：命中本机路径、私钥或访问令牌时中止打包，只报告类别和位置。
- Dependabot 覆盖 pip 和样板的 npm、Maven、GitHub Actions，各类依赖更新设冷静期并分组。
- 仓库自身 Python 代码的 lint、格式检查和 mypy 类型检查；CI 运行官方 `skills-ref validate`。
- 静态采集脚本 `scripts/collect.py`：只读取文件，把仓库事实按规则号写成草稿报告，所有检查项留为未验证。
- 样板切片：`postgresql` 提供真实 JDBC 仓储、幂等写入、迁移校验和失败回滚、备份恢复演练；`identity` 提供合成 JWT、主体隔离和 ProblemDetail 拒绝路径；基础样板加入 ArchUnit 边界测试、Web 切片与上下文测试、健康检查、400 ProblemDetail 契约、构建信息和 CycloneDX SBOM、明文 HTTP Checkstyle 检查、可复现构建时间戳和制品元数据烟测。
- 标签触发的发布工作流、OpenSSF Scorecard 工作流和样板的 Dependabot 配置；工作流中的 Action 全部固定到提交哈希。
- 前端请求超时、由 OpenAPI 生成的类型与运行时 schema 校验、类型感知 ESLint、TypeScript 脚本类型检查、组件与错误路径测试、覆盖率阈值、窄屏与键盘浏览器验收。

### 变更

- 技能移到 `skills/stack-kit/`，仓库根只保留开发期内容；新增 Claude Code 插件清单。
- SKILL.md 补充 `license`、`compatibility` 和 `metadata.version`，措辞改为与代理无关。
- 三种模式统一为「创建」「检查」「修复」，检查是只读的。
- 审计报告的结构定义升到 1.1：新增模式、交付目标、已执行命令、未执行检查和实际变更；复验结论增加「回退」；报告按缺口、待验证项、通过排序并给出汇总。手写模板与渲染结果的栏目一致。
- 规则表链接到对应的规则章节，规则文档在开头列出各自的规则号。
- 校验器的依赖改为带哈希的锁文件；校验器输出改为显式 UTF-8；打包脚本跳过代码块内的标题并排除覆盖率目录。
- 样板文档改用随包的 Maven Wrapper（3.10.3）和统一入口 `scripts/verify.sh`；Java 门禁改在 `process-sources` 执行并覆盖切片源码根。
- 样板升级到 TypeScript 6.0.3、Vite 8.4.4、ESLint 10.17.0、Prettier 3.10.3；补全 OpenAPI 的 200/201/400 响应和 ProblemDetail 契约。
- 样板 CI 使用 Node 24 和 26 双版本矩阵，并增加定时依赖审计。

### 修复

- 修正仓库中 `contract.mjs` 等旧文件名引用，审计示例和测试与当前样板一致。
