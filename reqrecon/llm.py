"""The only file that talks to an AI model.

Everything else calls `ask_json(llm, system, user)`. To use a different AI tool,
write a class with a `_complete(system, user) -> str` method and add it to make_llm().

Providers
---------
manual   No API needed. Writes each prompt to a file; you paste it into your company's
         approved AI chat tool and paste the reply back. Works on any locked-down laptop.
openai   Any endpoint speaking the OpenAI /chat/completions format (many company AI
         gateways and Azure OpenAI do). Configured with environment variables, see below.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path


class LLM:
    """Base class. Adds a response cache, so re-runs are free and reproducible."""

    def __init__(self, cache_dir: str | Path | None = None):
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def complete(self, system: str, user: str) -> str:
        key = hashlib.sha256(f"{system}\n\x00\n{user}".encode()).hexdigest()[:20]
        path = self.cache_dir / f"{key}.txt" if self.cache_dir else None
        if path and path.exists():
            return path.read_text(encoding="utf-8")
        text = self._complete(system, user)
        if path:
            path.write_text(text, encoding="utf-8")
        return text

    def _complete(self, system: str, user: str) -> str:
        raise NotImplementedError


class ManualLLM(LLM):
    """Copy-paste mode for laptops where only a chat UI is approved."""

    def __init__(self, work_dir: str | Path, cache_dir: str | Path | None = None):
        super().__init__(cache_dir)
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.n = 0

    def _complete(self, system: str, user: str) -> str:
        self.n += 1
        prompt = self.work_dir / f"{self.n:02d}_prompt.md"
        response = self.work_dir / f"{self.n:02d}_response.md"
        prompt.write_text(f"{system}\n\n---\n\n{user}\n", encoding="utf-8")
        response.write_text("", encoding="utf-8")
        print(f"\n[manual] Step {self.n}: copy everything in\n    {prompt}\n"
              f"  into your approved AI chat tool, paste its reply into\n    {response}\n  and save.")
        while True:
            input("  Press Enter when saved... ")
            text = response.read_text(encoding="utf-8").strip()
            if text:
                return text
            print("  (the response file is still empty)")


class OpenAICompatibleLLM(LLM):
    """Environment variables:
      REQRECON_URL          full URL, e.g. https://gateway.example.com/v1/chat/completions
      REQRECON_API_KEY      key or token
      REQRECON_MODEL        model / deployment name (leave unset if the URL already picks it)
      REQRECON_AUTH         "bearer" (default) -> Authorization: Bearer <key>
                            "api-key"          -> api-key: <key>   (Azure OpenAI style)
      REQRECON_HEADERS      optional JSON of extra headers, e.g. {"AI-Resource-Group": "default"}
      REQRECON_TEMPERATURE  default 0; set to empty for models that reject temperature
    """

    def __init__(self, cache_dir: str | Path | None = None):
        super().__init__(cache_dir)
        self.url = os.environ.get("REQRECON_URL", "")
        if not self.url:
            raise SystemExit("Set REQRECON_URL first (README: 'Connecting your AI tool').")
        self.model = os.environ.get("REQRECON_MODEL", "")
        self.temperature = os.environ.get("REQRECON_TEMPERATURE", "0")
        self.headers = {"Content-Type": "application/json"}
        key = os.environ.get("REQRECON_API_KEY", "")
        if key:
            if os.environ.get("REQRECON_AUTH", "bearer").lower() == "api-key":
                self.headers["api-key"] = key
            else:
                self.headers["Authorization"] = f"Bearer {key}"
        self.headers.update(json.loads(os.environ.get("REQRECON_HEADERS", "{}")))

    def _complete(self, system: str, user: str) -> str:
        body: dict = {"messages": [{"role": "system", "content": system},
                                   {"role": "user", "content": user}]}
        if self.model:
            body["model"] = self.model
        if self.temperature:
            body["temperature"] = float(self.temperature)
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(),
                                     headers=self.headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as e:
            raise SystemExit(f"AI endpoint returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")
        return data["choices"][0]["message"]["content"]


def make_llm(provider: str, run_dir: str | Path) -> LLM:
    cache = Path(run_dir) / "cache"
    if provider == "manual":
        return ManualLLM(Path(run_dir) / "manual", cache)
    if provider == "openai":
        return OpenAICompatibleLLM(cache)
    raise SystemExit(f"Unknown provider {provider!r}")


def parse_json(text: str):
    """Models wrap JSON in prose or ``` fences. Find the first JSON value and parse it."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        raise ValueError("no JSON found in the reply")
    obj, _ = json.JSONDecoder().raw_decode(text[min(starts):])
    return obj


def ask_json(llm: LLM, system: str, user: str):
    reply = llm.complete(system, user)
    try:
        return parse_json(reply)
    except ValueError as e:  # json.JSONDecodeError is a ValueError
        retry = user + f"\n\nYour previous reply could not be parsed as JSON ({e}). Reply again with ONLY the JSON."
        return parse_json(llm.complete(system, retry))
