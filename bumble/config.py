"""Bumble configuration.

Provider-independence (vision §15) is a config value, not an adapter layer:
any OpenAI-compatible endpoint works by changing base_url — OpenAI, OpenRouter
(-> Claude/Gemini/...), or a local model (Ollama/llama.cpp at /v1).

Resolution order: env vars > ~/.config/bumble/config.json > defaults.
"""
import json
import os
from pathlib import Path

CONFIG_PATH = Path(os.path.expanduser("~")) / ".config" / "bumble" / "config.json"

DEFAULTS = {
    "base_url": "https://api.openai.com/v1",
    "model": "gpt-4o-mini",
    "api_key": "",
    "temperature": 0.2,
    "max_steps": 12,       # tool-call rounds per user turn before we stop
    "timeout": 60,         # seconds per shell command / per HTTP request
}

# env var -> config key
_ENV = {
    "BUMBLE_BASE_URL": "base_url",
    "BUMBLE_MODEL": "model",
    "BUMBLE_API_KEY": "api_key",
    "OPENAI_API_KEY": "api_key",       # fallback so existing keys just work
    "OPENAI_BASE_URL": "base_url",
    "BUMBLE_TEMPERATURE": "temperature",
}


def load():
    cfg = dict(DEFAULTS)
    # file
    try:
        cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    # env (wins)
    for env_key, cfg_key in _ENV.items():
        val = os.environ.get(env_key)
        if val:
            cfg[cfg_key] = val
    # coerce numerics that may have arrived as strings
    for k in ("temperature",):
        cfg[k] = float(cfg[k])
    for k in ("max_steps", "timeout"):
        cfg[k] = int(cfg[k])
    # tolerate a base_url typed without a scheme: openrouter.ai/... -> https://openrouter.ai/...
    url = cfg["base_url"].strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    cfg["base_url"] = url.rstrip("/")
    return cfg


def save(cfg):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return CONFIG_PATH
