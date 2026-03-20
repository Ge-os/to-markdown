from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed
from dataclasses import dataclass
from pathlib import Path

from .config import PipelineConfig
from .image_prepare import UnsupportedOCRInputError
from .image_prepare import prepare_document_images
from .ollama_client import OllamaOCRClient
from .progress import ProgressStore
from .progress import source_signature
from .text_extractors import extract_text_if_supported


@dataclass(slots=True)
class PipelineStats:
    total: int = 0
    processed: int = 0
    skipped: int = 0
    failed: int = 0


class OCRMarkdownPipeline:
    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.progress = ProgressStore(config.progress_file)
        self.ocr_client = OllamaOCRClient(
            model=config.model,
            task=config.task,
            timeout_seconds=config.request_timeout_seconds,
            retries=config.retries,
        )

    def run(self) -> PipelineStats:
        stats = PipelineStats()
        source_files = list(self._iter_source_files())
        stats.total = len(source_files)

        for source_path in source_files:
            file_key = self._file_key(source_path)
            try:
                processed = self._process_file(source_path)
                if processed:
                    stats.processed += 1
                else:
                    stats.skipped += 1
            except Exception as exc:
                self.progress.mark_error(file_key, str(exc))
                stats.failed += 1
                print(f"[ERROR] {file_key}: {exc}")

        return stats

    def _iter_source_files(self) -> list[Path]:
        if not self.config.input_dir.exists():
            raise FileNotFoundError(
                f"Input directory does not exist: {self.config.input_dir}"
            )

        pattern = "**/*" if self.config.recursive else "*"
        files = [
            path
            for path in self.config.input_dir.glob(pattern)
            if path.is_file()
        ]
        files.sort()
        return files

    def _process_file(self, source_path: Path) -> bool:
        file_key = self._file_key(source_path)
        signature = source_signature(source_path)
        output_path = self._output_path(source_path)

        if (
            not self.config.force
            and output_path.exists()
            and self.progress.is_done(file_key, signature)
        ):
            print(f"[SKIP] {file_key}")
            return False

        if source_path.suffix.lower() != ".pdf":
            extracted = extract_text_if_supported(source_path)
            if extracted:
                self.progress.start_file(
                    file_key=file_key,
                    signature=signature,
                    output_path=output_path.as_posix(),
                    mode="text",
                )
                self._write_markdown(output_path, extracted)
                self.progress.mark_text_done(file_key, extracted)
                print(f"[TEXT] {file_key}")
                return True

        return self._process_with_ocr(
            source_path=source_path,
            file_key=file_key,
            signature=signature,
            output_path=output_path,
        )

    def _process_with_ocr(
        self,
        source_path: Path,
        file_key: str,
        signature: dict[str, int],
        output_path: Path,
    ) -> bool:
        image_output_dir = self._images_subdir(source_path)

        try:
            page_images = prepare_document_images(
                source_path=source_path,
                output_dir=image_output_dir,
                long_edge=self.config.long_edge,
                jpeg_quality=self.config.jpeg_quality,
                overwrite=self.config.force,
            )
        except UnsupportedOCRInputError:
            raise RuntimeError(
                f"Cannot OCR this format. Add a parser or provide an image/PDF source: {source_path.name}"
            )

        total_pages = len(page_images)
        if total_pages == 0:
            raise RuntimeError(f"No pages were produced from {source_path.name}")

        self.progress.start_file(
            file_key=file_key,
            signature=signature,
            output_path=output_path.as_posix(),
            mode="ocr",
            total_pages=total_pages,
        )

        page_texts = {
            idx: text
            for idx, text in self.progress.get_completed_pages(file_key).items()
            if idx < total_pages
        }
        missing_pages = [idx for idx in range(total_pages) if idx not in page_texts]

        if missing_pages:
            print(
                f"[OCR] {file_key} pages={total_pages} missing={len(missing_pages)} workers={self.config.parallel_workers}"
            )

        if self.config.parallel_workers > 1 and len(missing_pages) > 1:
            with ThreadPoolExecutor(max_workers=self.config.parallel_workers) as executor:
                future_to_idx = {
                    executor.submit(self.ocr_client.recognize_image, page_images[idx]): idx
                    for idx in missing_pages
                }
                for future in as_completed(future_to_idx):
                    idx = future_to_idx[future]
                    text = future.result()
                    page_texts[idx] = text
                    self.progress.mark_page_done(file_key, idx, text, total_pages)
                    print(f"[OCR] {file_key} page {idx + 1}/{total_pages}")
        else:
            for idx in missing_pages:
                text = self.ocr_client.recognize_image(page_images[idx])
                page_texts[idx] = text
                self.progress.mark_page_done(file_key, idx, text, total_pages)
                print(f"[OCR] {file_key} page {idx + 1}/{total_pages}")

        combined_text = "\n\n".join(
            page_texts.get(idx, "").strip()
            for idx in range(total_pages)
            if page_texts.get(idx, "").strip()
        )
        self._write_markdown(output_path, combined_text)
        self.progress.mark_done(file_key)
        print(f"[DONE] {file_key}")
        return True

    def _output_path(self, source_path: Path) -> Path:
        relative = source_path.relative_to(self.config.input_dir)
        ext = source_path.suffix.lower().lstrip(".") or "file"
        output_name = f"{source_path.stem}[{ext}].md"
        return self.config.output_dir / relative.parent / output_name

    def _images_subdir(self, source_path: Path) -> Path:
        relative = source_path.relative_to(self.config.input_dir)
        ext = source_path.suffix.lower().lstrip(".") or "file"
        dirname = f"{source_path.stem}[{ext}]"
        return self.config.images_dir / relative.parent / dirname

    def _file_key(self, source_path: Path) -> str:
        return source_path.relative_to(self.config.input_dir).as_posix()

    def _write_markdown(self, output_path: Path, text: str) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        normalized = text.strip()
        output_path.write_text(normalized + "\n", encoding="utf-8")
