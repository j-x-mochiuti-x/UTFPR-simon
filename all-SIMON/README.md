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
2. **vision_analyzer.py** - Analyzes images using Ollama vision models
3. **vector_store.py** - Manages ChromaDB for similarity search
4. **classifier.py** - Makes final decisions via LLM reasoning
5. **main.py** - Orchestrates the complete pipeline

## Prerequisites

### System Requirements
- Python 3.8+
- 8GB+ RAM (16GB recommended for GPU)
- CUDA-capable GPU (optional, for acceleration)

### External Requirements
- **Ollama** - For local model inference
  - Download from: https://ollama.ai
  - Models must be pre-downloaded

### Required Ollama Models

```bash
# Download vision model (multimodal)
ollama pull qwen2.5vl:7b

# Download reasoning model (text-based)
ollama pull qwen2.5vl:7b
# OR for better reasoning:
ollama pull gemma3:12b
```

### Starting Ollama

```bash
# Start Ollama server (runs on http://localhost:11434)
ollama serve
```

## Installation

### 1. Clone/Setup Repository

```bash
cd /path/to/project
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

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. GPU Support (Optional)

If using CUDA:

```bash
# Install PyTorch with CUDA support
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

For CPU-only:
```bash
# PyTorch will default to CPU if CUDA is not available
pip install torch torchvision torchaudio
```

## Configuration

### config.yaml

All paths and model names are configurable via `config.yaml`:

```yaml
base_dir: "./tests_dataset"       # Root data directory

folders:
  good:    "Good_examples"        # Bone-fide TEs
  bad:     "Bad_examples"         # False positives
  trim:    "Trim_examples"        # Chimeric/overextended
  unknown: "first_test"           # TEs to classify

models:
  vision_model: "qwen2.5vl:7b"    # For image analysis
  reason_model: "qwen2.5vl:7b"    # For final decision (can use gemma3:12b)

ollama:
  base_url: "http://localhost:11434"
  timeout: 300

embeddings:
  model: "BAAI/bge-large-en-v1.5"
  top_k: 5

cache:
  descriptions_dir: "cache/descriptions"
  processed_file: "cache/processed.json"

output:
  results_file: "results.csv"

pdf_processing:
  dpi: 150
  max_pages: 10

processing:
  use_gpu: true
```

## Usage

### Basic Usage

```bash
python main.py
```

### With Custom Config

```bash
python main.py --config /path/to/config.yaml
```

### Debug Mode

```bash
python main.py --debug
```

### Example: Full Workflow

```bash
# 1. Ensure Ollama is running
ollama serve

# 2. In another terminal, activate venv
source venv/bin/activate  # or: venv\Scripts\activate on Windows

# 3. Run classification
python main.py

# 4. Check results
cat results.csv
```

## Project Structure

```
project/
├── config.yaml              # Configuration
├── main.py                  # Main orchestration
├── pdf_processor.py         # PDF→Image conversion
├── vision_analyzer.py       # Image analysis via Ollama
├── vector_store.py          # ChromaDB management
├── classifier.py            # LLM-based classification
├── prompts.py               # LLM prompts
├── utils.py                 # Utilities
├── requirements.txt         # Dependencies
└── README.md               # This file

tests_dataset/
├── Good_examples/          # Training: KEEP examples
├── Bad_examples/           # Training: REMOVE examples
├── Trim_examples/          # Training: TRIM examples
└── first_test/             # Unknown TEs to classify

cache/
├── descriptions/           # Cached visual descriptions (JSON)
└── processed.json          # List of processed PDFs

results.csv                 # Final classification output
vectordb/                   # ChromaDB persistent storage
```

## Output Format

### results.csv

| TE_id | Decision | Confidence | Reasoning |
|-------|----------|-----------|-----------|
| family_001 | KEEP | 0.94 | Coverage continuous, complete structure and strong similarity to curated Gypsy examples |
| family_002 | REMOVE | 0.89 | Multiple repeated blocks and dotplot indicates artifact |
| family_003 | TRIM | 0.91 | Excess terminal region and chimeric structure |

## Caching and Resume

The system maintains two cache mechanisms:

### 1. Visual Descriptions Cache
- Location: `cache/descriptions/`
- Format: JSON files named `{pdf_stem}.json`
- Avoids re-analyzing PDFs

