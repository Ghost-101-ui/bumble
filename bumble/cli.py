"""Bumble CLI entrypoint.

  bumble                     interactive chat
  bumble "find big files"    one-shot request
  bumble discover            what this device can do (vision §11)
  bumble doctor              self-check (vision §12)
  bumble config              set provider / key / model
  bumble explain <text>      explain a command, error, or output (vision §13)

Flags: --mode {beginner,normal,expert}  --expert  -y/--yes  --dry-run  --version
"""
import argparse
import os
import sys

from . import __version__, config as configmod, diagnostics, registry
from .agent import Agent, BEGINNER, NORMAL, EXPERT
from .llm import LLMError

BANNER = "🐝 Bumble — Termux, but you can just ask.  (type 'exit' to quit)"


def main(argv=None):
    p = argparse.ArgumentParser(prog="bumble", add_help=True,
                                description="🐝 Bumble — an AI copilot for Termux/Android.")
    p.add_argument("--mode", choices=[BEGINNER, NORMAL, EXPERT])
    p.add_argument("--expert", action="store_true", help="shortcut for --mode expert")
    p.add_argument("-y", "--yes", action="store_true", help="auto-approve confirmations (still blocks hard-deny)")
    p.add_argument("--dry-run", dest="dry_run", action="store_true", help="show actions, run nothing")
    p.add_argument("--version", action="store_true")
    p.add_argument("words", nargs="*", help="a request, or a subcommand (discover/doctor/config/explain)")
    args = p.parse_args(argv)

    if args.version:
        print(f"bumble {__version__}")
        return 0

    registry.load_all()
    cfg = configmod.load()
    words = args.words
    cmd = words[0] if words else None

    if cmd == "discover":
        return diagnostics.discover()
    if cmd == "doctor":
        return diagnostics.doctor(cfg)
    if cmd == "config":
        return _configure(cfg)

    mode = args.mode or (EXPERT if args.expert else os.environ.get("BUMBLE_MODE") or NORMAL)
    if mode not in (BEGINNER, NORMAL, EXPERT):
        mode = NORMAL
    agent = Agent(cfg, mode=mode, auto_yes=args.yes, dry_run=args.dry_run)

    if cmd == "explain":
        return _one_shot(agent, "Explain clearly, for someone learning: " + " ".join(words[1:]))
    if cmd == "chat" or not words:
        return _interactive(agent)
    return _one_shot(agent, " ".join(words))


def _one_shot(agent, text):
    try:
        agent.turn(text)
    except LLMError as e:
        print(f"⚠ {e}", file=sys.stderr)
        return 1
    return 0


def _interactive(agent):
    print(BANNER)
    while True:
        try:
            user = input("🐝> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not user:
            continue
        if user in ("exit", "quit", ":q"):
            return 0
        try:
            agent.turn(user)
        except LLMError as e:
            print(f"⚠ {e}")
        except KeyboardInterrupt:
            print("\n(interrupted)")


def _configure(cfg):
    print("🐝 Bumble config — press Enter to keep the current value.\n")
    base = input(f"Provider base URL [{cfg['base_url']}]: ").strip() or cfg["base_url"]
    model = input(f"Model [{cfg['model']}]: ").strip() or cfg["model"]
    key = input("API key [hidden, Enter to keep]: ").strip() or cfg["api_key"]
    path = configmod.save({"base_url": base, "model": model, "api_key": key,
                           "temperature": cfg["temperature"],
                           "max_steps": cfg["max_steps"], "timeout": cfg["timeout"]})
    print(f"\nSaved to {path}. Run `bumble doctor` to verify.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
