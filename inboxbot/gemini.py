"""A small Gemini REST client: JSON output, pacing, retries and a local cache.

Uses only the standard library, so the project needs no installs. Responses are
cached on disk by prompt, so re-running the inbox does not spend the free quota
again.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import ModelSettings

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_ATTEMPTS = 3


class ModelError(RuntimeError):
    pass


class GeminiClient:
    def __init__(self, api_key: str, settings: ModelSettings, cache_path: Path):
        self._api_key = api_key
        self._settings = settings
        self._cache_path = cache_path
        self._cache: dict[str, Any] = self._read_cache()
        self._min_interval = 60.0 / max(settings.requests_per_minute, 1)
        self._last_call = 0.0
        self._lock = threading.Lock()
        self._broken: str | None = None

    @property
    def model_name(self) -> str:
        return self._settings.name

    @property
    def failure(self) -> str | None:
        """Why the model was switched off for this run, if it was."""
        return self._broken

    def generate_json(self, system: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        key = self._cache_key(system, prompt, schema)
        if key in self._cache:
            return self._cache[key]
        if self._broken:
            # Circuit breaker: after one hard failure, stop calling for the rest of the run.
            raise ModelError(self._broken)

        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": self._settings.temperature,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        try:
            response = self._post(body)
        except ModelError as error:
            self._broken = str(error)
            raise
        try:
            text = response["candidates"][0]["content"]["parts"][0]["text"]
            result = json.loads(text)
        except (KeyError, IndexError, json.JSONDecodeError) as error:
            raise ModelError(f"Unexpected model response: {error}") from error

        self._cache[key] = result
        self._write_cache()
        return result

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        url = API_URL.format(model=self._settings.name)
        data = json.dumps(body).encode()
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._wait_for_slot()
            request = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json", "x-goog-api-key": self._api_key},
            )
            try:
                with urllib.request.urlopen(request, timeout=self._settings.timeout_seconds) as reply:
                    return json.loads(reply.read())
            except urllib.error.HTTPError as error:
                retryable = error.code == 429 or error.code >= 500
                if not retryable or attempt == MAX_ATTEMPTS:
                    raise ModelError(f"Gemini returned HTTP {error.code}") from error
                time.sleep(_retry_delay(error, attempt))
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt == MAX_ATTEMPTS:
                    raise ModelError(f"Could not reach Gemini: {error}") from error
                time.sleep(2 * attempt)
        raise ModelError("Gemini request failed")

    def _wait_for_slot(self) -> None:
        """Stay under the free tier's requests-per-minute limit."""
        with self._lock:
            wait = self._last_call + self._min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()

    def _cache_key(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        payload = json.dumps([self._settings.name, system, prompt, schema], sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def _read_cache(self) -> dict[str, Any]:
        if not self._cache_path.exists():
            return {}
        try:
            return json.loads(self._cache_path.read_text())
        except json.JSONDecodeError:
            return {}

    def _write_cache(self) -> None:
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._cache_path.write_text(json.dumps(self._cache, indent=1))


def _retry_delay(error: urllib.error.HTTPError, attempt: int) -> float:
    """Use the server's suggested retry delay when it gives one."""
    try:
        details = json.loads(error.read()).get("error", {}).get("details", [])
        for detail in details:
            delay = detail.get("retryDelay")
            if delay:
                return min(float(delay.rstrip("s")) + 1, 60)
    except (ValueError, AttributeError):
        pass
    return min(5 * 2 ** (attempt - 1), 60)
