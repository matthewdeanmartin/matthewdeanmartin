from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from github_is_my_cms.data_sources import (
    GitHubFetcher,
    PyPIDiscoveryFetcher,
    PyPIStatsFetcher,
)


class FakeResponse:
    def __init__(self, payload: Dict[str, Any], status: int = 200):
        self._payload = payload
        self.status = status

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def test_github_fetcher_uses_cache(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    fetcher = GitHubFetcher(cache_dir)
    payload = [{"name": "repo-one"}]

    fetcher.cache_file.write_text(json.dumps(payload), encoding="utf-8")

    assert fetcher.fetch_repos() == payload


def test_pypi_discovery_fetcher_uses_cache(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    fetcher = PyPIDiscoveryFetcher(cache_dir)
    payload = {"user": "tester", "packages": ["alpha", "bravo"]}

    fetcher.cache_file.write_text(json.dumps(payload), encoding="utf-8")

    assert fetcher.fetch_user_packages("tester") == ["alpha", "bravo"]


def test_pypi_stats_fetcher_parses_keywords_and_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fetcher = PyPIStatsFetcher()
    payload = {
        "info": {
            "version": "1.2.3",
            "summary": "Demo package",
            "home_page": "https://example.com",
            "project_urls": {"Source": "https://github.com/example/demo"},
            "keywords": "tag1, tag2",
        }
    }

    def fake_urlopen(request: Any) -> FakeResponse:
        return FakeResponse(payload)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    details = fetcher.fetch_details("demo")

    assert details["github_repo"] == "example/demo"
    assert details["tags"] == ["tag1", "tag2"]


def test_pypi_normalizes_existing_alias(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import tomllib
    from types import SimpleNamespace

    from github_is_my_cms.data_sources import DataUpdater

    (tmp_path / "data").mkdir()
    updater = DataUpdater(tmp_path)
    monkeypatch.setattr(updater, "config", SimpleNamespace(identity=SimpleNamespace(pypi_username="test")))
    updater.pypi_file.write_text(
        '[[packages]]\npackage_name = "demo_name"\ndownloads_monthly = 12\n', encoding="utf-8"
    )
    monkeypatch.setattr(updater.pypi_discovery, "fetch_user_packages", lambda user: ["demo-name"])
    monkeypatch.setattr(updater.pypi_details, "fetch_details", lambda name: {"version": "2"})
    updater.update_pypi_data()
    packages = tomllib.loads(updater.pypi_file.read_text(encoding="utf-8"))["packages"]
    assert packages == [{"package_name": "demo-name", "version": "2", "tags": []}]
