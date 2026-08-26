"""remote.* — turn the phone into a command center over SSH (vision §23).

Leans on the user's existing ~/.ssh/config and keys — Bumble invents no new
credential store. `host` is an alias from that config, or user@host. For
systems you are authorized to access.
"""
import os
import re

from ..registry import capability, needs
from ..permissions import CONFIRM, SAFE
from .. import shell

_SAFE_HOST = re.compile(r"[^A-Za-z0-9.\-_@:]")


@capability(
    "remote.exec",
    "Run a command on a remote host over SSH and return its output. Uses key "
    "auth (no password prompts). For authorized systems only.",
    params={"host": {"type": "string", "description": "~/.ssh/config alias or user@host"},
            "command": {"type": "string"}},
    required=["host", "command"], risk=CONFIRM, category="remote",
    probe=needs("ssh"),
)
def exec_(host, command):
    h = _SAFE_HOST.sub("", host)
    ssh = f"ssh -o BatchMode=yes -o ConnectTimeout=10 {h} {shell.quote(command)}"
    return shell.run(ssh, timeout=120)


@capability(
    "remote.hosts", "List SSH host aliases defined in ~/.ssh/config.",
    risk=SAFE, category="remote",
)
def hosts():
    path = os.path.expanduser("~/.ssh/config")
    if not os.path.isfile(path):
        return "No ~/.ssh/config found. Add hosts there to use remote.exec."
    text = open(path, encoding="utf-8", errors="replace").read()
    names = set()
    for line in re.findall(r"(?im)^\s*Host\s+(.+)$", text):
        names.update(h for h in line.split() if "*" not in h and "?" not in h)
    return "\n".join(sorted(names)) or "No concrete hosts defined."
