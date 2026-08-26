"""One place that actually runs a shell command. Capabilities build on this."""
import subprocess


def run(command, timeout=60):
    """Run `command` in the system shell. Returns combined output as text.
    On Termux the shell is /bin/sh; on Windows it's cmd — Bumble targets
    Termux, this just keeps local dev/tests from exploding."""
    try:
        p = subprocess.run(
            command, shell=True, capture_output=True, text=True,
            timeout=timeout, errors="replace",
        )
    except subprocess.TimeoutExpired:
        return f"[timed out after {timeout}s]"
    out = p.stdout or ""
    if p.stderr:
        out += ("\n" if out else "") + p.stderr
    out = out.strip()
    if p.returncode != 0:
        out = f"[exit {p.returncode}] " + out
    return out or "(no output)"


def quote(s):
    """POSIX single-quote a string so it's safe to interpolate into a command."""
    return "'" + str(s).replace("'", "'\\''") + "'"
