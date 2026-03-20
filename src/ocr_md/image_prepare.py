from __future__ import annotations

from pathlib import Path

from PIL import Image
from PIL import UnidentifiedImageError
import pypdfium2 as pdfium

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
}


class UnsupportedOCRInputError(RuntimeError):
    pass


def prepare_document_images(
    source_path: Path,
    output_dir: Path,
    long_edge: int,
    jpeg_quality: int,
    overwrite: bool = False,
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)

    ext = source_path.suffix.lower()
    if ext == ".pdf":
        return _prepare_pdf_images(source_path, output_dir, long_edge, jpeg_quality, overwrite)

    return _prepare_image_frames(source_path, output_dir, long_edge, jpeg_quality, overwrite)


def _prepare_pdf_images(
    pdf_path: Path,
    output_dir: Path,
    long_edge: int,
    jpeg_quality: int,
    overwrite: bool,
) -> list[Path]:
    paths: list[Path] = []
    document = pdfium.PdfDocument(str(pdf_path))

    try:
        for page_index in range(len(document)):
            target = output_dir / f"page-{page_index + 1:04d}.jpg"
            paths.append(target)

            if target.exists() and not overwrite:
                continue

            page = document[page_index]
            rendered = page.render(scale=2.0)
            image = rendered.to_pil()
            page.close()

            _save_image(image, target, long_edge, jpeg_quality)
    finally:
        document.close()

    return paths


def _prepare_image_frames(
    image_path: Path,
    output_dir: Path,
    long_edge: int,
    jpeg_quality: int,
    overwrite: bool,
) -> list[Path]:
    paths: list[Path] = []

    try:
        with Image.open(image_path) as image:
            frame_count = getattr(image, "n_frames", 1)
            for frame_index in range(frame_count):
                target = output_dir / f"page-{frame_index + 1:04d}.jpg"
                paths.append(target)

                if target.exists() and not overwrite:
                    continue

                image.seek(frame_index)
                frame = image.convert("RGB")
                _save_image(frame, target, long_edge, jpeg_quality)
    except UnidentifiedImageError as exc:
        raise UnsupportedOCRInputError(
            f"Unsupported OCR input format for {image_path.name}."
        ) from exc

    return paths


def _save_image(image: Image.Image, target: Path, long_edge: int, jpeg_quality: int) -> None:
    resized = resize_long_edge(image, long_edge)
    resized.save(
        target,
        format="JPEG",
        quality=jpeg_quality,
        optimize=True,
        progressive=False,
    )


def resize_long_edge(image: Image.Image, long_edge: int) -> Image.Image:
    if long_edge <= 0:
        raise ValueError("long_edge must be > 0")

    width, height = image.size
    current_long = max(width, height)
    if current_long <= long_edge:
        return image.copy()

    scale = long_edge / float(current_long)
    new_size = (
        max(1, int(round(width * scale))),
        max(1, int(round(height * scale))),
    )

    return image.resize(new_size, Image.Resampling.LANCZOS)
