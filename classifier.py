"""
Classifier module - uses LLM to make final TE classification decisions.
"""

import logging
import json
import time
from typing import Dict, Any, List
import requests

logger = logging.getLogger(__name__)


class TEClassifier:
    """Classify TE elements using LLM reasoning."""
    
    def __init__(self, model: str, base_url: str = "http://localhost:11434", timeout: int = 300):
        """
        Initialize classifier.
        
        Args:
            model: Reasoning model name
            base_url: Ollama API base URL
            timeout: Request timeout in seconds
        """
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
    
    def classify(
        self,
        current_description: Dict[str, Any],
        similar_examples: Dict[str, List[Dict[str, Any]]],
        expert_prompt: str,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        Classify a TE element.
        
        Args:
            current_description: Visual description of unknown element
            similar_examples: Retrieved similar examples by class
            expert_prompt: Expert decision prompt template
            max_retries: Maximum retry attempts for JSON parsing
        
        Returns:
            Classification result with decision, confidence, and reasoning
        """
        # Format prompt
        prompt = self._format_prompt(
            current_description,
            similar_examples,
            expert_prompt
        )
        
        # Try to get LLM response
        response_text = None
        for attempt in range(max_retries):
            try:
                response_text = self._call_llm(prompt, attempt, max_retries)
                if response_text:
                    break
            except Exception as e:
                logger.warning(f"LLM call attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
        
        if not response_text:
            logger.error("Failed to get LLM response after retries")
            return self._get_error_result()
        
        # Try to parse JSON
        result = self._parse_json_response(response_text, max_retries)
        
        return result
    
    def _call_llm(self, prompt: str, attempt: int, max_retries: int) -> str:
        """
        Call LLM via Ollama.
        
        Args:
            prompt: Input prompt
            attempt: Current attempt number
            max_retries: Total retry attempts
        
        Returns:
            LLM response text
        """
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                raise Exception(f"HTTP {response.status_code}")
            
            result = response.json()
            response_text = result.get('response', '').strip()
            
            logger.debug(f"LLM response received (attempt {attempt + 1})")
            return response_text
            
        except requests.Timeout:
            raise Exception("Request timeout")
        except Exception as e:
            raise e
    
    def _parse_json_response(self, response_text: str, max_retries: int) -> Dict[str, Any]:
        """
        Parse JSON from LLM response with retry logic.
        
        Args:
            response_text: Raw LLM response
            max_retries: Maximum retry attempts
        
        Returns:
            Parsed classification result
        """
        for attempt in range(max_retries):
            try:
                # Try direct parsing
                parsed = json.loads(response_text)
                if self._validate_classification(parsed):
                    logger.info(f"JSON parsed successfully")
                    return parsed
            except json.JSONDecodeError:
                pass
            
            try:
                # Try to extract JSON from response
                json_start = response_text.find('{')
                json_end = response_text.rfind('}') + 1
                
                if json_start >= 0 and json_end > json_start:
                    json_str = response_text[json_start:json_end]
                    parsed = json.loads(json_str)
                    if self._validate_classification(parsed):
                        logger.info(f"JSON extracted and parsed successfully")
                        return parsed
            except (json.JSONDecodeError, ValueError):
                pass
            
            if attempt < max_retries - 1:
                logger.warning(f"JSON parse attempt {attempt + 1} failed, retrying...")
                time.sleep(1)
            else:
                logger.error(f"Failed to parse JSON after {max_retries} attempts")
        
        return self._get_error_result()
    
    def _validate_classification(self, result: Dict[str, Any]) -> bool:
        """
        Validate classification result structure.
        
        Args:
            result: Result dictionary
        
        Returns:
            True if valid
        """
        required_keys = {'decision', 'confidence', 'reasoning'}
        if not all(key in result for key in required_keys):
            return False
        
        if result['decision'] not in ['KEEP', 'REMOVE', 'TRIM']:
            return False
        
        if not isinstance(result['confidence'], (int, float)):
            return False
        
        if not 0.0 <= result['confidence'] <= 1.0:
            result['confidence'] = min(1.0, max(0.0, result['confidence']))
        
        return True
    
    def _format_prompt(
        self,
        current_description: Dict[str, Any],
        similar_examples: Dict[str, List[Dict[str, Any]]],
        expert_prompt: str
    ) -> str:
        """
        Format expert decision prompt.
        
        Args:
            current_description: Element description
            similar_examples: Similar examples by class
            expert_prompt: Prompt template
        
        Returns:
            Formatted prompt
        """
        from prompts import format_examples_for_prompt, format_current_description
        
        current_text = format_current_description(current_description)
        keep_text = format_examples_for_prompt(similar_examples.get('KEEP', []), 'KEEP')
        remove_text = format_examples_for_prompt(similar_examples.get('REMOVE', []), 'REMOVE')
        trim_text = format_examples_for_prompt(similar_examples.get('TRIM', []), 'TRIM')
        
        prompt = expert_prompt.format(
            current_description=current_text,
            keep_examples=keep_text,
            remove_examples=remove_text,
            trim_examples=trim_text
        )
        
        return prompt
    
    def _get_error_result(self) -> Dict[str, Any]:
        """Get error classification result."""
        return {
            "decision": "REMOVE",
            "confidence": 0.0,
            "reasoning": "parse error after 3 attempts"
        }
