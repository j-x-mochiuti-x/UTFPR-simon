# Complete Installation Guide - TE Classification System

## 🎯 Overview

You now have a **complete, production-ready Python application** for automatic Transposable Element classification based on visual PDF analysis. All 14 files are ready to use.

---

## 📋 What Was Built

### Core Application (7 Python modules)
- ✅ `main.py` - Main pipeline orchestrator
- ✅ `pdf_processor.py` - PDF to image conversion
- ✅ `vision_analyzer.py` - Ollama vision model integration
- ✅ `vector_store.py` - ChromaDB vector database
- ✅ `classifier.py` - LLM-based classification
- ✅ `prompts.py` - LLM prompt templates
- ✅ `utils.py` - Configuration and utilities

### Scripts & Tools (3 scripts)
- ✅ `verify_setup.py` - System verification
- ✅ `install.py` - Interactive installation helper
- ✅ `main.py` - Can also run directly

### Configuration & Documentation (4 files)
- ✅ `config.yaml` - Configuration (all paths/models here)
- ✅ `requirements.txt` - Python dependencies
- ✅ `README.md` - Full documentation
- ✅ `QUICKSTART.md` - Quick start guide

### Status Files (2 additional documents)
- ✅ `IMPLEMENTATION_SUMMARY.md` - Technical details
- ✅ `INSTALLATION_GUIDE.md` - This file

---

## ⚡ Quick Install (5 minutes)

### Step 1: Install Python Dependencies

**Option A - Automatic (Recommended)**
```bash
python install.py
```
This will guide you through GPU selection and install everything.

**Option B - Manual CPU Install**
```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/Mac: source venv/bin/activate

pip install -r requirements.txt
```

**Option C - Manual GPU Install (CUDA)**
```bash
python -m venv venv
# activate venv...

pip install --upgrade pip
pip install PyYAML requests tqdm PyMuPDF chromadb sentence-transformers
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

### Step 2: Install Ollama

**Windows/Mac:**
- Download from: https://ollama.ai
- Install normally

**Linux:**
```bash
curl https://ollama.ai/install.sh | sh
```

### Step 3: Download Models

Start Ollama first:
```bash
ollama serve
```

In another terminal:
```bash
ollama pull qwen2.5vl:7b
ollama pull gemma3:12b  # Optional, for better reasoning
```

### Step 4: Verify Setup

```bash
python verify_setup.py
```

Expected output:
```
✓ PASS: Python Version
✓ PASS: Data Directories
✓ PASS: Configuration
✓ PASS: Python Packages
✓ PASS: Ollama Connection
✓ PASS: Ollama Models
✓ PASS: GPU/CUDA
System is ready! Run: python main.py
```

### Step 5: Run Classification

```bash
python main.py
```

---

## 📦 Installation Details

### Prerequisites

- **Python**: 3.8 or higher
- **RAM**: 8 GB minimum (16 GB recommended)
- **GPU**: NVIDIA GPU optional (2-3x speedup)
- **Disk**: 20 GB free space (for models and cache)

### What Each Package Does

| Package | Purpose | Required |
|---------|---------|----------|
| PyYAML | Configuration files | ✓ |
| requests | HTTP communication with Ollama | ✓ |
| tqdm | Progress bars | ✓ |
| PyMuPDF | PDF to image conversion | ✓ |
| chromadb | Vector database | ✓ |
| sentence-transformers | Generate embeddings | ✓ |
| torch | Deep learning (embeddings) | ✓ |
| numpy | Array operations | ✓ |
| scikit-learn | ML utilities | ✓ |

### Why Ollama?

- Runs models **locally** (no cloud, no API keys)
- Supports **multiple models** (easy to switch)
- **Free** and open source
- Works **offline** after setup
- **Fast** inference with GPU support

### Model Requirements

**Vision Model** (Image Analysis)
- Must support **multimodal image input**
- Recommended: `qwen2.5vl:7b` (7B parameters)
- Size: ~4.7 GB VRAM

**Reasoning Model** (Decision Making)
- Can be **text-only** (no image input)
- Recommended: `qwen2.5vl:7b` or `gemma3:12b`
- Size: 7-12 GB VRAM

---

## 🔧 Configuration

### config.yaml - Key Settings

```yaml
# All paths are relative to project root
base_dir: "./tests_dataset"

