from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup
import ebooklib
from ebooklib import epub

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".html",
    ".htm",
    ".xhtml",
    ".xml",
    ".fb2",
    ".epub",
}


def extract_text_if_supported(source_path: Path) -> str | None:
    ext = source_path.suffix.lower()
    if ext not in TEXT_EXTENSIONS:
        return None

    if ext == ".epub":
        text = _extract_epub(source_path)
    elif ext in {".html", ".htm", ".xhtml", ".xml", ".fb2"}:
        text = _extract_markup(source_path)
    else:
        text = _extract_plain_text(source_path)

    normalized = _normalize_text(text)
    return normalized if normalized else None


def _extract_plain_text(source_path: Path) -> str:
    raw = source_path.read_bytes()
    for encoding in ("utf-8", "utf-16", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _extract_markup(source_path: Path) -> str:
    raw = source_path.read_bytes()
    soup = BeautifulSoup(raw, "html.parser")
    return soup.get_text(separator="\n", strip=True)


def _extract_epub(source_path: Path) -> str:
    book = epub.read_epub(str(source_path))

    doc_items = {
        item.get_id(): item
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    }

    ordered_parts: list[str] = []
    seen_ids: set[str] = set()

    for _, item_id in book.spine:
        item = doc_items.get(item_id)
        if not item:
            continue
        seen_ids.add(item_id)
        soup = BeautifulSoup(item.get_content(), "html.parser")
        text = soup.get_text(separator="\n", strip=True)
        if text:
            ordered_parts.append(text)

    # Some EPUBs contain useful text outside the declared spine.
    for item_id, item in doc_items.items():
        if item_id in seen_ids:
            continue
        soup = BeautifulSoup(item.get_content(), "html.parser")
        text = soup.get_text(separator="\n", strip=True)
        if text:
            ordered_parts.append(text)

    return "\n\n".join(ordered_parts)


def _normalize_text(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    compact: list[str] = []
    previous_blank = False
    for line in lines:
        cleaned = line.strip()
        if not cleaned:
            if not previous_blank:
                compact.append("")
            previous_blank = True
            continue

        compact.append(cleaned)
        previous_blank = False

    return "\n".join(compact).strip()
