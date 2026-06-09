"""
Vision analysis module - uses Ollama to analyze TE PDF images.
"""

import logging
import json
import base64
import time
from typing import Dict, Any, List
import requests

logger = logging.getLogger(__name__)


class VisionAnalyzer:
    """Analyze TE images using Ollama vision model."""
    
    def __init__(self, model: str, base_url: str = "http://localhost:11434", timeout: int = 300):
        """
        Initialize vision analyzer.
        
        Args:
            model: Vision model name (must support image input)
            base_url: Ollama API base URL
            timeout: Request timeout in seconds
        """
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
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
        """
        Encode image bytes to base64.
        
        Args:
            image_bytes: Raw image data
        
        Returns:
            Base64-encoded image string
        """
        return base64.b64encode(image_bytes).decode('utf-8')
    
    def analyze_image(self, image_bytes: bytes, prompt: str, max_retries: int = 3) -> Dict[str, Any]:
        """
        Analyze single image and extract structured description.
        
        Args:
            image_bytes: Raw image data
            prompt: Analysis prompt
            max_retries: Number of retry attempts
        
        Returns:
            Parsed JSON response as dictionary
        """
        encoded_image = self._encode_image(image_bytes)
        
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "images": [encoded_image],
                        "stream": False
                    },
                    timeout=self.timeout
                )
                
                if response.status_code != 200:
                    logger.warning(f"Attempt {attempt + 1}/{max_retries}: Status {response.status_code}")
                    if attempt < max_retries - 1:
                        time.sleep(2 ** attempt)
                    continue
                
                result = response.json()
                response_text = result.get('response', '').strip()
                
                # Try to parse JSON from response
                try:
                    parsed = json.loads(response_text)
                    logger.info("Successfully analyzed image")
                    return parsed
                except json.JSONDecodeError:
                    # Try to extract JSON from response
                    json_start = response_text.find('{')
                    json_end = response_text.rfind('}') + 1
                    if json_start >= 0 and json_end > json_start:
                        try:
                            parsed = json.loads(response_text[json_start:json_end])
                            logger.info("Successfully extracted JSON from response")
                            return parsed
                        except json.JSONDecodeError:
                            pass
                    
                    logger.warning(f"Failed to parse JSON response on attempt {attempt + 1}")
                    if attempt < max_retries - 1:
                        time.sleep(2 ** attempt)
                        continue
                    
                    # Return a structured default response on final failure
                    logger.error("Failed to get valid JSON after retries")
                    return self._get_default_description()
            
            except requests.Timeout:
                logger.warning(f"Timeout on attempt {attempt + 1}/{max_retries}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                continue
            except Exception as e:
                logger.error(f"Error analyzing image (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                continue
        
        logger.error("Failed to analyze image after all retries")
        return self._get_default_description()
    
    def analyze_pdf_images(self, image_bytes_list: List[bytes], prompt: str) -> Dict[str, Any]:
        """
        Analyze multiple images from a PDF and combine descriptions.
        
        Args:
            image_bytes_list: List of raw image data
            prompt: Analysis prompt
        
        Returns:
            Combined analysis dictionary
        """
        all_descriptions = []
        
        for i, image_bytes in enumerate(image_bytes_list):
            logger.debug(f"Analyzing image {i + 1}/{len(image_bytes_list)}")
            desc = self.analyze_image(image_bytes, prompt)
            all_descriptions.append(desc)
        
        # Combine descriptions (use first page as primary)
        combined = all_descriptions[0] if all_descriptions else self._get_default_description()
        
        if len(all_descriptions) > 1:
            combined['additional_pages'] = len(all_descriptions) - 1
        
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
            "signals": ["analysis_failed"]
        }
