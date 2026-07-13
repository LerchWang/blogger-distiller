import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import refresh_video_urls
from scripts.utils.tikhub_client import TikHubClient


def _clear_tikhub_env(monkeypatch) -> None:
    monkeypatch.delenv("TIKHUB_API_KEY", raising=False)
    monkeypatch.delenv("TIKHUB_API_TOKEN", raising=False)


def test_client_ignores_legacy_config_token(tmp_path, monkeypatch) -> None:
    _clear_tikhub_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps({"tikhub_api_token": "legacy-file-key"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(TikHubClient, "CONFIG_FILE", str(config_file))

    assert TikHubClient._resolve_api_key() == ""


def test_client_prefers_new_environment_name(monkeypatch) -> None:
    monkeypatch.setenv("TIKHUB_API_KEY", "new-env-key")
    monkeypatch.setenv("TIKHUB_API_TOKEN", "legacy-env-key")
    assert TikHubClient._resolve_api_key() == "new-env-key"


def test_refresh_script_ignores_legacy_config_token(tmp_path, monkeypatch) -> None:
    _clear_tikhub_env(monkeypatch)
    config_file = tmp_path / "tikhub_config.json"
    config_file.write_text(
        json.dumps({"tikhub_api_token": "legacy-file-key"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(refresh_video_urls, "CONFIG_PATH", str(config_file))

    assert refresh_video_urls.load_token() == ""
