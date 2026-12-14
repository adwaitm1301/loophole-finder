"""Ask a local model through Ollama, and save every answer."""

import json
import time
import urllib.request
from pathlib import Path

URL = "http://localhost:11434/api/chat"


def send(request, tries=4):
    """A local model can stall (or the laptop can sleep), so try again."""
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(URL, request.encode(), timeout=600) as reply:
                return json.load(reply)["message"]["content"]
        except OSError as error:
            if attempt == tries:
                raise
            print(f"model did not answer ({error}), try {attempt + 1}", flush=True)
            time.sleep(30)


class LLM:
    def __init__(self, model, cache_path):
        self.model = model
        self.path = Path(cache_path)
        self.cache = json.loads(self.path.read_text("utf-8")) if self.path.exists() else {}

    def ask(self, messages, temperature=0.0, seed=0):
        request = json.dumps({
            "model": self.model, "messages": messages, "stream": False, "think": False,
            "format": "json", "keep_alive": "30m",
            "options": {"temperature": temperature, "seed": seed,
                        "num_predict": 900, "num_ctx": 4096},
        })
        if request not in self.cache:
            self.cache[request] = send(request)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.cache, indent=0), "utf-8")
        return self.cache[request]
