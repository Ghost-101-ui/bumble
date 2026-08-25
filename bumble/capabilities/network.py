"""network.* — connectivity, interfaces, DNS, HTTP (vision §9).

Read-only diagnostics. `ip`/`dig` are Termux/Linux tools; where Bumble runs
without them (e.g. Windows dev box) we fall back to Python stdlib so the
capability still returns something useful.
"""
import shutil
import socket
import ssl
import urllib.request

from ..registry import capability, needs
from ..permissions import SAFE
from .. import shell


@capability(
    "network.interfaces", "Show network interfaces and their IP addresses.",
    risk=SAFE, category="network",
)
def interfaces():
    if shutil.which("ip"):
        return shell.run("ip -brief addr")
    if shutil.which("ifconfig"):
        return shell.run("ifconfig")
    host = socket.gethostname()
    return f"hostname: {host}\naddresses: {socket.gethostbyname_ex(host)[2]}"


@capability(
    "network.ping", "Ping a host to check reachability and latency.",
    params={
        "host": {"type": "string"},
        "count": {"type": "integer", "description": "Packets to send (default 4)."},
    },
    required=["host"], risk=SAFE, category="network",
)
def ping(host, count=4):
    flag = "-n" if _is_windows() else "-c"
    return shell.run(f"ping {flag} {int(count)} {_safe_host(host)}", timeout=20)


@capability(
    "network.dns", "Resolve a domain name (DNS lookup).",
    params={"name": {"type": "string"}}, required=["name"],
    risk=SAFE, category="network",
)
def dns(name):
    if shutil.which("dig"):
        return shell.run(f"dig +short {_safe_host(name)}")
    try:
        return "\n".join(sorted({a[4][0] for a in socket.getaddrinfo(name, None)}))
    except socket.gaierror as e:
        return f"DNS lookup failed: {e}"


@capability(
    "network.http",
    "Fetch a URL's status code and response headers (HEAD-style check).",
    params={"url": {"type": "string"}}, required=["url"],
    risk=SAFE, category="network",
)
def http(url):
    req = urllib.request.Request(url, method="GET",
                                 headers={"User-Agent": "Bumble/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=15,
                                    context=ssl.create_default_context()) as r:
            headers = "".join(f"  {k}: {v}\n" for k, v in r.headers.items())
            return f"{r.status} {r.reason}\n{headers}"
    except Exception as e:
        return f"Request failed: {e}"


def _is_windows():
    import os
    return os.name == "nt"


def _safe_host(h):
    # keep shell metacharacters out of an interpolated host argument
    return "".join(c for c in h if c.isalnum() or c in ".-_:")
