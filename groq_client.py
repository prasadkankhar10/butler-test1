import json
import sys
import requests
import logging
from pathlib import Path
from typing import Optional
from key_manager import key_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("groq_client")

API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.3-70b-versatile"

class GroqClient:
    def __init__(self) -> None:
        pass

    def _get_headers(self, api_key: str) -> dict:
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def chat(
        self,
        prompt: str,
        system: str = "You are a component of Butler OS, a personal AI assistant.",
        model: str = DEFAULT_MODEL,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        json_mode: bool = False
    ) -> str:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        # Try multiple keys if needed
        max_retries = 3
        for attempt in range(max_retries):
            api_key = key_manager.get_groq_key()
            if not api_key:
                raise ValueError("No Groq API keys available")

            try:
                resp = requests.post(
                    API_URL,
                    headers=self._get_headers(api_key),
                    json=payload,
                    timeout=30
                )
                
                if resp.status_code == 429:
                    key_manager.mark_groq_limited(api_key)
                    continue
                    
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    key_manager.mark_groq_limited(api_key)
                    continue
                raise
            except Exception as e:
                logger.error(f"Groq API Error on attempt {attempt+1}: {e}")
                if attempt == max_retries - 1:
                    raise
        
        raise Exception("Failed to get response from Groq after multiple rotations")

    def chat_json(
        self,
        prompt: str,
        system: str = "Return ONLY valid JSON.",
        model: str = DEFAULT_MODEL,
    ) -> dict:
        raw = self.chat(prompt, system=system, model=model, json_mode=True, temperature=0.1)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            import re
            clean = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
            return json.loads(clean)

client = GroqClient()