### 2. Processed List
- Location: `cache/processed.json`
- Tracks which PDFs have been processed
- Prevents reprocessing examples

### Clearing Cache

```bash
# Clear only descriptions (keeps tracking)
rm -rf cache/descriptions/*

# Clear tracking (will reprocess)
rm cache/processed.json

# Full reset
rm -rf cache/ vectordb/
```

## Performance Tips

### 1. Parallel Processing
- Adjust `batch_size` in config for parallel PDF processing

### 2. GPU Optimization
- Set `use_gpu: true` in config
- Ensure CUDA PyTorch is installed
- Monitor with `nvidia-smi`

### 3. Model Selection
- `qwen2.5vl:7b` - Good balance of speed and quality
- `gemma3:12b` - Better reasoning, slower (text-only)
- Use multimodal models for `vision_model` only

### 4. Resolution
- DPI 150: Fast processing, good detail
- DPI 300: Slower, higher quality
- DPI 72: Fastest, minimal detail

## Troubleshooting

### "Connection refused" when calling Ollama

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# If not running, start it:
ollama serve
```

### Model not found

```bash
# List available models
ollama list

# Download missing model
ollama pull qwen2.5vl:7b
```

### Out of memory

- Reduce `batch_size` in config
- Use CPU instead of GPU
- Reduce `max_pages` per PDF
- Reduce `dpi` for PDF→image conversion

### JSON parsing errors

- Check Ollama logs for model output
- Verify model is responding correctly
- Increase `timeout` in config
- Check available disk space for cache

### Slow processing

- Ensure GPU is being used (check logs for "GPU available")
- Reduce `dpi` in config
- Enable caching (check `cache/` exists)
- Verify network speed if using remote Ollama

## Advanced Configuration

### Custom Models

Edit `config.yaml` to use different models:

```yaml
models:
  vision_model: "llava:7b"        # Alternative vision model
  reason_model: "neural-chat"     # Alternative reasoning model
```

### Vector DB Configuration

```yaml
vectordb:
  persist_directory: "custom_vectordb_path"
  collection_name: "my_te_collection"

embeddings:
  model: "sentence-transformers/all-MiniLM-L6-v2"  # Faster, less accurate
  top_k: 10  # Retrieve more examples
```

## Logging

### Log Levels

- DEBUG: Detailed information for debugging
- INFO: General progress information (default)
- WARNING: Warning messages
- ERROR: Error messages

Enable debug logging:

```bash
python main.py --debug
```

Or edit config.yaml:

```yaml
logging:
  level: "DEBUG"
```

## API Usage

You can import and use components programmatically:

```python
from utils import load_config, check_device
from pdf_processor import PDFProcessor
from vision_analyzer import VisionAnalyzer
from vector_store import VectorStore

# Load configuration
config = load_config('config.yaml')

# Initialize components
pdf_proc = PDFProcessor(dpi=150)
vision = VisionAnalyzer('qwen2.5vl:7b')
vectordb = VectorStore('vectordb', 'te_examples')

# Process PDFs
images = pdf_proc.pdf_to_images(Path('example.pdf'))
description = vision.analyze_pdf_images(images, "Your prompt")
```

## Performance Metrics

Typical performance (approximate):

| Component | Time | Notes |
|-----------|------|-------|
| PDF→Images | 2-5s | Per PDF, depends on pages/DPI |
| Vision Analysis | 20-60s | Per image, depends on model |
| Embeddings | 0.1-1s | Per description |
| Similarity Search | 0.01s | Per query |
| LLM Reasoning | 10-30s | Per element |
| **Total per element** | **60-180s** | Cached descriptions: ~20s |

## Contributing

To extend the system:

1. Add new prompts in `prompts.py`
2. Implement custom analyzers in new modules
3. Modify pipeline in `main.py`
4. Update config.yaml with new parameters

## License

Project license information (add as appropriate)

## Support

For issues or questions:
1. Check troubleshooting section above
2. Review logs with `--debug` flag
3. Verify Ollama setup
4. Check system resources

## References

- [ChromaDB Documentation](https://docs.trychroma.com/)
- [Sentence Transformers](https://www.sbert.net/)
- [Ollama Documentation](https://github.com/ollama/ollama)
- [PyMuPDF Documentation](https://pymupdf.readthedocs.io/)

---

**Version**: 1.0.0  
**Last Updated**: 2026-06-09
