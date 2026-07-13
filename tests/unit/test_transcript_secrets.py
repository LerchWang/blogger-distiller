import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.utils import transcript


def _clear_transcript_env(monkeypatch) -> None:
    for key in (
        "TRANSCRIPT_PROVIDER",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "CUSTOM_TRANSCRIPT_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)


def test_legacy_config_api_key_is_ignored(tmp_path, monkeypatch) -> None:
    _clear_transcript_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps({"transcript_provider": "groq", "groq_api_key": "legacy-file-key"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(transcript, "CONFIG_FILE", str(config_file))

    assert transcript.get_transcript_provider() == "groq"
    assert transcript.is_transcript_available() is False


def test_groq_key_is_read_from_environment(tmp_path, monkeypatch) -> None:
    _clear_transcript_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps({"transcript_provider": "groq"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(transcript, "CONFIG_FILE", str(config_file))
    monkeypatch.setenv("GROQ_API_KEY", "env-key")

    assert transcript.is_transcript_available() is True


def test_environment_provider_overrides_non_secret_config(tmp_path, monkeypatch) -> None:
    _clear_transcript_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps({"transcript_provider": "local"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(transcript, "CONFIG_FILE", str(config_file))
    monkeypatch.setenv("TRANSCRIPT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")

    assert transcript.get_transcript_provider() == "openai"
    assert transcript.is_transcript_available() is True
