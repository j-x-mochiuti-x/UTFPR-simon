"""
Utility functions for the TE classification system.
"""

import os
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

logger = logging.getLogger(__name__)


def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to config.yaml
    
    Returns:
        Configuration dictionary
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    logger.info(f"Loaded configuration from {config_path}")
    return config


def get_full_path(base_dir: str, relative_path: str) -> Path:
    """
    Get full path combining base_dir and relative path.
    
    Args:
        base_dir: Base directory from config
        relative_path: Relative path from config
    
    Returns:
        Full Path object
    """
    full_path = Path(base_dir) / relative_path
    return full_path


def create_directories(config: Dict[str, Any]) -> None:
    """
    Create necessary directories from config.
    
    Args:
        config: Configuration dictionary
    """
    # Create cache directories
    cache_desc_dir = Path(config['cache']['descriptions_dir'])
    cache_desc_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Created cache directory: {cache_desc_dir}")
    
    # Create vectordb directory
    vectordb_dir = Path(config['vectordb']['persist_directory'])
    vectordb_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Created vectordb directory: {vectordb_dir}")
    
    # Create output directory if needed
    output_file = Path(config['output']['results_file'])
    output_file.parent.mkdir(parents=True, exist_ok=True)
    logger.info(f"Created output directory: {output_file.parent}")


def load_processed_list(processed_file: str) -> set:
    """
    Load list of already-processed PDF stems.
    
    Args:
        processed_file: Path to processed.json
    
    Returns:
        Set of processed PDF stems
    """
    if not os.path.exists(processed_file):
        return set()
    
    try:
        with open(processed_file, 'r') as f:
            data = json.load(f)
            stems = set(data.get('processed_stems', []))
            logger.info(f"Loaded {len(stems)} processed PDF stems")
            return stems
    except Exception as e:
        logger.warning(f"Failed to load processed list: {e}")
        return set()


def save_processed_list(processed_file: str, stems: set) -> None:
    """
    Save list of processed PDF stems.
    
    Args:
        processed_file: Path to processed.json
        stems: Set of PDF stems
    """
    Path(processed_file).parent.mkdir(parents=True, exist_ok=True)
    with open(processed_file, 'w') as f:
        json.dump({'processed_stems': sorted(list(stems))}, f, indent=2)
    logger.info(f"Saved {len(stems)} processed stems")


def load_description(stem: str, cache_dir: str) -> Optional[Dict[str, Any]]:
    """
    Load cached visual description for a PDF.
    
    Args:
        stem: PDF filename stem
        cache_dir: Cache descriptions directory
    
    Returns:
        Description dictionary or None
    """
    desc_file = Path(cache_dir) / f"{stem}.json"
    if not desc_file.exists():
        return None
    
    try:
        with open(desc_file, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load description for {stem}: {e}")
        return None


def save_description(stem: str, description: Dict[str, Any], cache_dir: str) -> None:
    """
    Save visual description to cache.
    
    Args:
        stem: PDF filename stem
        description: Description dictionary
        cache_dir: Cache descriptions directory
    """
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    desc_file = Path(cache_dir) / f"{stem}.json"
    with open(desc_file, 'w') as f:
        json.dump(description, f, indent=2)


def setup_logging(config: Dict[str, Any]) -> None:
    """
    Configure logging based on config.
    
    Args:
        config: Configuration dictionary
    """
    log_config = config.get('logging', {})
    logging.basicConfig(
        level=getattr(logging, log_config.get('level', 'INFO')),
        format=log_config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    logger.info("Logging configured")


def get_pdf_files(folder_path: Path) -> List[Path]:
    """
    Get all PDF files from a folder recursively.
    
    Args:
        folder_path: Path to folder
    
    Returns:
        List of PDF Path objects
    """
    pdf_files = list(folder_path.glob('**/*.pdf'))
    logger.info(f"Found {len(pdf_files)} PDF files in {folder_path}")
    return sorted(pdf_files)


def check_device() -> str:
    """
    Check if GPU is available.
    
    Returns:
        'cuda' if GPU available, 'cpu' otherwise
    """
    try:
        import torch
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        if device == 'cuda':
            logger.info(f"GPU available: {torch.cuda.get_device_name(0)}")
        else:
            logger.info("Running on CPU")
        return device
    except ImportError:
        logger.info("PyTorch not available, using CPU")
        return 'cpu'
