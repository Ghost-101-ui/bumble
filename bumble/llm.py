"""AI adapter (vision §15).

Provider independence is one config value, not an adapter layer: this speaks
the OpenAI-compatible /chat/completions protocol, which OpenAI, OpenRouter
(-> Claude/Gemini/...), and local servers (Ollama, llama.cpp) all implement.
Stdlib urllib only — no SDK dependency, keeps Bumble light (vision §16).
"""
import json
import time
import urllib.error
import urllib.request


class LLMError(Exception):
    pass


_RETRIES = 3          # transient upstream 5xx / "overloaded" usually clears on retry


def _is_transient(code, text):
    try:
        code = int(code)
    except (TypeError, ValueError):
        code = 0
    return code in (429, 500, 502, 503, 504) or "overload" in text.lower()


def _post(cfg, data):
    req = urllib.request.Request(
        cfg["base_url"].rstrip("/") + "/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def complete(cfg, messages, tools=None):
    """One chat-completions call. Returns the assistant message dict
    (may contain 'content' and/or 'tool_calls'). Retries transient overloads."""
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
    data = json.dumps(payload).encode("utf-8")

    last = ""
    for attempt in range(_RETRIES):
        try:
            body = _post(cfg, data)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            if _is_transient(e.code, detail) and attempt < _RETRIES - 1:
                last = detail
                time.sleep(1.5 * (attempt + 1))
                continue
            raise LLMError(f"{e.code} {e.reason} from provider: {detail}")
        except urllib.error.URLError as e:
            raise LLMError(f"Cannot reach provider at {cfg['base_url']}: {e.reason}")
        except ValueError as e:
            raise LLMError(f"Bad (non-JSON) response from provider: {e}")

        # Some providers return HTTP 200 with an error object in the body.
        err = body.get("error") if isinstance(body, dict) else None
        if err:
            msg = err.get("message") if isinstance(err, dict) else str(err)
            code = err.get("code") if isinstance(err, dict) else 0
            if _is_transient(code, msg or "") and attempt < _RETRIES - 1:
                last = msg or ""
                time.sleep(1.5 * (attempt + 1))
                continue
            raise LLMError(f"Provider error{f' {code}' if code else ''}: {msg}")

        try:
            return body["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"Unexpected response shape: {json.dumps(body)[:300]}")

    raise LLMError(f"Provider overloaded, gave up after {_RETRIES} tries: {last}")
