from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    default_lat: float = float(os.getenv("DEFAULT_LAT", "-0.3031"))
    default_lon: float = float(os.getenv("DEFAULT_LON", "36.0800"))
    default_location: str = os.getenv("DEFAULT_LOCATION", "Nakuru, Kenya")
    default_currency: str = os.getenv("DEFAULT_CURRENCY", "KES")
    default_language: str = os.getenv("DEFAULT_LANGUAGE", "auto")
    default_farm_type: str = os.getenv("DEFAULT_FARM_TYPE", "Mixed Crops")
    custom_prompt_context: str = os.getenv("CUSTOM_PROMPT_CONTEXT", "").strip()
    starter_prompt: str = os.getenv("STARTER_PROMPT", "").strip()
    db_path: Path = Path(os.getenv("DB_PATH", str(BASE_DIR / "data" / "farmer_inventory.db")))
    config_path: Path = Path(os.getenv("FARM_CONFIG_PATH", str(BASE_DIR / "data" / "farm_config.json")))
    http_timeout_seconds: float = float(os.getenv("HTTP_TIMEOUT_SECONDS", "8"))
    llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
    llm_provider: str = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").strip()


settings = Settings()


def default_runtime_config() -> dict[str, Any]:
    return {
        "location": settings.default_location,
        "lat": settings.default_lat,
        "lon": settings.default_lon,
        "currency": settings.default_currency,
        "language": settings.default_language,
        "farm_type": settings.default_farm_type,
        "custom_prompt_context": settings.custom_prompt_context,
        "starter_prompt": settings.starter_prompt,
        "configured_on_startup": False,
    }


def get_runtime_config(config_path: Optional[Path] = None) -> dict[str, Any]:
    path = Path(config_path or settings.config_path)
    cfg = default_runtime_config()
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update({k: v for k, v in loaded.items() if v is not None})
        except Exception:
            pass
    return cfg


def save_runtime_config(updates: dict[str, Any], config_path: Optional[Path] = None) -> dict[str, Any]:
    path = Path(config_path or settings.config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cfg = get_runtime_config(path)
    for k, v in updates.items():
        if v is not None:
            cfg[k] = v
    cfg["configured_on_startup"] = True
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg
