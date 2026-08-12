"""

Vision analysis module - uses Ollama to analyze TE PDF images.

"""
import logging
import json
import base64
import time
from typing import Dict, Any, List
import requests
import re
from pathlib import Path

logger = logging.getLogger(__name__)

def extract_first_json_block(text: str) -> str:
    """
    Extrai o primeiro bloco {...} de texto que parece JSON.
    Retorna string vazia se não encontrar.
    """
    if not text:
        return ""
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidate = text[start:end+1]
        return candidate
    return ""

class VisionAnalyzer:
    """Analyze TE images using Ollama vision model."""

    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434",
        timeout: int = 300,
        analyze_all_pages: bool = False,
        ollama_params: Dict[str, Any] | None = None
    ):
        """
        Initialize vision analyzer.
        Args:
            model: Vision model name (must support image input)
            base_url: Ollama API base URL
            timeout: Request timeout in seconds
            analyze_all_pages: If True, analyze all PDF pages; if False, only analyze first page (faster)
            ollama_params: dict with inference params (temperature, top_p, top_k, seed, etc.)
        """
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.analyze_all_pages = analyze_all_pages
        self.ollama_params = ollama_params or {}
        logger.info(f"VisionAnalyzer initialized for model={self.model} with ollama_params={self.ollama_params}")
        self._test_connection()

    def _test_connection(self) -> None:
        """Test connection to Ollama."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                logger.info(f"Connected to Ollama at {self.base_url}")
            else:
                raise Exception(f"Ollama returned status {response.status_code}")

        except Exception as e:
            logger.error(f"Failed to connect to Ollama: {e}")
            raise

    def _encode_image(self, image_bytes: bytes) -> str:
        """Encode image bytes to base64."""
        return base64.b64encode(image_bytes).decode('utf-8')

    def analyze_image(self, image_bytes: bytes, prompt: str, max_retries: int = 3, file_id: str = "unknown") -> Dict[str, Any]:
        """
        Analisa uma única imagem e retorna descrição estruturada.
        Args:
            image_bytes: Raw image data
            prompt: Analysis prompt
            max_retries: Number of retry attempts
            file_id: Identifier (normally the PDF stem) used to name debug log files
        """
        encoded_image = self._encode_image(image_bytes)
        for attempt in range(max_retries):
            try:
                                # Build payload with inference params
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "images": [encoded_image],
                    "stream": False,
                    "options": {"num_ctx": 8192}
                }

                # Add inference params if provided
                if self.ollama_params:
                    # map known params into top-level keys expected by Ollama API
                    if 'temperature' in self.ollama_params:
                        payload['temperature'] = float(self.ollama_params['temperature'])
                    if 'top_p' in self.ollama_params:
                        payload['top_p'] = float(self.ollama_params['top_p'])
                    if 'top_k' in self.ollama_params and self.ollama_params['top_k'] is not None:
                        payload['top_k'] = int(self.ollama_params['top_k'])
                    if 'seed' in self.ollama_params and self.ollama_params['seed'] is not None:
                        payload['seed'] = int(self.ollama_params['seed'])

                logger.debug(f"Sending vision request for {file_id} (attempt {attempt+1}) payload_keys={list(payload.keys())}")

                response = requests.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                    timeout=self.timeout
                )             
                status = response.status_code
                logger.debug(f"Ollama response status={status} for {file_id} attempt={attempt+1}")
                response_text = ""
                try:
                    # Alguns endpoints retornam {"response": "..."} ou {"message": {"content": "..."}}
                    j = response.json()
                    # prefer 'response' then 'message.content' then raw text
                    response_text = j.get("response") or (j.get("message") and j["message"].get("content")) or json.dumps(j)
                except Exception:
                    response_text = response.text or ""
                response_text = str(response_text).strip()             

                # Log raw response for debugging
                raw_log_dir = Path("logs/raw_vision_responses")
                raw_log_dir.mkdir(parents=True, exist_ok=True)
                ts = int(time.time() * 1000)

                with open(raw_log_dir / f"{file_id}_attempt{attempt + 1}_{ts}.txt", "w", encoding="utf-8") as fh:
                    fh.write(response_text)

                # Tentar parse direto
                try:
                    parsed = json.loads(response_text)
                    return parsed

                except json.JSONDecodeError:
                    # Tentar extrair bloco JSON
                    candidate = extract_first_json_block(response_text)
                    if candidate:
                        try:
                            parsed = json.loads(candidate)
                            return parsed

                        except json.JSONDecodeError:
                            pass

                # Se falhou, retry com backoff
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue

                # Última tentativa falhou → fallback
                return self._get_default_description()

            except Exception as e:
                logger.error(f"Erro ao analisar imagem (tentativa {attempt + 1}) [{file_id}]: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue

        return self._get_default_description()

    def analyze_pdf_images(self, image_bytes_list: List[bytes], prompt: str, file_id: str = "unknown") -> Dict[str, Any]:
        """
        Analyze images from a PDF and combine descriptions.
        Args:
            image_bytes_list: List of raw image data (one per page)
            prompt: Analysis prompt
            file_id: Identifier (normally the PDF stem) used to name debug log files
        """
        if not image_bytes_list:
            logger.warning(f"Empty image list provided to analyze_pdf_images [{file_id}]")
            return self._get_default_description()

        if self.analyze_all_pages:
            pages_to_analyze = list(range(len(image_bytes_list)))
            logger.info(f"Analyzing all {len(image_bytes_list)} pages (analyze_all_pages=True) [{file_id}]")
        else:
            pages_to_analyze = [0]
            if len(image_bytes_list) > 1:
                logger.debug(f"Analyzing only first page of {len(image_bytes_list)} [{file_id}]")

        all_descriptions = []

        for page_num in pages_to_analyze:
            logger.debug(f"Analyzing page {page_num + 1}/{len(image_bytes_list)} [{file_id}]")
            desc = self.analyze_image(image_bytes_list[page_num], prompt, file_id=file_id)
            all_descriptions.append({'page': page_num, 'description': desc})

        combined = all_descriptions[0]['description'] if all_descriptions else self._get_default_description()
        combined['pages_analyzed'] = len(pages_to_analyze)
        combined['total_pages'] = len(image_bytes_list)

        if len(pages_to_analyze) > 1:
            combined['analysis_includes_multiple_pages'] = True
            logger.debug(f"Combined analysis from {len(pages_to_analyze)} pages [{file_id}]")

        return combined

    def _get_default_description(self) -> Dict[str, Any]:
        """Get default description structure on failure."""
        return {
            "coverage": "Unable to analyze",
            "continuity": "Unable to analyze",
            "terminal_regions": "Unable to analyze",
            "dotplot": "Unable to analyze",
            "protein_domains": "Unable to analyze",
            "truncation_signs": "Unable to analyze",
            "chimerism_signs": "Unable to analyze",
            "overall_quality": "Unable to analyze",
            "confidence": 0.0,
            "signals": ["analysis_failed"],
            "pages_analyzed": 0,
            "total_pages": 0
        }
