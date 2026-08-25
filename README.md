# 🐝 Bumble

**Termux, but you can just ask.**

Bumble is a lightweight, stdlib-only AI copilot for Termux on Android. You
describe a goal in plain language; Bumble picks the right capability, runs it
through a safety gate, and explains the result. It orchestrates the Linux,
Android, network, dev, and (authorized) security tools already on your device
— it doesn't replace Termux or bundle a model.

## Install (Termux)

```bash
pkg install python
pip install -e .          # from this folder
# optional Android features:
pkg install termux-api
```

No third-party Python dependencies — Bumble is stdlib only, so it stays light
on 4 GB devices.

## Configure a provider

Any OpenAI-compatible endpoint works (OpenAI, OpenRouter → Claude/Gemini/…, or
a local model via Ollama/llama.cpp). Provider independence is just `base_url`.

```bash
bumble config                        # interactive
# or env vars:
export BUMBLE_API_KEY=sk-...
export BUMBLE_BASE_URL=https://openrouter.ai/api/v1
export BUMBLE_MODEL=anthropic/claude-3.5-sonnet
```

## Use

```bash
bumble                       # interactive chat
bumble "find files over 500MB in ~/Downloads"
bumble discover              # what THIS device can do
bumble doctor                # self-check
bumble explain "nmap -sV 10.0.0.1"
bumble --expert "check my network"     # show commands, output, timing
bumble --dry-run "organize my Downloads"
```

Flags: `--mode {beginner,normal,expert}` · `--expert` · `-y/--yes` (auto-approve
non-destructive) · `--dry-run`.

## How it works

```
you → agent (LLM) → capability router → permission gate → run → explain
```

- **Capabilities** (`bumble/capabilities/`): terminal, filesystem, network,
  device, android, security. Each declares a risk floor and an availability
  probe, so Bumble never claims a capability this device lacks.
- **Permission engine** (`bumble/permissions.py`): read-only commands run
  free; state-changing/scanning/unknown commands are confirmed; a hard-deny
  list blocks catastrophic ones (`rm -rf /`, `mkfs`, fork bombs…).

## Safety & scope

Security capabilities are for **authorized testing, defensive analysis, and
learning**. Bumble does not require root for its core experience. It is a
regex-based safety gate, not a sandbox — review confirmations before allowing.

## Develop / test

```bash
python tests/test_bumble.py        # no framework, no network needed
python -m bumble.permissions       # safety-classifier self-check
```
