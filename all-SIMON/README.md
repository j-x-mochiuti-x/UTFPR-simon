# Transposable Element (TE) Automatic Classification System

A production-ready Python application that automatically classifies Transposable Elements based on PDF report analysis using visual embeddings and LLM reasoning.

## Overview

This system learns from curated examples (Good/Bad/Trim TEs) and classifies unknown elements into:
- **KEEP**: Bone-fide transposable elements
- **REMOVE**: False positives or artifacts
- **TRIM**: Chimeric, overextended, or fused elements

## Architecture

```
PDF → Images → Visual Analysis → Embeddings → Similarity Search → LLM Reasoning → Classification
```

### Key Components

1. **pdf_processor.py** - Converts PDFs to high-resolution images
2. **vision_analyzer.py** - Analyzes images using Ollama vision models and parses the model's JSON output (with fallbacks and raw-response logging)
3. **vector_store.py** - Manages ChromaDB for similarity search and stores example embeddings and metadata
4. **classifier.py** - Formats few-shot prompts and makes final decisions via an LLM (Ollama), robustly parsing and validating JSON responses
5. **main.py** - Orchestrates the complete pipeline (conversion, caching, example ingestion, retrieval, classification, CSV output)

## Prerequisites

### System Requirements
- Python 3.8+
- 8GB+ RAM (16GB recommended for GPU)
- CUDA-capable GPU (optional, for acceleration)

### External Requirements
- **Ollama** - For local model inference
  - Download from: https://ollama.ai
  - Models must be pre-downloaded locally and available to Ollama

### Required Ollama Models (example)

```bash
# Download a multimodal vision+reasoning model (example)
ollama pull qwen2.5vl:7b

# Alternative reasoning model (text-only, optional)
ollama pull gemma3:12b
```

### Starting Ollama

```bash
# Start Ollama server (default endpoint: http://localhost:11434)
ollama serve
```

## Installation

### 1. Clone/Setup Repository

```bash
cd /path/to/project/all-SIMON
```

### 2. Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

The repository imports the following third-party Python packages (install these before running):
- requests
- tqdm
- PyMuPDF (import name: fitz)
- chromadb
- sentence-transformers
- pyyaml
- pandas
- scikit-learn
- openpyxl
- torch (optional but recommended for GPU / embeddings)

Example pip install commands:

```bash
pip install --upgrade pip
pip install requests tqdm pymupdf chromadb sentence-transformers pyyaml pandas scikit-learn openpyxl
# If using GPU-enabled sentence-transformers, install a compatible torch build:
pip install torch
```

### 4. GPU Support (Optional)

If using CUDA-enabled PyTorch, follow PyTorch's official instructions for the correct wheel for your CUDA version.

## Configuration

Edit `config.yaml` to match your dataset and runtime environment. Key sections to check:

- `base_dir` — root folder containing your data (relative to project root)
- `folders` — subfolders for examples and unknowns (good, bad, trim, unknown)
- `models` — `vision_model` (must support images) and `reason_model`
- `ollama` — `base_url`, `timeout`, `max_retries`, inference params (`temperature`, `top_p`, `top_k`, `seed`)
- `embeddings` — HuggingFace model for SentenceTransformers and `top_k`
- `vectordb` — `persist_directory` and `collection_name` for ChromaDB
- `cache` — `descriptions_dir` and `processed_file`
- `output` — `results_file` and `images_dir`
- `pdf_processing` — `dpi` and `max_pages`

See the provided `config.yaml` for sensible defaults. The code expects these keys to exist; if you change key names, update the code accordingly.

## Usage

### Run the main pipeline

```bash
python main.py --config config.yaml
# Optional: enable debug logs
python main.py --config config.yaml --debug
```

