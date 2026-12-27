"""Tests for settings loading and validation."""

from __future__ import annotations

import dataclasses

import pytest

from truenas_mcp.settings import load_settings

BASE = {
    "TRUENAS_URL": "wss://nas.invalid/api/current",
    "TRUENAS_API_KEY": "1-secret",
}


def test_requires_url_and_key() -> None:
    with pytest.raises(RuntimeError, match="TRUENAS_URL is required"):
        load_settings({})
    with pytest.raises(RuntimeError, match="TRUENAS_API_KEY is required"):
        load_settings({"TRUENAS_URL": "wss://nas"})


def test_local_mode_needs_no_credentials() -> None:
    settings = load_settings({"TRUENAS_LOCAL": "true"})
    assert settings.local is True
    assert settings.url is None
    assert settings.api_key is None


def test_defaults() -> None:
    settings = load_settings(BASE)
    assert settings.url == "wss://nas.invalid/api/current"
    assert settings.username is None
    assert settings.verify_ssl is True
    assert settings.timeout == 30.0
    assert settings.max_rows == 1000
    assert settings.job_timeout == 300.0
    assert settings.read_only is True
    assert load_settings({**BASE, "TRUENAS_READ_ONLY": "false"}).read_only is False


def test_url_trailing_slash_is_stripped() -> None:
    settings = load_settings({**BASE, "TRUENAS_URL": "wss://nas/api/current/"})
    assert settings.url == "wss://nas/api/current"


@pytest.mark.parametrize("raw", ["1", "true", "TRUE", "yes", "on"])
def test_boolean_true(raw: str) -> None:
    assert load_settings({**BASE, "TRUENAS_READ_ONLY": raw}).read_only is True


@pytest.mark.parametrize("raw", ["0", "false", "FALSE", "no", "off"])
def test_boolean_false(raw: str) -> None:
    assert load_settings({**BASE, "TRUENAS_VERIFY_SSL": raw}).verify_ssl is False


def test_blank_boolean_uses_default() -> None:
    assert load_settings({**BASE, "TRUENAS_VERIFY_SSL": ""}).verify_ssl is True


def test_invalid_boolean() -> None:
    with pytest.raises(RuntimeError, match="Invalid boolean for TRUENAS_READ_ONLY"):
        load_settings({**BASE, "TRUENAS_READ_ONLY": "maybe"})


@pytest.mark.parametrize("raw", ["0", "-1", "abc", "inf", "-inf", "nan", "Infinity"])
def test_invalid_timeout(raw: str) -> None:
    with pytest.raises(RuntimeError, match="TRUENAS_TIMEOUT"):
        load_settings({**BASE, "TRUENAS_TIMEOUT": raw})


@pytest.mark.parametrize("raw", ["0", "-1", "abc", "inf", "-inf", "nan", "Infinity"])
def test_invalid_job_timeout(raw: str) -> None:
    with pytest.raises(RuntimeError, match="TRUENAS_JOB_TIMEOUT"):
        load_settings({**BASE, "TRUENAS_JOB_TIMEOUT": raw})


@pytest.mark.parametrize("raw", ["0", "-5", "abc"])
def test_invalid_max_rows(raw: str) -> None:
    with pytest.raises(RuntimeError, match="TRUENAS_MAX_ROWS"):
        load_settings({**BASE, "TRUENAS_MAX_ROWS": raw})


def test_settings_are_frozen() -> None:
    settings = load_settings(BASE)
    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.url = "wss://other"  # type: ignore[misc]


def test_api_key_is_not_in_repr() -> None:
    settings = load_settings({**BASE, "TRUENAS_API_KEY": "super-secret-key"})
    assert "super-secret-key" not in repr(settings)
    assert "api_key" not in repr(settings)
