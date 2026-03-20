# OCR Markdown Pipeline

This project converts documents from a local `files` directory into markdown files.

It uses two strategies:

1. Direct text parsing for parseable formats such as HTML, FB2, EPUB, and TXT.
2. OCR with Ollama (`glm-ocr:Q8_0`) for PDF and other image-like formats.

The output naming rule is implemented as requested:

- `recognize_puppy.pdf` -> `recognize_puppy[pdf].md`

The pipeline stores progress in a JSON file, so if processing stops, the next run resumes from the last completed page.

## Features

- Input folder scan (`files` by default).
- OCR fallback for files that cannot be parsed to text.
- PDF to page-images conversion for OCR.
- Image resize profiles optimized for vLLM/OCR workloads.
- Restart-safe processing via `.ocr_progress.json`.
- Parallel OCR requests to one Ollama server.

## Resize profiles

Default behavior follows your rules:

- `speed`: long edge `256`
- `balanced`: long edge `512` (default)
- `quality`: long edge `1024`

Images keep aspect ratio and are never upscaled.

## Install

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -e .
```

## Ollama setup

1. Install and run Ollama.
2. Pull model:

```bash
ollama pull glm-ocr:Q8_0
```

3. Optional parallel settings on Windows (PowerShell):

```powershell
setx OLLAMA_NUM_PARALLEL 4
setx OLLAMA_MAX_LOADED_MODELS 2
setx OLLAMA_MAX_QUEUE 32
setx OLLAMA_KEEP_ALIVE -1
```

Then restart terminal and Ollama server.

A helper script is provided in `scripts/set_ollama_parallel.ps1`.

## Usage

Create input directory and place files:

```bash
mkdir files
```

Run with defaults:

```bash
python -m ocr_md
```

Equivalent explicit command:

```bash
python -m ocr_md \
  --input-dir files \
  --output-dir markdown \
  --images-dir prepared_images \
  --progress-file .ocr_progress.json \
  --model glm-ocr:Q8_0 \
  --task text \
  --profile balanced
```

### OCR task modes

- `--task text` uses `Text Recognition:` prompt style.
- `--task table` uses `Table Recognition:` prompt style.
- `--task figure` uses `Figure Recognition:` prompt style.

### Parallel mode

The pipeline can issue parallel OCR requests:

```bash
python -m ocr_md --parallel-workers 4
```

If `--parallel-workers` is omitted, it reads `OLLAMA_NUM_PARALLEL`.

## Resume behavior

Progress file (`.ocr_progress.json`) tracks:

- source file signature (size and mtime)
- per-file state
- per-page OCR text

If run is interrupted, rerunning continues from missing pages only.

Use `--force` to ignore progress and rebuild outputs.

## Notes on formats

- PDF is always sent to OCR path.
- EPUB/HTML/FB2/TXT are parsed directly first.
- If a file is not parseable and cannot be opened as image frames, pipeline reports it as unsupported.

## Output

Generated markdown files are written under `markdown` with original relative directory structure and `[ext]` suffix naming.
