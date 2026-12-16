"""Reference agent wrapper that runs evaluation prompts through Claude Code.

The runner provides the prompt on stdin and sets STACK_KIT_MODE, STACK_KIT_SKILL_DIR,
STACK_KIT_CASE_ID and STACK_KIT_WORKSPACE. With the skill enabled, SKILL.md is added to
the system prompt and the skill directory is readable; without it, skills and slash
commands are disabled. Command execution is disabled for both modes.
"""

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> None:
    mode = os.environ["STACK_KIT_MODE"]
    model = os.environ.get("EVAL_CLAUDE_MODEL", "sonnet")
    prompt = sys.stdin.read()
    command = [
        "claude",
        "-p",
        "--model",
        model,
        "--output-format",
        "stream-json",
        "--verbose",
        "--allowedTools",
        "Read,Edit,Write",
        "--disallowedTools",
        "Bash",
        "--permission-prompts",
        "none",
        "--no-session-persistence",
        "--max-budget-usd",
        "0.50",
    ]
    is_trigger = prompt.lstrip().startswith("技能描述：")
    if mode == "with-skill" and not is_trigger:
        default_skill = Path(__file__).resolve().parents[2] / "skills" / "stack-kit"
        skill_dir = Path(os.environ.get("STACK_KIT_SKILL_DIR") or default_skill)
        skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        command += [
            "--append-system-prompt",
            f"当前已加载 Stack Kit 技能，技能目录为 {skill_dir}。按该技能执行：\n\n{skill_text}",
            "--add-dir",
            str(skill_dir),
        ]
    else:
        command.append("--disable-slash-commands")
    completed = subprocess.run(command, input=prompt, text=True, capture_output=True, timeout=240, check=False)
    if completed.returncode != 0:
        sys.stderr.write(completed.stderr[-2000:])
        sys.exit(completed.returncode)
    final: str | None = None
    for line in completed.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            final = event.get("result")
    if final is None:
        sys.stderr.write("Claude Code returned no result event\n")
        sys.exit(1)
    print(final)


if __name__ == "__main__":
    main()
