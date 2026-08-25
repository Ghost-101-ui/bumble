"""🐝 Bumble — Termux, but you can just ask.

An AI-powered, capability-aware orchestration layer for Termux and Android.
"""
import sys

__version__ = "0.1.0"

# Bumble's identity is emoji-friendly (🐝). Some consoles (Windows cp1252)
# can't encode that and would crash on the first print. Force UTF-8 once,
# here, so no other module has to think about it. No-op on Termux (already
# UTF-8) and on any stream that doesn't support reconfigure.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
