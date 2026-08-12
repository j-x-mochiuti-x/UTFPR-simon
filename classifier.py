"""
Classifier module - uses LLM to make final TE classification decisions.
"""

import logging
import json
import time
from typing import Dict, Any, List
import requests

from prompts import format_examples_for_prompt, format_current_description

logger = logging.getLogger(__name__)

# Valid classification decisions
VALID_DECISIONS = {'KEEP', 'REMOVE', 'TRIM'}


class TEClassifier:
    """Classify TE elements using LLM reasoning."""
    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434",
        timeout: int = 300,
        ollama_params: Dict[str, Any] | None = None
    ):
        """
        Initialize classifier.

        Args:
            model: Reasoning model name
            base_url: Ollama API base URL
            timeout: Request timeout in seconds (must be positive)
            ollama_params: dict with inference params (temperature, top_p, top_k, seed, etc.)
        Raises:
            ValueError: If timeout is not positive
            ConnectionError: If cannot connect to Ollama
        """
        if timeout <= 0:
            raise ValueError(f"timeout must be positive, got {timeout}")

        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.ollama_params = ollama_params or {}

        # Test connection on init
        self._test_connection()
        logger.info(f"TEClassifier initialized for model={self.model} with ollama_params={self.ollama_params}")

    def _test_connection(self) -> None:
        """Test connection to Ollama at initialization."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                logger.info(f"Connected to Ollama classifier at {self.base_url}")
            else:
                raise ConnectionError(f"Ollama returned status {response.status_code}")
        except Exception as e:
            logger.error(f"Failed to connect to Ollama at {self.base_url}: {e}")
            raise ConnectionError(f"Cannot connect to Ollama: {e}") from e
    
    def classify(
        self,
        current_description: Dict[str, Any],
        similar_examples: Dict[str, List[Dict[str, Any]]],
        expert_prompt: str,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        Classify a TE element using expert LLM reasoning.
        
        Args:
            current_description: Visual description of unknown element
            similar_examples: Retrieved similar examples by class, e.g.:
                {
                    'KEEP': [{'description': {...}, 'file_path': '...'}, ...],
                    'REMOVE': [...],
                    'TRIM': [...]
                }
            expert_prompt: Expert decision prompt template with placeholders
            max_retries: Maximum retry attempts for LLM calls and JSON parsing
        
        Returns:
            Classification result dict with keys:
            {
                'decision': str ('KEEP', 'REMOVE', or 'TRIM'),
                'confidence': float (0.0 to 1.0),
                'reasoning': str
            }
        """
        # Format prompt with current description and examples
        prompt = self._format_prompt(
            current_description,
            similar_examples,
            expert_prompt
        )
        
        # Try to get LLM response with retries
        response_text = self._call_llm_with_retries(prompt, max_retries)
        
        if not response_text:
            logger.error("Failed to get LLM response after all retries")
            return self._get_error_result("no_llm_response")
        
        # Parse and validate JSON response
        result = self._parse_json_response(response_text, max_retries)
        
        return result
    
    def _call_llm_with_retries(self, prompt: str, max_retries: int) -> str:
        """
        Call LLM via Ollama with exponential backoff retry.

        Args:
            prompt: Input prompt
            max_retries: Maximum retry attempts

        Returns:
            LLM response text, or empty string if all retries fail
        """
        for attempt in range(max_retries):
            try:
                # Build inference options. IMPORTANT: temperature/top_p/top_k/seed
                # must live INSIDE "options" — the Ollama /api/generate endpoint
                # silently ignores these fields if placed at the top level of the
                # payload, which previously made temperature=0 have no effect.
                options = {"num_ctx": 8192}

                if self.ollama_params:
                    if 'temperature' in self.ollama_params:
                        options['temperature'] = float(self.ollama_params['temperature'])
                    if 'top_p' in self.ollama_params:
                        options['top_p'] = float(self.ollama_params['top_p'])
                    if 'top_k' in self.ollama_params and self.ollama_params['top_k'] is not None:
                        options['top_k'] = int(self.ollama_params['top_k'])
                    if 'seed' in self.ollama_params and self.ollama_params['seed'] is not None:
                        options['seed'] = int(self.ollama_params['seed'])

                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": options
                }

                logger.debug(f"Sending classifier request attempt={attempt+1} options={options}")

                response = requests.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                    timeout=self.timeout
                )

                status = response.status_code
                logger.debug(f"Ollama classifier response status={status} attempt={attempt+1}")

                if status != 200:
                    logger.warning(f"LLM attempt {attempt + 1}/{max_retries}: HTTP {status}")
                    if attempt < max_retries - 1:
                        time.sleep(2 ** attempt)
                    continue

                # Robust extraction of response text
                response_text = ""
                try:
                    j = response.json()
                    response_text = j.get("response") or (j.get("message") and j["message"].get("content")) or json.dumps(j)
                except Exception:
                    response_text = response.text or ""
                response_text = str(response_text).strip()

                logger.debug(f"LLM response received (attempt {attempt + 1}) length={len(response_text)}")
                return response_text

            except requests.Timeout:
                logger.warning(f"LLM attempt {attempt + 1}/{max_retries}: Timeout (>{self.timeout}s)")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                continue
            except Exception as e:
                logger.warning(f"LLM attempt {attempt + 1}/{max_retries}: {type(e).__name__}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                continue

        return ""

    def _parse_json_response(self, response_text: str, max_retries: int) -> Dict[str, Any]:
        """
        Parse JSON from LLM response with multiple fallback strategies.
        
        Attempts:
        1. Direct JSON parse
        2. Extract JSON block from text (find {...})
        3. Return error result if all attempts fail
        
        Args:
            response_text: Raw LLM response
            max_retries: Maximum parse attempts before giving up
        
        Returns:
            Parsed and validated classification result
        """
        for attempt in range(max_retries):
            # Strategy 1: Try direct parsing
            try:
                parsed = json.loads(response_text)
                if self._validate_classification(parsed):
                    logger.info(f"Classification JSON parsed successfully")
                    return parsed
            except json.JSONDecodeError:
                pass
            
            # Strategy 2: Extract JSON block from response text
            try:
                json_start = response_text.find('{')
                json_end = response_text.rfind('}') + 1
                
                if json_start >= 0 and json_end > json_start:
                    json_str = response_text[json_start:json_end]
                    parsed = json.loads(json_str)
                    if self._validate_classification(parsed):
                        logger.info(f"Classification JSON extracted and parsed successfully")
                        return parsed
            except (json.JSONDecodeError, ValueError):
                pass
            
            # Log progress and wait before retry
            if attempt < max_retries - 1:
                logger.warning(f"JSON parse attempt {attempt + 1}/{max_retries} failed, retrying...")
                time.sleep(1)
        
        logger.error(f"Failed to parse valid classification JSON after {max_retries} attempts")
        return self._get_error_result("json_parse_error")
    
    def _validate_classification(self, result: Dict[str, Any]) -> bool:
        """
        Validate classification result structure and values.
        
        Ensures:
        - All required keys present (decision, confidence, reasoning)
        - Decision is valid (KEEP, REMOVE, or TRIM)
        - Confidence is numeric and within [0.0, 1.0]
        - Clamps out-of-range confidence to valid range with logging
        
        Args:
            result: Result dictionary to validate
        
        Returns:
            True if valid (after fixing any out-of-range confidence)
        """
        required_keys = {'decision', 'confidence', 'reasoning'}
        
        # Check all required keys present
        if not all(key in result for key in required_keys):
            missing = required_keys - set(result.keys())
            logger.warning(f"Classification missing required keys: {missing}")
            return False
        
        # Validate decision value
        if result['decision'] not in VALID_DECISIONS:
            logger.warning(f"Invalid decision '{result['decision']}', expected one of {VALID_DECISIONS}")
            return False
        
        # Validate and clamp confidence
        if not isinstance(result['confidence'], (int, float)):
            logger.warning(f"Confidence is not numeric: {type(result['confidence'])}")
            return False
        
        original_confidence = result['confidence']
        if not 0.0 <= result['confidence'] <= 1.0:
            result['confidence'] = min(1.0, max(0.0, result['confidence']))
            logger.warning(f"Clamped confidence from {original_confidence} to {result['confidence']}")
        
        return True
    
    def _format_prompt(
        self,
        current_description: Dict[str, Any],
        similar_examples: Dict[str, List[Dict[str, Any]]],
        expert_prompt: str
    ) -> str:
        """
        Format expert decision prompt with current element and similar examples.
        
        Args:
            current_description: Element description from vision model
            similar_examples: Similar examples retrieved from vector store, grouped by class
            expert_prompt: Prompt template with placeholders:
                - {current_description}
                - {keep_examples}
                - {remove_examples}
                - {trim_examples}
        
        Returns:
            Formatted prompt ready for LLM
        
        Raises:
            KeyError: If required template placeholders missing
        """
        current_text = format_current_description(current_description)
        keep_text = format_examples_for_prompt(similar_examples.get('KEEP', []), 'KEEP')
        remove_text = format_examples_for_prompt(similar_examples.get('REMOVE', []), 'REMOVE')
        trim_text = format_examples_for_prompt(similar_examples.get('TRIM', []), 'TRIM')
        
        try:
            prompt = expert_prompt.format(
                current_description=current_text,
                keep_examples=keep_text,
                remove_examples=remove_text,
                trim_examples=trim_text
            )
            return prompt
        except KeyError as e:
            logger.error(f"Expert prompt missing template placeholder: {e}")
            raise
    
    def _get_error_result(self, error_type: str) -> Dict[str, Any]:
        """
        Get error classification result with context.
        
        Args:
            error_type: Type of error (e.g., 'json_parse_error', 'no_llm_response', 'no_connection')
        
        Returns:
            Safe default classification with REMOVE decision
        """
        error_messages = {
            "json_parse_error": "failed to parse LLM response as JSON after retries",
            "no_llm_response": "failed to get response from LLM after retries",
            "no_connection": "could not connect to Ollama",
        }
        
        reasoning = error_messages.get(error_type, f"unknown error: {error_type}")
        
        return {
            "decision": "REMOVE",
            "confidence": 0.0,
            "reasoning": reasoning
        }
