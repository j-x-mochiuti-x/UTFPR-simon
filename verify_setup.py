"""
Verification script to check system readiness for TE classification.
"""

import sys
import subprocess
from pathlib import Path

def check_python_version():
    """Check Python version."""
    print("✓ Python Version Check")
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    if sys.version_info.major >= 3 and sys.version_info.minor >= 8:
        print(f"  Python {version} - OK\n")
        return True
    else:
        print(f"  Python {version} - FAILED (requires 3.8+)\n")
        return False

def check_data_directories():
    """Check required data directories."""
    print("✓ Data Directories Check")
    base = Path("tests_dataset")
    required = ["Good_examples", "Bad_examples", "Trim_examples", "first_test"]
    
    all_ok = True
    for folder in required:
        path = base / folder
        if path.exists():
            pdf_count = len(list(path.glob("*.pdf")))
            print(f"  {folder}: OK ({pdf_count} PDFs)")
        else:
            print(f"  {folder}: MISSING")
            all_ok = False
    print()
    return all_ok

def check_python_packages():
    """Check required Python packages."""
    print("✓ Python Packages Check")
    required = {
        'yaml': 'PyYAML',
        'requests': 'requests',
        'tqdm': 'tqdm',
        'fitz': 'PyMuPDF',
        'chromadb': 'chromadb',
        'sentence_transformers': 'sentence-transformers',
        'torch': 'torch',
        'numpy': 'numpy'
    }
    
    missing = []
    for module, package in required.items():
        try:
            __import__(module)
            print(f"  {package}: OK")
        except ImportError:
            print(f"  {package}: MISSING")
            missing.append(package)
    print()
    
    if missing:
        print(f"  ⚠ Install missing packages:")
        print(f"    pip install {' '.join(missing)}")
        print()
        return False
    return True

def check_ollama():
    """Check Ollama connection."""
    print("✓ Ollama Connection Check")
    try:
        result = subprocess.run(
            ["curl", "-s", "http://localhost:11434/api/tags"],
            capture_output=True,
            timeout=5
        )
        if result.returncode == 0:
            print("  Ollama Server: OK")
            print()
            return True
        else:
            print("  Ollama Server: FAILED TO CONNECT")
            print("  Start Ollama with: ollama serve\n")
            return False
    except Exception as e:
        print(f"  Ollama Server: ERROR ({e})")
        print("  Start Ollama with: ollama serve\n")
        return False

def check_models():
    """Check Ollama models."""
    print("✓ Ollama Models Check")
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            data = response.json()
            models = {m['name'].split(':')[0] for m in data.get('models', [])}
            
            required = {'qwen2.5vl', 'gemma3', 'qwen2.5vl'}
            found = models & required
            
            print(f"  Available models: {', '.join(sorted(models)) if models else 'None'}")
            
            if 'qwen2.5vl' in models:
                print("  Vision model (qwen2.5vl): OK")
            else:
                print("  Vision model: MISSING")
                print("    Run: ollama pull qwen2.5vl:7b")
            
            if 'gemma3' in models:
                print("  Reasoning model (gemma3): OK")
            else:
                print("  Reasoning model: MISSING (optional)")
                print("    Run: ollama pull gemma3:12b")
            
            print()
            return 'qwen2.5vl' in models
        else:
            print("  Failed to get models\n")
            return False
    except Exception as e:
        print(f"  Error checking models: {e}\n")
        return False

def check_config():
    """Check config file."""
    print("✓ Configuration File Check")
    config_file = Path("config.yaml")
    if config_file.exists():
        print(f"  config.yaml: OK\n")
        return True
    else:
        print(f"  config.yaml: MISSING\n")
        return False

def check_gpu():
    """Check GPU availability."""
    print("✓ GPU Check")
    try:
        import torch
        if torch.cuda.is_available():
            device_name = torch.cuda.get_device_name(0)
            gpu_mem = torch.cuda.get_device_properties(0).total_memory / 1e9
            print(f"  GPU: {device_name}")
            print(f"  Memory: {gpu_mem:.1f} GB")
        else:
            print("  GPU: Not available (will use CPU)")
        print()
        return True
    except ImportError:
        print("  GPU: PyTorch not available\n")
        return False

def main():
    """Run all checks."""
    print("\n" + "="*60)
    print("TE CLASSIFICATION SYSTEM - SETUP VERIFICATION")
    print("="*60 + "\n")
    
    checks = [
        ("Python Version", check_python_version),
        ("Data Directories", check_data_directories),
        ("Configuration", check_config),
        ("Python Packages", check_python_packages),
        ("Ollama Connection", check_ollama),
        ("Ollama Models", check_models),
        ("GPU/CUDA", check_gpu),
    ]
    
    results = {}
    for name, check_func in checks:
        try:
            results[name] = check_func()
        except Exception as e:
            print(f"✗ {name} - Error: {e}\n")
            results[name] = False
    
    print("="*60)
    print("SUMMARY")
    print("="*60)
    
    critical = ["Python Version", "Configuration", "Python Packages", "Ollama Connection", "Ollama Models"]
    
    all_passed = True
    for name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        is_critical = " (CRITICAL)" if name in critical else ""
        print(f"{status}: {name}{is_critical}")
        if not passed and name in critical:
            all_passed = False
    
    print("="*60)
    
    if all_passed:
        print("\n✓ System is ready! Run: python main.py\n")
        return 0
    else:
        print("\n✗ Some checks failed. Please fix issues above.\n")
        return 1

if __name__ == '__main__':
    sys.exit(main())
