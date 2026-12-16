# 参与贡献

本仓库是一个技能加它的开发设施。动手前请先读 [README](README.md) 的「仓库布局」和「开发」两节。

## 本地验证

提交前让下面四项都通过，它们和 CI 相同：

1. 单元测试（命令见 README）。
2. `ruff check` 和 `ruff format --check`。版本以 CI 工作流里的 `RUFF_VERSION` 为准，本地用 `uvx ruff@<版本>`。
3. `python3 skills/stack-kit/scripts/package_skill.py`。
4. 改动了样板或工作流时，README「开发」一节里的完整验证。

## 约定

- 随技能分发的文件要同时满足三条：列进公共文件清单，只含通用规则和合成内容，Markdown 引用只指向清单内的文件。
- 不提交任何能关联到真实项目、使用者或机器的内容。拿不准时用合成内容代替。
- 新的规则号先在规则表里定义最低通过证据，再在别处引用；规则号一经发布长期保留。
- 用语以 `skills/stack-kit/CONTEXT.md` 为准。
- 面向使用者的文档用中文书写。
