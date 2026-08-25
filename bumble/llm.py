"""AI adapter (vision §15).

Provider independence is one config value, not an adapter layer: this speaks
the OpenAI-compatible /chat/completions protocol, which OpenAI, OpenRouter
(-> Claude/Gemini/...), and local servers (Ollama, llama.cpp) all implement.
Stdlib urllib only — no SDK dependency, keeps Bumble light (vision §16).
"""
import json
import urllib.error
import urllib.request


class LLMError(Exception):
    pass


def complete(cfg, messages, tools=None):
    """One chat-completions call. Returns the assistant message dict
    (may contain 'content' and/or 'tool_calls')."""
    if not cfg.get("api_key"):
        raise LLMError("No API key. Set BUMBLE_API_KEY or run `bumble config`.")
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": cfg["temperature"],
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    req = urllib.request.Request(
        cfg["base_url"].rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise LLMError(f"{e.code} {e.reason} from provider: {detail}")
    except urllib.error.URLError as e:
        raise LLMError(f"Cannot reach provider at {cfg['base_url']}: {e.reason}")
    except (KeyError, ValueError) as e:
        raise LLMError(f"Bad response from provider: {e}")

    try:
        return body["choices"][0]["message"]
    except (KeyError, IndexError):
        raise LLMError(f"Unexpected response shape: {json.dumps(body)[:300]}")