# Your data folders
folders:
  good:    "Good_examples"    # Examples to KEEP
  bad:     "Bad_examples"     # Examples to REMOVE
  trim:    "Trim_examples"    # Examples to TRIM
  unknown: "first_test"       # TEs to classify

# Ollama models (must be downloaded via ollama pull)
models:
  vision_model: "qwen2.5vl:7b"   # Image analysis
  reason_model: "qwen2.5vl:7b"   # Final decision

# PDF quality (dpi: 75=fast, 150=balanced, 300=best)
pdf_processing:
  dpi: 150

# GPU acceleration
processing:
  use_gpu: true                   # Set to false if no GPU
```

### Other Important Settings

```yaml
ollama:
  base_url: "http://localhost:11434"
  timeout: 300                           # seconds
  max_retries: 3

embeddings:
  model: "BAAI/bge-large-en-v1.5"       # HuggingFace model
  top_k: 5                              # Similar examples to retrieve

cache:
  descriptions_dir: "cache/descriptions"
  processed_file: "cache/processed.json"
```

---

## 🚀 Running the System

### Basic Usage
```bash
python main.py
```

### With Debug Logging
```bash
python main.py --debug
```

### With Custom Config
```bash
python main.py --config /path/to/config.yaml
```

### Expected Output

```
============================================================
Starting TE Classification Pipeline
============================================================

--- PHASE 1: Learning from Examples ---
Processing KEEP examples (45 files)...
Processing REMOVE examples (30 files)...
Processing TRIM examples (25 files)...
Vector store: 100 items
  KEEP: 45
  REMOVE: 30
  TRIM: 25

--- PHASE 2: Classifying Unknown Elements ---
Classifying unknowns: 50 elements...
  family_001: KEEP (0.94)
  family_002: REMOVE (0.89)
  ...

--- PHASE 3: Generating Output ---
Saved 50 results to results.csv

Classification Summary:
  KEEP: 25 (50.0%)
  REMOVE: 15 (30.0%)
  TRIM: 10 (20.0%)

