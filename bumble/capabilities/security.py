"""security.* — authorized security testing & defensive analysis (vision §10).

Bumble does not bundle security tools; it *orchestrates* ones already installed
and interprets their output. Everything here is for authorized testing,
defensive review, and learning. Active operations are CONFIRM-gated.
"""
import shutil
import socket
import ssl
import urllib.request

from ..registry import capability, needs
from ..permissions import SAFE, CONFIRM
from .. import shell

_SEC_HEADERS = [
    "strict-transport-security", "content-security-policy",
    "x-frame-options", "x-content-type-options", "referrer-policy",
]


@capability(
    "security.recon",
    "Discover services on an authorized target host using nmap "
    "(service/version detection). For authorized testing only.",
    params={
        "target": {"type": "string", "description": "IP or hostname you are authorized to scan."},
        "fast": {"type": "boolean", "description": "Top-100 ports only (default true)."},
    },
    required=["target"], risk=CONFIRM, category="security",
    probe=needs("nmap"),
)
def recon(target, fast=True):
    tgt = _safe_host(target)
    opts = "-F" if fast else "-p-"
    return shell.run(f"nmap -sV {opts} {tgt}", timeout=300)


@capability(
    "security.web",
    "Analyze a URL's HTTP security headers and TLS certificate.",
    params={"url": {"type": "string"}}, required=["url"],
    risk=CONFIRM, category="security",
)
def web(url):
    out = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Bumble/0.1"})
        with urllib.request.urlopen(req, timeout=15,
                                    context=ssl.create_default_context()) as r:
            present = {k.lower() for k in r.headers.keys()}
            out.append(f"HTTP {r.status} {r.reason}")
            for h in _SEC_HEADERS:
                out.append(f"  [{'x' if h in present else ' '}] {h}")
            server = r.headers.get("Server")
            if server:
                out.append(f"  Server: {server}")
    except Exception as e:
        out.append(f"HTTP check failed: {e}")
    out.append(_tls_info(url))
    return "\n".join(out)


@capability(
    "security.ports", "List local listening ports and the processes behind them.",
    risk=SAFE, category="security",
)
def ports():
    if shutil.which("ss"):
        return shell.run("ss -tulpn")
    if shutil.which("netstat"):
        return shell.run("netstat -tulpn")
    return "Neither ss nor netstat is available."


@capability(
    "security.traceroute", "Trace the network path (hops) to a host.",
    params={"target": {"type": "string"}}, required=["target"],
    risk=SAFE, category="security", probe=needs("traceroute"),
)
def traceroute(target):
    return shell.run(f"traceroute {_safe_host(target)}", timeout=60)


@capability(
    "security.whois", "WHOIS registration info for a domain or IP.",
    params={"target": {"type": "string"}}, required=["target"],
    risk=SAFE, category="security", probe=needs("whois"),
)
def whois(target):
    return shell.run(f"whois {_safe_host(target)}", timeout=30)


@capability(
    "security.capture",
    "Capture a few packets on an interface with tcpdump. Usually needs root "
    "or monitor-capable hardware; will error otherwise.",
    params={"iface": {"type": "string"}, "count": {"type": "integer", "description": "default 20"}},
    required=["iface"], risk=CONFIRM, category="security", probe=needs("tcpdump"),
)
def capture(iface, count=20):
    return shell.run(f"tcpdump -i {_safe_host(iface)} -c {int(count)} -nn", timeout=60)


@capability(
    "security.nuclei",
    "Run nuclei vulnerability templates against an authorized target URL.",
    params={"url": {"type": "string"}}, required=["url"],
    risk=CONFIRM, category="security", probe=needs("nuclei"),
)
def nuclei(url):
    return shell.run(f"nuclei -silent -u {_safe_host(url)}", timeout=600)


def _tls_info(url):
    if not url.startswith("https://"):
        return "  TLS: n/a (not https)"
    host = url.split("://", 1)[1].split("/", 1)[0].split(":")[0]
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=10) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ss:
                cert = ss.getpeercert()
        return f"  TLS: valid, issued to {dict(x[0] for x in cert['subject']).get('commonName', '?')}, expires {cert['notAfter']}"
    except Exception as e:
        return f"  TLS: check failed ({e})"


def _safe_host(h):
    return "".join(c for c in h if c.isalnum() or c in ".-_:/")
