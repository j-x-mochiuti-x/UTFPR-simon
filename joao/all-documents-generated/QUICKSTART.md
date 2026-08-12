# Quick Start Guide - TE Classification System

## 5-Minute Setup

### Step 1: Install Ollama
- Download from https://ollama.ai
- Install and start: `ollama serve`

### Step 2: Download Models
In a new terminal:
```bash
ollama pull qwen2.5vl:7b
ollama pull gemma3:12b  # Optional, better reasoning
```

### Step 3: Install Python Dependencies
```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
```

### Step 4: Run Classification
```bash
python main.py
```

Results will be saved to `results.csv`

---

## First Run Checklist

- [ ] Ollama installed and running (`ollama serve`)
- [ ] Models downloaded (`ollama list` shows qwen2.5vl:7b)
- [ ] Virtual environment activated
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Test dataset present in `tests_dataset/` folder
- [ ] `config.yaml` exists in project root

---

## Typical First Run Output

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
Classifying unknowns: 50 elements
  family_001: KEEP (0.94)
  family_002: REMOVE (0.89)
  ...

--- PHASE 3: Generating Output ---
Saved 50 results to results.csv

Classification Summary:
  KEEP: 25 (50%)
  REMOVE: 15 (30%)
  TRIM: 10 (20%)

============================================================
Pipeline completed successfully
============================================================
```

---

## Common Issues & Quick Fixes

### "Connection refused" error
```bash
# Terminal 1: Start Ollama
ollama serve

# Terminal 2: Run classification
python main.py
```

### Model not found
```bash
# Download missing model
ollama pull qwen2.5vl:7b

# Verify
ollama list
```

### ImportError: No module named 'xyz'
```bash
# Reinstall dependencies
pip install --upgrade -r requirements.txt
```

### Out of memory
Edit `config.yaml`:
```yaml
processing:
  use_gpu: false    # Use CPU
batch_size: 1       # Reduce parallelization
pdf_processing:
  dpi: 75          # Lower resolution
```

---

## Next Steps

1. **Check results**: `cat results.csv`
2. **Review logs**: Add `--debug` flag: `python main.py --debug`
3. **Tune parameters**: Edit `config.yaml`
4. **Clear cache**: `rm -rf cache/ vectordb/` then re-run
5. **Custom models**: Replace model names in `config.yaml`

---

## Performance Expectations

**First run** (processes examples + unknowns):
- Small dataset (25 examples, 25 unknowns): ~1-2 hours
- Medium dataset (100 examples, 100 unknowns): ~4-8 hours
- With GPU: ~50% faster

**Subsequent runs** (cached descriptions):
- Same dataset: ~20-30 minutes
- New unknowns only: ~5-10 minutes

---

## What's Happening Behind the Scenes

1. **Learning Phase** (30-60 min)
   - Reads all Good/Bad/Trim PDFs
   - Converts to images (1 image per page)
   - Analyzes with vision model → descriptions
   - Generates embeddings
   - Stores in ChromaDB

2. **Classification Phase** (20-40 min)
   - Reads unknown PDFs
   - Analyzes with vision model
   - Searches for similar examples
   - Gets LLM reasoning
   - Writes to results.csv

3. **Caching**
   - Descriptions: `cache/descriptions/`
   - Processed tracking: `cache/processed.json`
   - Vector database: `vectordb/`

---

## Example results.csv Preview

```
TE_id,Decision,Confidence,Reasoning
family_001,KEEP,0.94,Coverage continuous...
family_002,REMOVE,0.87,Multiple repeated blocks...
family_003,TRIM,0.92,Chimeric structure with...
```

---

## GPU vs CPU

**GPU (NVIDIA CUDA)**
- Speed: ~2-3x faster
- Memory: More VRAM needed (8GB+)
- Setup: Install PyTorch with CUDA support
- Recommended for datasets with 100+ elements

**CPU**
- Speed: Slower but stable
- Memory: Less demanding
- Setup: Works out of the box
- OK for datasets with <50 elements

To use GPU:
```yaml
# config.yaml
processing:
  use_gpu: true
```

---

## Configuration Deep Dive

Most important settings in `config.yaml`:

```yaml
models:
  vision_model: "qwen2.5vl:7b"   # MUST support images
  reason_model: "qwen2.5vl:7b"   # Can be text-only (gemma3:12b)

pdf_processing:
  dpi: 150                       # 75=fast, 150=balanced, 300=best quality

embeddings:
  top_k: 5                       # More = slower but better examples

ollama:
  timeout: 300                   # Increase if getting timeouts
  max_retries: 3                 # Max JSON parse attempts
```

---

## Getting Help

1. **Debug mode**: `python main.py --debug`
2. **Check logs**: Look for ERROR or WARNING messages
3. **Verify setup**: 
   - `ollama list` (models?)
   - `curl http://localhost:11434/api/tags` (Ollama running?)
   - `ls tests_dataset/first_test/` (data present?)

---

## Data Organization

```
tests_dataset/
├── Good_examples/      ← PDFs of correct TEs (KEEP)
├── Bad_examples/       ← PDFs of artifacts (REMOVE)
├── Trim_examples/      ← PDFs of chimeric TEs (TRIM)
└── first_test/         ← PDFs to classify (?)
```

The system learns from Good/Bad/Trim and classifies first_test.

---

**Ready? Run:** `python main.py`
