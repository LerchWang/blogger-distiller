import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import check_env


def _clear_token_env(monkeypatch) -> None:
    monkeypatch.delenv("TIKHUB_API_KEY", raising=False)
    monkeypatch.delenv("TIKHUB_API_TOKEN", raising=False)


def test_resolve_token_prefers_explicit_argument(monkeypatch) -> None:
    monkeypatch.setenv("TIKHUB_API_KEY", "env-key")
    monkeypatch.setenv("TIKHUB_API_TOKEN", "legacy-env-key")
    assert check_env._resolve_token("argument-key") == "argument-key"


def test_resolve_token_prefers_new_environment_name(monkeypatch) -> None:
    monkeypatch.setenv("TIKHUB_API_KEY", "env-key")
    monkeypatch.setenv("TIKHUB_API_TOKEN", "legacy-env-key")
    assert check_env._resolve_token("") == "env-key"


def test_resolve_token_supports_legacy_environment_name(monkeypatch) -> None:
    monkeypatch.delenv("TIKHUB_API_KEY", raising=False)
    monkeypatch.setenv("TIKHUB_API_TOKEN", "legacy-env-key")
    assert check_env._resolve_token("") == "legacy-env-key"


def test_config_file_token_is_ignored(tmp_path, monkeypatch) -> None:
    _clear_token_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps({"tikhub_api_token": "legacy-file-key"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_env, "CONFIG_FILE", str(config_file))
    assert check_env._resolve_token("") == ""


def test_explicit_token_is_not_persisted(tmp_path, monkeypatch) -> None:
    _clear_token_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    monkeypatch.setattr(check_env, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(check_env, "CONFIG_FILE", str(config_file))
    monkeypatch.setattr(check_env, "_validate_token", lambda token: token == "argument-key")

    check_env.check_tikhub_token("argument-key")

    assert not config_file.exists()


@pytest.mark.parametrize(
    "secret_key",
    [
        "tikhub_token",
        "tikhub_api_token",
        "groq_api_key",
        "openai_api_key",
        "custom_api_key",
    ],
)
def test_save_config_rejects_secret_keys(secret_key, tmp_path, monkeypatch) -> None:
    config_file = tmp_path / "tikhub_config.json"
    monkeypatch.setattr(check_env, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(check_env, "CONFIG_FILE", str(config_file))

    with pytest.raises(ValueError, match="must not be persisted"):
        check_env._save_config({secret_key: "fake-secret"})

    assert not config_file.exists()


def test_save_config_filters_existing_secret_keys(tmp_path, monkeypatch) -> None:
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps(
            {
                "tikhub_token": "older-legacy-token",
                "tikhub_api_token": "legacy-token",
                "groq_api_key": "legacy-groq-key",
                "openai_api_key": "legacy-openai-key",
                "custom_api_key": "legacy-custom-key",
                "whisper_model": "small",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_env, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(check_env, "CONFIG_FILE", str(config_file))

    check_env._save_config({"whisper_model": "base"})

    saved = json.loads(config_file.read_text(encoding="utf-8"))
    assert saved == {"whisper_model": "base"}
