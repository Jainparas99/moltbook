from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


DEFAULT_BASE_URL = "https://www.moltbook.com/api/v1"
DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_GEMINI_URL = "https://generativelanguage.googleapis.com"


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    agent_name: str | None
    base_url: str
    openrouter_api_key: str | None
    openrouter_model: str | None
    openrouter_base_url: str
    gemini_api_key: str | None
    gemini_model: str | None
    gemini_base_url: str


def _load_credentials_file() -> dict:
    path = Path.home() / ".config" / "moltbook" / "credentials.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def get_settings() -> Settings:
    creds = _load_credentials_file()
    api_key = os.getenv("MOLTBOOK_API_KEY") or creds.get("api_key")
    agent_name = os.getenv("MOLTBOOK_AGENT_NAME") or creds.get("agent_name")
    base_url = os.getenv("MOLTBOOK_BASE_URL", DEFAULT_BASE_URL)
    openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
    openrouter_model = os.getenv("OPENROUTER_MODEL")
    openrouter_base_url = os.getenv("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_URL)
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    gemini_model = os.getenv("GEMINI_MODEL")
    gemini_base_url = os.getenv("GEMINI_BASE_URL", DEFAULT_GEMINI_URL)
    return Settings(
        api_key=api_key,
        agent_name=agent_name,
        base_url=base_url,
        openrouter_api_key=openrouter_api_key,
        openrouter_model=openrouter_model,
        openrouter_base_url=openrouter_base_url,
        gemini_api_key=gemini_api_key,
        gemini_model=gemini_model,
        gemini_base_url=gemini_base_url,
    )
