"""Tests af konfigurationen. Hver test får sin egen mappe og sine egne miljøvariabler."""

from pathlib import Path

import pytest

from langord.config import ConfigError, Settings, load_settings


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "langord.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_without_file_or_env(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "langord.toml", env={}) == Settings()


def test_values_from_file(tmp_path: Path) -> None:
    path = write(tmp_path, 'widths = [360, 1024]\ntimeout = 10\nout = "rapporter"\n')
    settings = load_settings(path, env={})
    assert settings.widths == [360, 1024]
    assert settings.timeout == 10
    assert settings.out == Path("rapporter")


def test_env_beats_file(tmp_path: Path) -> None:
    path = write(tmp_path, "timeout = 10\n")
    settings = load_settings(path, env={"LANGORD_TIMEOUT": "45"})
    assert settings.timeout == 45


def test_widths_from_env_are_comma_separated(tmp_path: Path) -> None:
    settings = load_settings(tmp_path / "langord.toml", env={"LANGORD_WIDTHS": "320, 768"})
    assert settings.widths == [320, 768]


def test_wrong_type_gives_danish_error(tmp_path: Path) -> None:
    path = write(tmp_path, 'timeout = "hurtigt"\n')
    with pytest.raises(ConfigError, match="'timeout' skal være et tal"):
        load_settings(path, env={})


def test_too_low_timeout_gives_danish_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="'timeout' skal være mindst 1$"):
        load_settings(tmp_path / "langord.toml", env={"LANGORD_TIMEOUT": "0"})


def test_unknown_key_gives_danish_error(tmp_path: Path) -> None:
    path = write(tmp_path, "bredde = 320\n")
    with pytest.raises(ConfigError, match="'bredde' er ikke en kendt indstilling"):
        load_settings(path, env={})


def test_broken_toml_gives_danish_error(tmp_path: Path) -> None:
    path = write(tmp_path, "widths = [320,\n")
    with pytest.raises(ConfigError, match="langord.toml kunne ikke læses"):
        load_settings(path, env={})
