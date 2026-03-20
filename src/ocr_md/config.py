from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os

TASK_PROMPTS = {
    "text": "Text Recognition:",
    "table": "Table Recognition:",
    "figure": "Figure Recognition:",
}

PROFILE_LONG_EDGES = {
    "speed": 256,
    "balanced": 512,
    "quality": 1024,
}

PROFILE_JPEG_QUALITY = {
    "speed": 70,
    "balanced": 82,
    "quality": 90,
}


def _safe_positive_int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def default_parallel_workers() -> int:
    return _safe_positive_int(os.getenv("OLLAMA_NUM_PARALLEL"), 1)


@dataclass(slots=True)
class PipelineConfig:
    input_dir: Path
    output_dir: Path
    images_dir: Path
    progress_file: Path
    model: str
    task: str
    long_edge: int
    jpeg_quality: int
    parallel_workers: int
    request_timeout_seconds: int
    retries: int
    recursive: bool
    force: bool

    @property
    def task_prompt(self) -> str:
        return TASK_PROMPTS[self.task]
