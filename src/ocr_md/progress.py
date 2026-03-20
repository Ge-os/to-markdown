from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import threading
from typing import Any


def source_signature(file_path: Path) -> dict[str, int]:
    stat = file_path.stat()
    return {
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
    }


class ProgressStore:
    def __init__(self, progress_path: Path) -> None:
        self.path = progress_path
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {"version": 1, "files": {}}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return

        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            corrupt_path = self.path.with_suffix(self.path.suffix + ".corrupt")
            shutil.copy2(self.path, corrupt_path)
            return

        files = loaded.get("files") if isinstance(loaded, dict) else None
        if not isinstance(files, dict):
            return

        self._data = {
            "version": 1,
            "files": files,
        }

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _save_unlocked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_name(self.path.name + ".tmp")
        payload = json.dumps(self._data, ensure_ascii=True, indent=2, sort_keys=True)
        temp_path.write_text(payload, encoding="utf-8")
        temp_path.replace(self.path)

    def is_done(self, file_key: str, signature: dict[str, int]) -> bool:
        with self._lock:
            entry = self._data["files"].get(file_key)
            if not entry:
                return False
            if entry.get("source_signature") != signature:
                return False
            return entry.get("status") == "done"

    def start_file(
        self,
        file_key: str,
        signature: dict[str, int],
        output_path: str,
        mode: str,
        total_pages: int | None = None,
    ) -> None:
        with self._lock:
            existing = self._data["files"].get(file_key)
            if not existing or existing.get("source_signature") != signature:
                existing = {
                    "source_signature": signature,
                    "status": "pending",
                    "mode": mode,
                    "output_path": output_path,
                    "text": "",
                    "pages": {},
                    "total_pages": 0,
                    "error": "",
                    "updated_at": self._now(),
                }
                self._data["files"][file_key] = existing

            existing["status"] = "in_progress"
            existing["mode"] = mode
            existing["output_path"] = output_path
            existing["updated_at"] = self._now()
            existing["error"] = ""

            if mode != "ocr":
                existing["pages"] = {}
                existing["total_pages"] = 0
            elif total_pages is not None:
                existing["total_pages"] = total_pages
                existing.setdefault("pages", {})

            self._save_unlocked()

    def get_completed_pages(self, file_key: str) -> dict[int, str]:
        with self._lock:
            entry = self._data["files"].get(file_key)
            if not entry:
                return {}
            raw_pages = entry.get("pages", {})
            if not isinstance(raw_pages, dict):
                return {}
            return {int(idx): text for idx, text in raw_pages.items()}

    def mark_page_done(
        self,
        file_key: str,
        page_index: int,
        text: str,
        total_pages: int,
    ) -> None:
        with self._lock:
            entry = self._data["files"].setdefault(
                file_key,
                {
                    "source_signature": {},
                    "status": "in_progress",
                    "mode": "ocr",
                    "output_path": "",
                    "text": "",
                    "pages": {},
                    "total_pages": total_pages,
                    "error": "",
                    "updated_at": self._now(),
                },
            )
            pages = entry.setdefault("pages", {})
            pages[str(page_index)] = text
            entry["total_pages"] = total_pages
            entry["updated_at"] = self._now()
            self._save_unlocked()

    def mark_text_done(self, file_key: str, text: str) -> None:
        with self._lock:
            entry = self._data["files"].setdefault(file_key, {})
            entry["text"] = text
            entry["status"] = "done"
            entry["updated_at"] = self._now()
            entry["error"] = ""
            self._save_unlocked()

    def mark_done(self, file_key: str) -> None:
        with self._lock:
            entry = self._data["files"].setdefault(file_key, {})
            entry["status"] = "done"
            entry["updated_at"] = self._now()
            entry["error"] = ""
            self._save_unlocked()

    def mark_error(self, file_key: str, message: str) -> None:
        with self._lock:
            entry = self._data["files"].setdefault(file_key, {})
            entry["status"] = "error"
            entry["error"] = message
            entry["updated_at"] = self._now()
            self._save_unlocked()
