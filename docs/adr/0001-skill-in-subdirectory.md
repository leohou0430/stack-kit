---
status: proposed
---

# 技能放在 skills/stack-kit/ 子目录

`npx skills add` 复制技能所在的整个目录，只排除 `.git`、`__pycache__` 等少数几项；仓库根只要有 `SKILL.md`，就只安装根目录这一个技能。所以「技能即仓库根」会把 `evals/`、`tests/` 和 CI 配置一起装到使用者的机器上，而按清单打包的 ZIP 不含这些。我们把技能放进 `skills/stack-kit/`，仓库根只留开发期内容。两条分发路径的内容因此一致，Claude Code 的插件清单也能指向同一个目录。代价是仓库内指向技能文件的路径多一层前缀；技能内部的相对路径不变。
