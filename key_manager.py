import json
import time
import threading
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR = _get_base_dir()
CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

class KeyPool:
    def __init__(self, keys: List[str], cooldown_seconds: int = 65):
        self.keys = keys
        self.cooldown_seconds = cooldown_seconds
        self.cooldowns: Dict[str, float] = {key: 0.0 for key in keys}
        self.current_index = 0
        self._lock = threading.Lock()

    def get_key(self) -> Optional[str]:
        with self._lock:
            if not self.keys:
                return None
            
            # Try to find an available key starting from current_index
            start_index = self.current_index
            now = time.time()
            
            while True:
                key = self.keys[self.current_index]
                if now >= self.cooldowns[key]:
                    return key
                
                # Move to next
                self.current_index = (self.current_index + 1) % len(self.keys)
                
                # If we've looped back to start, all keys are in cooldown
                if self.current_index == start_index:
                    # Return the key that will be available soonest
                    soonest_key = min(self.keys, key=lambda k: self.cooldowns[k])
                    wait_time = self.cooldowns[soonest_key] - now
                    if wait_time > 0:
                        print(f"[KeyManager] ⏳ All keys rate-limited. Waiting {wait_time:.1f}s for next available key...")
                        time.sleep(wait_time)
                    return soonest_key

    def mark_rate_limited(self, key: str):
        with self._lock:
            if key in self.keys:
                print(f"[KeyManager] ⚠️ Key {key[:8]}... rate-limited. Cooling down for {self.cooldown_seconds}s.")
                self.cooldowns[key] = time.time() + self.cooldown_seconds
                # Move index to next one to avoid hitting the same one again immediately
                if self.keys[self.current_index] == key:
                    self.current_index = (self.current_index + 1) % len(self.keys)

class APIKeyManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(APIKeyManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.pools: Dict[str, KeyPool] = {}
        self.load_keys()
        self._initialized = True

    def load_keys(self):
        try:
            if not CONFIG_PATH.exists():
                print(f"[KeyManager] ❌ Config not found at {CONFIG_PATH}")
                return

            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Support both single strings and lists for backward compatibility
            def to_list(val) -> List[str]:
                if isinstance(val, list):
                    return [str(v).strip() for v in val if v]
                if isinstance(val, str) and val.strip():
                    return [val.strip()]
                return []

            gemini_keys = to_list(data.get("gemini_api_key") or data.get("gemini_api_keys"))
            groq_keys = to_list(data.get("groq_api_key") or data.get("groq_api_keys"))

            self.pools["gemini"] = KeyPool(gemini_keys)
            self.pools["groq"] = KeyPool(groq_keys)
            
            print(f"[KeyManager] 🔐 Loaded {len(gemini_keys)} Gemini keys and {len(groq_keys)} Groq keys.")

        except Exception as e:
            print(f"[KeyManager] ⚠️ Error loading keys: {e}")

    def get_gemini_key(self) -> str:
        key = self.pools.get("gemini").get_key() if "gemini" in self.pools else None
        return key or ""

    def mark_gemini_limited(self, key: str):
        if "gemini" in self.pools:
            self.pools["gemini"].mark_rate_limited(key)

    def get_groq_key(self) -> str:
        key = self.pools.get("groq").get_key() if "groq" in self.pools else None
        return key or ""

    def mark_groq_limited(self, key: str):
        if "groq" in self.pools:
            self.pools["groq"].mark_rate_limited(key)

    def get_os_system(self) -> str:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f).get("os_system", "windows")
        except:
            return "windows"

key_manager = APIKeyManager()
