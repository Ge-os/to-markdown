from __future__ import annotations

import base64
from pathlib import Path
import time

import requests

from .config import TASK_PROMPTS


class OllamaOCRClient:
    def __init__(
        self,
        model: str,
        task: str,
        timeout_seconds: int,
        retries: int,
        endpoint: str = "http://localhost:11434/api/generate",
    ) -> None:
        self.model = model
        self.task = task
        self.timeout_seconds = timeout_seconds
        self.retries = retries
        self.endpoint = endpoint

    def recognize_image(self, image_path: Path) -> str:
        image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload = {
            "model": self.model,
            "prompt": self._prompt(),
            "stream": False,
            "images": [image_b64],
            "options": {
                "temperature": 0,
            },
        }

        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                response = requests.post(
                    self.endpoint,
                    json=payload,
                    timeout=self.timeout_seconds,
                )
                response.raise_for_status()
                parsed = response.json()
                recognized = parsed.get("response", "")
                return recognized.strip()
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                if attempt >= self.retries:
                    break
                time.sleep(min(2 ** attempt, 5))

        raise RuntimeError(
            f"Ollama OCR request failed for {image_path.name}: {last_error}"
        )

    def _prompt(self) -> str:
        task_prefix = TASK_PROMPTS[self.task]
        return (
            f"{task_prefix}\n"
            "Read this page and return the recognized content in markdown. "
            "Preserve reading order and include all visible text. "
            "Do not use code fences."
        )