============================================================
Pipeline completed successfully
============================================================
```

---

## 📊 Understanding the Output

### results.csv Columns

| Column | Meaning | Values |
|--------|---------|--------|
| TE_id | Element identifier | e.g., "family_001" |
| Decision | Classification result | KEEP, REMOVE, or TRIM |
| Confidence | Model confidence (0-1) | 0.00 to 1.00 |
| Reasoning | Why this decision | Text explanation |

### Example Results

```
TE_id,Decision,Confidence,Reasoning
family_001,KEEP,0.94,"Coverage continuous, complete structure, strong similarity to Gypsy elements"
family_002,REMOVE,0.87,"Repeated blocks detected, dotplot indicates artifactual sequence"
family_003,TRIM,0.91,"Chimeric structure, excess terminal regions, fused domain architecture"
```

### Interpreting Decisions

- **KEEP (0.8-1.0 confidence)**: Bone-fide TE, ready for library
- **REMOVE (0.85+)**: False positive, artifact, or contamination
- **TRIM (0.75+)**: Valid TE but needs trimming (remove fused/excess regions)

---

## 💾 Cache & Reprocessing

### Cache Structure
```
cache/
├── descriptions/          # JSON descriptions (one per PDF)
│   └── family_001.json   # Cached visual analysis
└── processed.json         # List of processed PDFs
```

### How Caching Works

**First Run**: All PDFs analyzed (slow)
```
1. PDF → Images (2-5s)
2. Vision analysis (20-60s)  ← slow, cached
3. Embeddings (0.1-1s)
4. LLM reasoning (10-30s)
Total: ~60-180s per element
```

**Second Run** (descriptions cached): Much faster
```
1. Skip PDF analysis
2. Use cached description
3. Embeddings (0.1-1s)
4. LLM reasoning (10-30s)
Total: ~20-30s per element
```

### Clearing Cache (If Needed)

```bash
# Clear descriptions but keep processing tracker
rm -rf cache/descriptions/*

# Clear processing tracker (force reprocess)
rm cache/processed.json

# Full reset (reprocess everything)
rm -rf cache/ vectordb/
```

---

## 🆘 Troubleshooting

### Problem: "Connection refused" error

**Cause**: Ollama not running

**Solution**:
```bash
# Terminal 1: Start Ollama
ollama serve

# Terminal 2: Run classification
python main.py
```

### Problem: "Model not found" error

**Cause**: Models not downloaded

**Solution**:
```bash
# Check available models
ollama list

# Download missing model
ollama pull qwen2.5vl:7b
ollama pull gemma3:12b
```

### Problem: Out of memory error

**Causes & Solutions**:
- Reduce DPI in config.yaml: `dpi: 75`
- Use CPU instead of GPU: Set `use_gpu: false`
- Reduce batch size: `batch_size: 1`
- Limit pages per PDF: `max_pages: 5`

### Problem: Very slow processing

**Possible causes**:
- CPU instead of GPU → ensure CUDA PyTorch: `pip install torch --index-url https://download.pytorch.org/whl/cu118`
- High DPI → reduce to 150 in config.yaml
- No caching → verify `cache/` directory exists
- Ollama overloaded → check with `nvidia-smi`

### Problem: JSON parsing failures

**Cause**: LLM not returning valid JSON

**Solution**:
- Increase timeout in config.yaml: `timeout: 600`
- Check Ollama logs for errors
- Verify model is responding: `ollama list`

### Problem: ImportError for modules

**Cause**: Dependencies not installed

**Solution**:
```bash
# Reinstall all dependencies
pip install --upgrade -r requirements.txt

# Or for GPU support
pip install torch --index-url https://download.pytorch.org/whl/cu118
```

---

## 📈 Performance Optimization

### For Speed

```yaml
# config.yaml optimized for speed
pdf_processing:
  dpi: 75                    # Lower resolution
  max_pages: 5               # Fewer pages

embeddings:
  top_k: 3                   # Fewer examples

processing:
  use_gpu: true              # Enable GPU
  batch_size: 8              # More parallel
```

### For Accuracy

```yaml
# config.yaml optimized for accuracy
pdf_processing:
  dpi: 300                   # Higher resolution
  max_pages: 10              # All pages

embeddings:
  top_k: 5                   # More context

models:
  reason_model: "gemma3:12b" # Better reasoning
```

### For GPU Acceleration

Make sure:
1. CUDA-capable NVIDIA GPU installed
2. PyTorch installed with CUDA: `pip install torch --index-url https://download.pytorch.org/whl/cu118`
3. `use_gpu: true` in config.yaml
4. Verify: Check `nvidia-smi` shows GPU memory usage

Expected speedup: **2-3x** with GPU vs CPU

---

## 📚 File Descriptions

### Core Application Files

**main.py** - Main pipeline
- Loads config
- Processes training examples
- Classifies unknown TEs
- Generates results.csv

**pdf_processor.py** - PDF handling
- Converts PDFs to images
- Configurable DPI
- Multi-page support
- Temporary file cleanup

**vision_analyzer.py** - Image analysis
- Calls Ollama vision model
- Generates structured descriptions
- Retry logic for robustness
- Base64 image encoding

**vector_store.py** - Vector database
- ChromaDB integration
- Embeddings generation
- Similarity search
- Collection statistics

**classifier.py** - Decision making
- LLM reasoning
- JSON parsing with retries
- Confidence scoring
- Error handling

### Utilities

**utils.py** - Helper functions
- YAML configuration loading
- Directory creation
- Cache management
- GPU/CPU detection

**prompts.py** - LLM prompts
- Vision analysis prompt
- Expert decision prompt
- Prompt formatting

### Tools

**verify_setup.py** - System verification
- Check Python version
- Verify data directories
- Test Ollama connection
- Confirm models available

**install.py** - Installation helper
- Interactive setup wizard
- GPU/CPU selection
- Automatic dependency installation
- Model download guidance

---

## 🔄 Data Flow

```
Input Data
    ↓
tests_dataset/
├── Good_examples/   ─→ Training data (KEEP)
├── Bad_examples/    ─→ Training data (REMOVE)
├── Trim_examples/   ─→ Training data (TRIM)
└── first_test/      ─→ Unknown data to classify
    ↓
PDF Processor
    ├── Convert to images (150 DPI)
    └── Extract pages
    ↓
Vision Analyzer (Ollama qwen2.5vl:7b)
    ├── Coverage analysis
    ├── Dotplot evaluation
    ├── Domain detection
    └── Generate JSON description
    ↓
Cache System
    ├── Store descriptions (cache/descriptions/)
    └── Track processed files (cache/processed.json)
    ↓
Vector Store (ChromaDB)
    ├── Generate embeddings (sentence-transformers)
    ├── Store with metadata
    └── Organize by class
    ↓
Classifier (Ollama qwen2.5vl:7b or gemma3:12b)
    ├── Search similar examples
    ├── Apply reasoning framework
    ├── Generate JSON decision
    └── Add confidence score
    ↓
Output
    └── results.csv (TE_id, Decision, Confidence, Reasoning)
```

---

## ✅ Success Checklist

Before running:
- [ ] Python 3.8+ installed: `python --version`
- [ ] Ollama installed: `ollama --version`
- [ ] Virtual environment created and activated
- [ ] Dependencies installed: `pip list | grep -E "torch|chromadb|pyyaml"`
- [ ] Models downloaded: `ollama list`
- [ ] Data present: `ls tests_dataset/first_test/`
- [ ] config.yaml exists in project root
- [ ] All 14 files present in project root

Verification:
- [ ] `python verify_setup.py` passes all checks
- [ ] Ollama running: `curl http://localhost:11434/api/tags`

---

## 🎯 Next Steps

1. **Install dependencies**: `python install.py`
2. **Verify setup**: `python verify_setup.py`
3. **Run pipeline**: `python main.py`
4. **Check results**: `cat results.csv`
5. **Review logs**: Add `--debug` flag for verbose output

---

## 📞 Quick Reference

| Task | Command |
|------|---------|
| Check setup | `python verify_setup.py` |
| Run classification | `python main.py` |
| Debug mode | `python main.py --debug` |
| View results | `cat results.csv` |
| Clear cache | `rm -rf cache/` |
| Reset vectordb | `rm -rf vectordb/` |
| Check Ollama | `ollama list` |
| Download model | `ollama pull qwen2.5vl:7b` |

---

## 📖 For More Information

- **Full docs**: See `README.md`
- **Quick start**: See `QUICKSTART.md`
- **Technical details**: See `IMPLEMENTATION_SUMMARY.md`
- **Configuration**: Edit `config.yaml`
- **Prompts**: Edit `prompts.py`

---

## ✨ Key Features

✅ **Visual-only analysis** - No OCR or text extraction  
✅ **Fully local processing** - No cloud dependencies  
✅ **GPU accelerated** - Optional CUDA support  
✅ **Production-ready** - Type hints, logging, error handling  
✅ **Configurable models** - Easy to swap models  
✅ **Smart caching** - Avoid reprocessing  
✅ **Robust error handling** - Graceful degradation  
✅ **Comprehensive logging** - Full debug info  

---

## 🎓 Technical Stack

- **Python 3.8+** - Core language
- **PyMuPDF** - PDF processing
- **Ollama** - Local LLM inference
- **ChromaDB** - Vector database
- **sentence-transformers** - Embeddings
- **PyTorch** - Deep learning framework
- **NumPy/scikit-learn** - ML utilities

---

## 📝 Version Information

- **Version**: 1.0.0
- **Created**: 2026-06-09
- **Status**: ✅ Production Ready
- **License**: [Add as appropriate]

---

## 🚀 Ready to Start?

```bash
python main.py
```

Results will be saved to `results.csv`

**Questions?** Check `README.md` or `QUICKSTART.md`

---

**Last Updated**: 2026-06-09
