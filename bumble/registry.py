"""Capability Router (vision §5, §27).

Bumble thinks in *capabilities* (`network.ping`, `filesystem.search`), not raw
commands. Each capability is a small Python function that declares its name,
what it does, its argument schema, a risk floor, and an optional availability
probe (so `discover` can tell what THIS device actually supports — vision §11).

Capabilities register themselves with @capability. The router exports them to
the LLM as OpenAI-style function tools and dispatches tool calls back to them.
"""
import shutil
from dataclasses import dataclass, field
from typing import Callable, Optional

from . import permissions


@dataclass
class Capability:
    name: str
    description: str
    run: Callable                       # (**args) -> str
    params: dict = field(default_factory=dict)   # JSON-schema properties
    required: list = field(default_factory=list)
    risk: str = permissions.SAFE
    category: str = "system"
    probe: Optional[Callable] = None    # () -> bool; None = always available

    def available(self):
        try:
            return True if self.probe is None else bool(self.probe())
        except Exception:
            return False


REGISTRY: dict[str, Capability] = {}


def capability(name, description, params=None, required=None,
               risk=permissions.SAFE, category="system", probe=None):
    def deco(fn):
        REGISTRY[name] = Capability(
            name=name, description=description, run=fn,
            params=params or {}, required=required or [],
            risk=risk, category=category, probe=probe,
        )
        return fn
    return deco


def needs(*binaries):
    """Probe helper: available iff every binary is on PATH."""
    return lambda: all(shutil.which(b) for b in binaries)


# LLM function names can't contain '.', so we swap '.' <-> '__' at the boundary.
def _fn_name(cap_name):
    return cap_name.replace(".", "__")


def _cap_name(fn_name):
    return fn_name.replace("__", ".")


def tool_schemas(only_available=True):
    """OpenAI-compatible `tools` array for the capabilities this device has."""
    tools = []
    for cap in REGISTRY.values():
        if only_available and not cap.available():
            continue
        tools.append({
            "type": "function",
            "function": {
                "name": _fn_name(cap.name),
                "description": cap.description,
                "parameters": {
                    "type": "object",
                    "properties": cap.params,
                    "required": cap.required,
                },
            },
        })
    return tools


def dispatch(fn_name):
    """Look up a capability by its tool-function name; return the Capability or None."""
    return REGISTRY.get(_cap_name(fn_name))


def load_all():
    """Import the capability modules so their @capability calls run."""
    from .capabilities import (  # noqa: F401
        terminal, filesystem, network, device, android, security,
        web, remote, hardware, packages,
    )
    return REGISTRY