Expected side-effects and outputs:
- Permanent images saved under `output/images/<KEEP|REMOVE|TRIM|unknown>/` (files like `<pdf_stem>_page_000.png`)
- Cached vision descriptions in `cache/descriptions/<pdf_stem>.json`
- Processed list in `cache/processed.json`
- ChromaDB persistence under the `vectordb` directory configured in `config.yaml`
- Final CSV results at the path configured in `output.results_file` (default in config)
- Raw vision responses saved under `logs/raw_vision_responses/` for debugging

### Evaluate results against gold labels (provided evaluate.py)

```bash
python evaluate.py --results results_qwen3-vl-8b.csv --gold tests_dataset/TE_labels.xlsx --output evaluation_output.txt
```
- Produces a text report with confusion matrix, per-class precision/recall/F1, macro/weighted F1, and warnings for small classes.

## Caching and reproducibility notes

- Vision descriptions and example embeddings persist between runs. The pipeline uses `cache/descriptions/` and `cache/processed.json` to skip re-analysis and the ChromaDB persistence directory to keep embeddings.
- If prompts, model choice, description schema, or formatting change, previously cached descriptions and the persisted vector store may be inconsistent with the new behavior. To avoid silently reusing stale data, remove the following before re-running with different prompts/models/schema:
  - `cache/descriptions/` (or specific `{stem}.json` files)
  - `cache/processed.json`
  - the ChromaDB persistence directory configured at `vectordb.persist_directory` (commonly `vectordb/`)
  - optionally `logs/raw_vision_responses/` to remove old raw outputs

## Known limitations

- Model dependency: the pipeline's accuracy strongly depends on the chosen vision and reasoning models. Some vision models may miss subtle visual signals (e.g., off-diagonal dotplot noise or small text labels) important for chimerism detection.
- Few-shot data size: if the curated example set is small or unbalanced, REMOVE/TRIM predictions may be unreliable.
- Parsing robustness: the code includes robust JSON extraction/fallbacks, but model output format shifts can still cause parsing failures; those fall back to a conservative REMOVE decision with confidence 0.0.
- Research-oriented: this is an exploratory pipeline intended for model comparison and prototyping; a future supervised image classifier may be preferable for production-scale curation.

## Developer & troubleshooting notes

- Ollama connectivity: both `vision_analyzer.py` and `classifier.py` test the Ollama `/api/tags` endpoint on initialization. If the server is not reachable, startup fails early.
- Logs: raw model text outputs are written to `logs/raw_vision_responses/` to help diagnose JSON parsing issues.
- To reset examples/few-shot state: delete the vectordb persistence directory and re-run the example ingestion phase.

## Exact imports discovered (install these packages)

The codebase imports these third-party packages (install via pip):
- requests
- tqdm
- pymupdf (imported as fitz)
- chromadb
- sentence-transformers
- pyyaml
- pandas
- scikit-learn
- openpyxl
- torch (optional — used to detect GPU and required by some embedding models)

## File mapping (quick reference)

- `main.py` — pipeline orchestration; phases: convert PDFs, process examples into vectordb, classify unknowns, write CSV
- `pdf_processor.py` — PDF → PNG conversion and temp-file cleanup (PyMuPDF)
- `vision_analyzer.py` — sends base64 images to Ollama, saves raw responses, extracts/parses JSON, provides default description on failure
- `vector_store.py` — manages ChromaDB collection, loads/test embeddings via SentenceTransformer, adds examples, searches similar items grouped by class
- `prompts.py` — vision and expert decision prompt templates and utilities to format current description and examples for prompt insertion
- `classifier.py` — formats expert prompt, calls Ollama for reasoning, retries/extracts JSON, validates/clamps outputs (decision/confidence)
- `utils.py` — config loading (YAML), path helpers, caching helpers (save/load descriptions and processed list), logging setup, and GPU detection
- `evaluate.py` — compares pipeline results CSV to a gold Excel file and computes metrics

## License / Authors

<!-- TODO: confirm license and author attribution -->
- License: [ADD LICENSE HERE]
- Authors / Contact: [ADD AUTHORS / CONTACT INFO HERE]

---

**Version**: 1.0.0  
**Last Updated**: 2026-06-09

