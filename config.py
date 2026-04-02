import json
import os
from dotenv import load_dotenv

load_dotenv()

SETTINGS_FILE = "settings.json"


def _load_settings() -> dict:
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, "r") as f:
            return json.load(f)
    return {}


def _get(key: str, default: str = "") -> str:
    """Settings file takes priority, then .env, then default."""
    settings = _load_settings()
    return settings.get(key) or os.getenv(key, default)


def save_settings(data: dict):
    existing = _load_settings()
    existing.update(data)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(existing, f, indent=2)


def get_all() -> dict:
    return {
        "OPENAI_API_KEY": _get("OPENAI_API_KEY"),
        "OPENART_API_KEY": _get("OPENART_API_KEY"),
        "GOOGLE_SHEET_ID": _get("GOOGLE_SHEET_ID"),
        "GOOGLE_SHEET_NAME": _get("GOOGLE_SHEET_NAME", "Sheet1"),
        "GOOGLE_CREDENTIALS_PATH": _get("GOOGLE_CREDENTIALS_PATH", "credentials.json"),
        "IMAGE_SIZE": _get("IMAGE_SIZE", "1024x1024"),
        "IMAGES_PER_PROMPT": _get("IMAGES_PER_PROMPT", "1"),
        "OUTPUT_DIR": _get("OUTPUT_DIR", "output"),
        "GENERATOR": _get("GENERATOR", "both"),
    }


# Shortcut properties
OPENAI_API_KEY = property(lambda self: _get("OPENAI_API_KEY"))
OPENART_API_KEY = property(lambda self: _get("OPENART_API_KEY"))

# For backward compat with generators importing config.X directly
def __getattr__(name):
    mapping = {
        "OPENAI_API_KEY": "OPENAI_API_KEY",
        "OPENART_API_KEY": "OPENART_API_KEY",
        "GOOGLE_SHEET_ID": "GOOGLE_SHEET_ID",
        "GOOGLE_SHEET_NAME": ("GOOGLE_SHEET_NAME", "Sheet1"),
        "GOOGLE_CREDENTIALS_PATH": ("GOOGLE_CREDENTIALS_PATH", "credentials.json"),
        "IMAGE_SIZE": ("IMAGE_SIZE", "1024x1024"),
        "IMAGES_PER_PROMPT": "IMAGES_PER_PROMPT",
        "OUTPUT_DIR": ("OUTPUT_DIR", "output"),
        "GENERATOR": ("GENERATOR", "both"),
    }
    if name in mapping:
        val = mapping[name]
        if isinstance(val, tuple):
            result = _get(val[0], val[1])
        else:
            result = _get(val)
        if name == "IMAGES_PER_PROMPT":
            return int(result or "1")
        return result
    raise AttributeError(f"module 'config' has no attribute {name!r}")
