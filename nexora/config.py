"""Application settings and safe defaults."""
import json
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

DEFAULT_SETTINGS = {
    "host": "127.0.0.1",
    "port": 8765,
    "model": "qwen2.5:3b",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_timeout": 120,
    "log_file": str(DATA_DIR / "nexora.log"),
    "token_file": str(DATA_DIR / "access_token.txt"),
    "database_file": str(DATA_DIR / "nexora.db"),
    "max_message_chars": 8000,
}


def load_settings():
    """Load non-secret settings from data/settings.json and environment."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings_path = DATA_DIR / "settings.json"

    settings = DEFAULT_SETTINGS.copy()
    if settings_path.exists():
        try:
            stored = json.loads(settings_path.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                settings.update({key: value for key, value in stored.items()
                                 if key in DEFAULT_SETTINGS})
        except (OSError, json.JSONDecodeError):
            raise RuntimeError(
                f"Не удалось прочитать настройки: {settings_path}. "
                "Исправьте JSON или удалите файл для создания настроек по умолчанию."
            )

    settings["model"] = os.getenv("NEXORA_MODEL", str(settings["model"]))
    settings["ollama_url"] = os.getenv(
        "NEXORA_OLLAMA_URL", str(settings["ollama_url"])
    ).rstrip("/")
    settings["host"] = "127.0.0.1"  # Never expose the development server to the network.
    settings["port"] = int(os.getenv("NEXORA_PORT", settings["port"]))
    settings["ollama_timeout"] = int(settings["ollama_timeout"])
    settings["max_message_chars"] = int(settings["max_message_chars"])

    if not settings["model"]:
        raise ValueError("Название модели NEXORA_MODEL не может быть пустым.")
    if not 1 <= settings["port"] <= 65535:
        raise ValueError("Порт должен находиться в диапазоне 1–65535.")
    if settings["ollama_timeout"] < 1:
        raise ValueError("Тайм-аут Ollama должен быть положительным.")

    settings["token_file"] = str(settings["token_file"])
    settings["log_file"] = str(settings["log_file"])
    settings["database_file"] = str(settings["database_file"])

    return settings
