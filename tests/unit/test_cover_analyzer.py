import ast
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "utils" / "cover_analyzer.py"


def test_cover_analyzer_source_is_valid_python() -> None:
    source = MODULE_PATH.read_text(encoding="utf-8")
    try:
        ast.parse(source, filename=str(MODULE_PATH))
    except SyntaxError as exc:
        raise AssertionError(f"cover analyzer must parse: {exc}") from exc


import json


def test_prompt_keeps_quoted_hook_examples(tmp_path, monkeypatch) -> None:
    monkeypatch.syspath_prepend(str(MODULE_PATH.parents[2]))
    from scripts.utils.cover_analyzer import CoverAnalyzer

    details_path = tmp_path / "details.json"
    details_path.write_text(
        json.dumps(
            [
                {
                    "note": {
                        "title": "示例标题",
                        "imageList": [{"urlDefault": "https://example.invalid/cover.jpg"}],
                        "interactInfo": {"likedCount": "42"},
                    }
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    prompt = CoverAnalyzer(platform="xhs").generate_analysis_prompt(str(details_path))

    assert '"3招" "48h" "1小时搞定"' in prompt
    assert '"允许自己\'烂\'一下" "我又有新书房了"' in prompt
    assert "![封面1](https://example.invalid/cover.jpg)" in prompt
