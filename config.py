"""Application settings for KasaneSearch."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = Path(os.environ.get("KASANESEARCH_SETTINGS", BASE_DIR / "settings.json"))

DEFAULT_SETTINGS: dict[str, Any] = {
    "site_name": "KasaneSearch",
    "tagline": "The web at your fingertips!",
    "default_safesearch": "moderate",
    "default_prefix": "kasane teto",
    "results_per_page": 20,
    "cache_ttl_seconds": 300,
    "show_result_engine": True,
}

SAFESEARCH_VALUES = {"off", "moderate", "strict"}


def _clean_settings(raw: dict[str, Any]) -> dict[str, Any]:
    settings = dict(DEFAULT_SETTINGS)
    settings.update({key: value for key, value in raw.items() if key in DEFAULT_SETTINGS})

    settings["site_name"] = str(settings["site_name"])[:40] or DEFAULT_SETTINGS["site_name"]
    settings["tagline"] = str(settings["tagline"])[:100]
    settings["default_prefix"] = str(settings["default_prefix"])[:120]
    safe = str(settings["default_safesearch"]).lower()
    settings["default_safesearch"] = safe if safe in SAFESEARCH_VALUES else "moderate"

    try:
        count = int(settings["results_per_page"])
    except (TypeError, ValueError):
        count = DEFAULT_SETTINGS["results_per_page"]
    settings["results_per_page"] = max(5, min(count, 50))

    try:
        ttl = int(settings["cache_ttl_seconds"])
    except (TypeError, ValueError):
        ttl = DEFAULT_SETTINGS["cache_ttl_seconds"]
    settings["cache_ttl_seconds"] = max(0, min(ttl, 86400))
    settings["show_result_engine"] = bool(settings["show_result_engine"])
    return settings


def load_settings() -> dict[str, Any]:
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)
    try:
        with SETTINGS_FILE.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        if not isinstance(raw, dict):
            raise ValueError("Settings file must contain a JSON object")
        return _clean_settings(raw)
    except (OSError, json.JSONDecodeError, ValueError):
        return dict(DEFAULT_SETTINGS)


def save_settings(settings: dict[str, Any]) -> dict[str, Any]:
    cleaned = _clean_settings(settings)
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS_FILE.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(cleaned, handle, indent=4, ensure_ascii=False)
        handle.write("\n")
    temporary.replace(SETTINGS_FILE)
    return cleaned
