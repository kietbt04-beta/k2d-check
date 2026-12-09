# -*- coding: utf-8 -*-
"""Local config persistence for [K2D CHECK].

Config is stored strictly next to the running executable (or inside ma-nguon during dev),
never bundled inside the clean distribution zip.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .models import AppSettings

CONFIG_FILENAME = "config.json"


def get_app_dir() -> Path:
    """Return directory containing the running .exe or source entry point."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_config_path() -> Path:
    return get_app_dir() / CONFIG_FILENAME


def load_settings(config_path: Path | None = None) -> AppSettings:
    path = config_path or get_config_path()
    if not path.exists():
        return AppSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return AppSettings.from_dict(raw)
    except Exception:
        return AppSettings()


def save_settings(settings: AppSettings, config_path: Path | None = None) -> Path:
    path = config_path or get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(settings.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return path
