"""terminal.* — run and reason over the Termux/Linux shell (vision §6)."""
from ..registry import capability
from ..permissions import SAFE
from .. import shell


@capability(
    "terminal.execute",
    "Run any shell command in Termux/Linux and return its output. Use this "
    "for anything without a more specific capability. Prefer read-only "
    "commands; state-changing ones get confirmed with the user automatically.",
    params={"command": {"type": "string", "description": "The exact shell command to run."}},
    required=["command"],
    risk=SAFE,             # per-command classifier decides; read-only runs free, rest asks.
    category="terminal",
)
def execute(command, _timeout=60):
    return shell.run(command, timeout=_timeout)
