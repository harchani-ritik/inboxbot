"""Settings from config/settings.json and secrets from .env."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"
POLICIES_PATH = ROOT / "config" / "policies.json"
ENV_PATH = ROOT / ".env"


@dataclass(frozen=True)
class ModelSettings:
    provider: str
    name: str
    temperature: float
    timeout_seconds: float
    requests_per_minute: int


@dataclass(frozen=True)
class Settings:
    use_model: bool
    model: ModelSettings
    inbox_path: Path
    output_dir: Path
    host: str
    port: int
    reply_signature: str
    gemini_api_key: str | None

    @property
    def model_enabled(self) -> bool:
        """The model is used only when it is switched on and a key is present."""
        return self.use_model and bool(self.gemini_api_key)


def load_env(path: Path = ENV_PATH) -> None:
    """Read KEY=VALUE lines into the environment. Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_settings(path: Path = SETTINGS_PATH) -> Settings:
    load_env()
    raw = json.loads(path.read_text())
    model = raw["model"]
    return Settings(
        use_model=bool(raw.get("use_model", False)),
        model=ModelSettings(
            provider=model["provider"],
            name=model["name"],
            temperature=float(model.get("temperature", 0.2)),
            timeout_seconds=float(model.get("timeout_seconds", 30)),
            requests_per_minute=int(model.get("requests_per_minute", 8)),
        ),
        inbox_path=ROOT / raw["inbox_path"],
        output_dir=ROOT / raw["output_dir"],
        host=raw["server"]["host"],
        port=int(raw["server"]["port"]),
        reply_signature=raw["reply_signature"],
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
    )
