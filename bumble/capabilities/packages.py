"""packages.* — first-class package install/search (vision §2, requested).

Thin wrapper over the device's package manager (Termux `pkg`, else apt). Also
runnable via terminal.execute, but a named capability gives the model a clear,
correctly-gated action for "install X".
"""
import re
import shutil

from ..registry import capability
from ..permissions import CONFIRM, SAFE
from .. import shell

_NAME = re.compile(r"[^A-Za-z0-9.\-_+]")


def _pm():
    for pm in ("pkg", "apt", "apt-get"):
        if shutil.which(pm):
            return pm
    return None


@capability(
    "packages.search", "Search available packages by keyword.",
    params={"query": {"type": "string"}}, required=["query"],
    risk=SAFE, category="packages", probe=lambda: _pm() is not None,
)
def search(query):
    pm = _pm()
    q = _NAME.sub("", query)
    cmd = f"pkg search {q}" if pm == "pkg" else f"apt-cache search {q}"
    return shell.run(cmd, timeout=60)


@capability(
    "packages.install", "Install a package (confirmed with the user first).",
    params={"name": {"type": "string"}}, required=["name"],
    risk=CONFIRM, category="packages", probe=lambda: _pm() is not None,
)
def install(name):
    pm = _pm()
    n = _NAME.sub("", name)
    cmd = f"pkg install -y {n}" if pm == "pkg" else f"{pm} install -y {n}"
    return shell.run(cmd, timeout=600)
