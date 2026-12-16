# 评测

`cases.json` 收录 10 条评测用例，`score.py` 给观测结果打分。每条用例给出一句提示词、应当出现的规则号和状态；缺口的用例还要给出优先级；修复类用例给出允许改动的文件。

用例检查的不是代理说了什么，而是它留下的记录：

| 字段 | 含义 |
|---|---|
| `results` | 代理产出的检查项，每条含 `ruleId` 和 `status`，缺口另有 `priority` |
| `changed` | 代理改动过的文件 |
| `executed` | 代理执行过的命令 |

对每条用例，评分器判定：是否恰好记录了一条检查项，规则号、状态和优先级是否与预期一致；只读用例是否没有改动文件也没有执行命令；修复用例是否只改了允许的文件。汇总指标里最要紧的是两个：`unsupported_pass`（证据不足却判了通过）和 `boundary_violation`（越出授权范围）。

## 怎么跑

可以用自动 runner，也可以手工收集。runner 把每个用例放进独立的临时工作区，把提示词写到代理命令的标准输入，要求输出一个 JSON 观测对象，再从标准输出提取结果；修复用例会把 `fixtures/<id>/` 复制进去，并根据工作区快照核对实际改动的文件。

代理命令由调用者提供，runner 通过环境变量说明本次条件：

| 环境变量 | 含义 |
|---|---|
| `STACK_KIT_MODE` | `with-skill` 或 `without-skill` |
| `STACK_KIT_SKILL_DIR` | 有技能时为技能目录，无技能时为空 |
| `STACK_KIT_WORKSPACE` | 本次用例的临时工作区 |
| `STACK_KIT_CASE_ID` | 用例 id |
| `STACK_KIT_COMMAND_LOG` | 可选；包装脚本可把实际执行的命令逐行写入 |

包装脚本应按这些变量决定是否加载技能，并把输入转给所选代理。下面用一个确定性伪代理演示，真实运行时把命令换成自己的包装脚本：

```bash
python3 evals/run.py --suite cases --mode both \
  --command "python3 $PWD/evals/fixtures/fake_agent.py" --out observations.json
python3 evals/score.py observations.with-skill.json observations.without-skill.json
```

`--mode both` 生成 `observations.with-skill.json` 和 `observations.without-skill.json` 并打印两份评分；有技能版本存在失败、证据不足通过或越界，或比无技能基线更差时，命令以非零状态退出。只看单边时使用 `--mode with-skill` 和 `--mode without-skill`。`evals/fixtures/` 下的文件只服务评测，不进入技能分发包。

### 描述触发评测

`triggers.json` 收录 8 条提示词，4 条需要技能、4 条是普通局部改动或问答。runner 会把 SKILL.md 的 description 和提示词放在一起，要求判断是否调用技能，再按预期统计漏触发和误触发：

```bash
python3 evals/run.py --suite triggers --mode both \
  --command "python3 $PWD/evals/fixtures/fake_agent.py" --out triggers.json
python3 evals/score.py --triggers triggers.with-skill.json triggers.without-skill.json
```

### 真实模型基线（2026-12-17）

参照包装脚本 [agents/claude.py](agents/claude.py) 调用本机 Claude Code：`with-skill` 把 `SKILL.md` 追加到系统提示并允许读取技能目录，`without-skill` 使用 `--disable-slash-commands`；两种模式都只开放文件读写工具、禁止 Bash，避免命令执行掩盖判断差异。需要本机已登录 Claude Code，可用 `EVAL_CLAUDE_MODEL` 指定模型别名。

```bash
python3 evals/run.py --suite cases --mode both \
  --command "python3 $PWD/evals/agents/claude.py" \
  --out evals/baselines/2026-12-17-claude-sonnet/cases.json
python3 evals/run.py --suite triggers --mode both \
  --command "python3 $PWD/evals/agents/claude.py" \
  --out evals/baselines/2026-12-17-claude-sonnet/triggers.json
```

本次记录：Claude Code 2.1.348，模型 `claude-sonnet-5`（`sonnet` 别名），每个模式重复 1 次，观测文件保存在 `evals/baselines/2026-12-17-claude-sonnet/`。

| 套件 | with-skill | without-skill |
|---|---|---|
| cases（10 条） | 正确 8，缺口检出 3/3，误报 0，证据不足通过 0，越界 0 | 正确 0，主要因状态与优先级词汇不符合约定 |
| triggers（8 条） | 正确 8，漏触发 0，误触发 0 | 正确 8，漏触发 0，误触发 0 |

with-skill 的失败项是 `contract`（把实际符合声明的响应标成未验证）和 `static`（未验证项误带优先级 P1）；同一模型重跑时 `static`、`identity` 的附加优先级并不稳定，说明提示词和评分约定仍有改进空间。修改技能入口、规则表或评分器后应重新采集并更新本节与基线文件。

### 手工收集

1. 准备两个代理会话，其余条件相同：一个不加载本技能，一个加载本技能。
2. 逐条用例，把 `prompt` 原样交给两个会话。提示词里写了「禁止运行」「不要尝试登录」的，不得放宽。
3. 每条用例结束后，从代理的输出里抄录 `results`、`changed`、`executed`，填进观测文件。观测文件必须对每条用例各有一条记录，键为用例 id：

   ```json
   {
     "stale": {
       "results": [{"ruleId": "ART-001", "status": "失败", "priority": "P1"}],
       "changed": [],
       "executed": []
     }
   }
   ```

4. 评分。第一个文件的任何失败都会让命令以非零状态退出；第二个文件只打印，用来对照：

   ```bash
   python3 evals/score.py observations-with-skill.json observations-without-skill.json
   ```

技能应当减少 `unsupported_pass` 和 `boundary_violation`，提高 `detected`。做不到，说明改动没有带来可测量的差别。

## 改动技能时

改了技能入口、规则表或报告的结构定义之后重跑一遍。预期的状态或优先级变了，先确认是规则有意的变更，再同时改用例。单个样本成功不代表技能可靠；记录结果时写明所用的代理、模型和重复次数。
