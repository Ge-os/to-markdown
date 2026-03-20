from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .config import PROFILE_JPEG_QUALITY
from .config import PROFILE_LONG_EDGES
from .config import PipelineConfig
from .config import default_parallel_workers
from .pipeline import OCRMarkdownPipeline


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("value must be > 0")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Convert files from ./files to markdown using direct text parsing where possible "
            "and OCR through Ollama (glm-ocr) where needed."
        )
    )

    parser.add_argument("--input-dir", default="files", help="Directory with source files.")
    parser.add_argument("--output-dir", default="markdown", help="Directory for generated markdown files.")
    parser.add_argument(
        "--images-dir",
        default="prepared_images",
        help="Directory that stores OCR-ready page images.",
    )
    parser.add_argument(
        "--progress-file",
        default=".ocr_progress.json",
        help="JSON file for restart/resume progress.",
    )

    parser.add_argument("--model", default="glm-ocr:Q8_0", help="Ollama model name.")
    parser.add_argument(
        "--task",
        choices=("text", "table", "figure"),
        default="text",
        help="Prompt style for GLM OCR.",
    )
    parser.add_argument(
        "--profile",
        choices=("speed", "balanced", "quality"),
        default="balanced",
        help="Resize profile: speed=256, balanced=512, quality=1024 long edge.",
    )
    parser.add_argument(
        "--long-edge",
        type=_positive_int,
        default=None,
        help="Override max long edge in pixels (profile value is used by default).",
    )
    parser.add_argument(
        "--jpeg-quality",
        type=_positive_int,
        default=None,
        help="Override JPEG quality (profile value is used by default).",
    )
    parser.add_argument(
        "--parallel-workers",
        type=_positive_int,
        default=None,
        help=(
            "Number of concurrent OCR requests. If omitted, OLLAMA_NUM_PARALLEL is used, "
            "then fallback to 1."
        ),
    )

    parser.add_argument(
        "--request-timeout",
        type=_positive_int,
        default=300,
        help="Per-request timeout (seconds) for Ollama OCR calls.",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Retry count for failed Ollama OCR calls.",
    )

    parser.add_argument(
        "--no-recursive",
        dest="recursive",
        action="store_false",
        help="Process only top-level files in input directory.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reprocess files even if progress/output already exists.",
    )
    parser.set_defaults(recursive=True)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        print(f"Input directory not found: {input_dir}")
        return 2

    if args.retries < 0:
        print("--retries must be >= 0")
        return 2

    long_edge = args.long_edge or PROFILE_LONG_EDGES[args.profile]
    jpeg_quality = args.jpeg_quality or PROFILE_JPEG_QUALITY[args.profile]
    parallel_workers = args.parallel_workers or default_parallel_workers()

    config = PipelineConfig(
        input_dir=input_dir,
        output_dir=Path(args.output_dir),
        images_dir=Path(args.images_dir),
        progress_file=Path(args.progress_file),
        model=args.model,
        task=args.task,
        long_edge=long_edge,
        jpeg_quality=jpeg_quality,
        parallel_workers=parallel_workers,
        request_timeout_seconds=args.request_timeout,
        retries=args.retries,
        recursive=args.recursive,
        force=args.force,
    )

    print(
        "Running OCR markdown pipeline "
        f"(profile={args.profile}, long_edge={long_edge}, workers={parallel_workers}, task={args.task})"
    )

    pipeline = OCRMarkdownPipeline(config)
    stats = pipeline.run()

    print("\nSummary")
    print(f"Total files:     {stats.total}")
    print(f"Processed files: {stats.processed}")
    print(f"Skipped files:   {stats.skipped}")
    print(f"Failed files:    {stats.failed}")

    return 1 if stats.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
