"""
Installation helper script for TE Classification System.
Handles different OS and GPU configurations.
"""

import os
import sys
import subprocess
import platform

def print_header(text):
    """Print formatted header."""
    print("\n" + "="*60)
    print(text)
    print("="*60 + "\n")

def run_command(cmd, description=""):
    """Run command and report status."""
    if description:
        print(f"→ {description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True)
        print(f"  ✓ Success\n")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  ✗ Failed: {e}\n")
        return False

def install_dependencies_cpu():
    """Install dependencies for CPU."""
    print_header("Installing Dependencies (CPU)")
    
    commands = [
        ("pip install --upgrade pip", "Upgrading pip"),
        ("pip install PyYAML requests tqdm PyMuPDF", "Installing core packages"),
        ("pip install chromadb sentence-transformers", "Installing AI packages"),
        ("pip install torch numpy scikit-learn --index-url https://download.pytorch.org/whl/cpu", 
         "Installing PyTorch (CPU)"),
    ]
    
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            print("⚠ Some packages may have failed to install")
    
    print_header("CPU Installation Complete")

def install_dependencies_gpu():
    """Install dependencies with CUDA support."""
    print_header("Installing Dependencies (GPU - CUDA)")
    
    commands = [
        ("pip install --upgrade pip", "Upgrading pip"),
        ("pip install PyYAML requests tqdm PyMuPDF", "Installing core packages"),
        ("pip install chromadb sentence-transformers", "Installing AI packages"),
        ("pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118",
         "Installing PyTorch (CUDA 11.8)"),
        ("pip install numpy scikit-learn", "Installing ML packages"),
    ]
    
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            print("⚠ Some packages may have failed to install")
    
    print_header("GPU Installation Complete")

def check_ollama():
    """Check if Ollama is installed."""
    print_header("Checking Ollama")
    
    try:
        result = subprocess.run("ollama --version", shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✓ Ollama found: {result.stdout.strip()}\n")
            return True
        else:
            print("✗ Ollama not found\n")
            return False
    except Exception as e:
        print(f"✗ Error checking Ollama: {e}\n")
        return False

def suggest_ollama_install():
    """Suggest Ollama installation."""
    system = platform.system()
    print_header("Ollama Installation Required")
    
    if system == "Windows":
        print("Download Ollama for Windows:")
        print("  https://ollama.ai/download/windows")
        print("\nAfter installation, start Ollama:")
        print("  ollama serve")
    elif system == "Darwin":
        print("Download Ollama for macOS:")
        print("  https://ollama.ai/download/mac")
        print("\nAfter installation, start Ollama:")
        print("  ollama serve")
    elif system == "Linux":
        print("Install Ollama on Linux:")
        print("  curl https://ollama.ai/install.sh | sh")
        print("\nStart Ollama:")
        print("  ollama serve")
    
    print()

def setup_virtual_env():
    """Create Python virtual environment."""
    print_header("Setting Up Virtual Environment")
    
    if os.path.exists("venv"):
        print("Virtual environment already exists\n")
        return True
    
    if run_command(f"{sys.executable} -m venv venv", "Creating virtual environment"):
        
        if platform.system() == "Windows":
            activate = "venv\\Scripts\\activate"
        else:
            activate = "source venv/bin/activate"
        
        print(f"Virtual environment created!")
        print(f"Activate it with:")
        print(f"  {activate}\n")
        return True
    
    return False

def download_models():
    """Download required Ollama models."""
    print_header("Downloading Ollama Models")
    
    models = [
        ("qwen2.5vl:7b", "Vision model (multimodal)"),
        ("gemma3:12b", "Reasoning model (optional, better quality)"),
    ]
    
    print("Ensure Ollama is running (ollama serve) in another terminal!\n")
    
    for model, description in models:
        print(f"Downloading {model} ({description})...")
        if run_command(f"ollama pull {model}", f"Pulling {model}"):
            print(f"✓ {model} ready\n")
        else:
            print(f"⚠ Failed to download {model}\n")
    
    print()

def print_next_steps():
    """Print next steps."""
    print_header("Next Steps")
    
    print("1. Activate virtual environment:")
    if platform.system() == "Windows":
        print("   venv\\Scripts\\activate")
    else:
        print("   source venv/bin/activate")
    
    print("\n2. If you haven't already, start Ollama (in another terminal):")
    print("   ollama serve")
    
    print("\n3. Download models:")
    print("   ollama pull qwen2.5vl:7b")
    print("   ollama pull gemma3:12b")
    
    print("\n4. Verify setup:")
    print("   python verify_setup.py")
    
    print("\n5. Run classification:")
    print("   python main.py")
    
    print("\n6. Check results:")
    print("   cat results.csv")
    
    print()

def main():
    """Main installation flow."""
    print_header("TE Classification System - Installation")
    
    # Check Python version
    if sys.version_info < (3, 8):
        print(f"✗ Python 3.8+ required (you have {sys.version_info.major}.{sys.version_info.minor})")
        return 1
    
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}")
    print(f"✓ Platform: {platform.system()}\n")
    
    # Ask about GPU
    print("GPU/CUDA Support?")
    print("1. Yes, I have an NVIDIA GPU with CUDA")
    print("2. No, CPU only")
    choice = input("Select (1-2): ").strip()
    
    use_gpu = choice == "1"
    print()
    
    # Setup virtual environment
    if not setup_virtual_env():
        print("Failed to create virtual environment")
        return 1
    
    # Install dependencies
    if use_gpu:
        install_dependencies_gpu()
    else:
        install_dependencies_cpu()
    
    # Check Ollama
    if check_ollama():
        # Offer to download models
        download = input("Download models now? (requires 'ollama serve' running) [y/n]: ").strip().lower()
        if download == 'y':
            download_models()
    else:
        suggest_ollama_install()
    
    # Print next steps
    print_next_steps()
    
    print("="*60)
    print("Installation Complete!")
    print("="*60)
    
    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nInstallation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        sys.exit(1)
