from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    default_lat: float = float(os.getenv("DEFAULT_LAT", "-0.3031"))
    default_lon: float = float(os.getenv("DEFAULT_LON", "36.0800"))
    default_location: str = os.getenv("DEFAULT_LOCATION", "Nakuru, Kenya")
    default_currency: str = os.getenv("DEFAULT_CURRENCY", "KES")
    db_path: Path = Path(os.getenv("DB_PATH", str(BASE_DIR / "data" / "farmer_inventory.db")))
    http_timeout_seconds: float = float(os.getenv("HTTP_TIMEOUT_SECONDS", "8"))
    llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
    llm_provider: str = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").strip()


settings = Settings()
