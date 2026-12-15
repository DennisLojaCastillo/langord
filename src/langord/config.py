"""Indstillinger fra langord.toml og miljøvariabler, tjekket med Pydantic."""

import os
import tomllib
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

CONFIG_FILE = Path("langord.toml")
ENV_PREFIX = "LANGORD_"

# Pydantics fejltyper oversat til dansk. Ukendte typer får Pydantics egen tekst.
DANISH_ERRORS = {
    "float_parsing": "skal være et tal",
    "float_type": "skal være et tal",
    "int_parsing": "skal være hele tal",
    "int_type": "skal være hele tal",
    "list_type": "skal være en liste, fx [320, 768]",
    "string_type": "skal være tekst",
    "extra_forbidden": "er ikke en kendt indstilling",
}


class ConfigError(Exception):
    """Konfigurationen er forkert. Beskeden er klar til at blive vist for brugeren."""


class Settings(BaseModel):
    """Alle indstillinger med deres standardværdier."""

    # En stavefejl i en nøgle skal give en fejl, ikke ignoreres i stilhed.
    model_config = ConfigDict(extra="forbid")

    widths: list[int] = [320, 375, 768]
    timeout: float = Field(default=30.0, ge=1)
    out: Path = Path("langord-rapport")


def load_settings(path: Path = CONFIG_FILE, env: Mapping[str, str] | None = None) -> Settings:
    """Læs filen, hvis den findes, og lad miljøvariabler overskrive dens værdier."""
    if env is None:
        env = os.environ

    data: dict[str, object] = {}
    if path.exists():
        try:
            with path.open("rb") as f:
                data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"{path} kunne ikke læses: {e}") from e

    if f"{ENV_PREFIX}WIDTHS" in env:
        data["widths"] = [w.strip() for w in env[f"{ENV_PREFIX}WIDTHS"].split(",")]
    if f"{ENV_PREFIX}TIMEOUT" in env:
        data["timeout"] = env[f"{ENV_PREFIX}TIMEOUT"]
    if f"{ENV_PREFIX}OUT" in env:
        data["out"] = env[f"{ENV_PREFIX}OUT"]

    try:
        return Settings.model_validate(data)
    except ValidationError as e:
        error = e.errors()[0]
        name = error["loc"][0]
        if error["type"] == "greater_than_equal":
            # Pydantic giver grænsen som 1.0 for et float-felt. Brugeren skal se "1".
            limit = str(error.get("ctx", {}).get("ge")).removesuffix(".0")
            reason = f"skal være mindst {limit}"
        else:
            reason = DANISH_ERRORS.get(error["type"], error["msg"])
        raise ConfigError(f"Indstillingen '{name}' {reason}") from e
