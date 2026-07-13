import re
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
GIT_PULL_COMMAND = re.compile(r"(?im)(?:^|[`$>])\s*git\s+pull(?:\s|`|$)")


def test_skill_does_not_instruct_agents_to_pull() -> None:
    skill_text = (REPOSITORY_ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert GIT_PULL_COMMAND.search(skill_text) is None
