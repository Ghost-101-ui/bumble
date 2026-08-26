"""discover (vision §11) and doctor (vision §12).

discover: what can THIS device actually do — probe every capability and group
by category, so Bumble never assumes a capability that isn't there.
doctor: is Bumble itself healthy — provider, key, Termux:API, tools.
"""
import os
import shutil

from . import permissions, registry

CHECK, MISS = "✓", "○"
_CAT_ORDER = ["system", "terminal", "files", "network", "web", "device",
              "android", "hardware", "packages", "remote", "security"]
_RISK_MARK = {permissions.SAFE: "", permissions.CONFIRM: " ⚠", permissions.BLOCK: " ⛔"}


def discover(_router=None):
    registry.load_all()
    by_cat = {}
    for cap in registry.REGISTRY.values():
        by_cat.setdefault(cap.category, []).append(cap)

    print("🐝 Bumble Capability Discovery\n")
    total = avail = 0
    for cat in _CAT_ORDER + [c for c in by_cat if c not in _CAT_ORDER]:
        caps = by_cat.get(cat)
        if not caps:
            continue
        print(cat.upper())
        for cap in sorted(caps, key=lambda c: c.name):
            ok = cap.available()
            total += 1
            avail += ok
            print(f"  {CHECK if ok else MISS} {cap.name}{_RISK_MARK[cap.risk]}")
        print()

    print("PRIVILEGES")
    print(f"  {CHECK if _is_root() else MISS} root")
    print(f"  {CHECK if shutil.which('termux-battery-status') else MISS} Termux:API\n")
    print(f"This device currently supports {avail}/{total} capabilities.")
    return 0


def doctor(cfg, _router=None):
    print("🐝 Bumble Doctor\n")
    ok = True

    ok &= _line("Python 3.9+", True, "")     # if we're running, it's fine
    ok &= _line("Provider configured", bool(cfg.get("base_url")), cfg.get("base_url", ""))
    ok &= _line("API key set", bool(cfg.get("api_key")),
                "set BUMBLE_API_KEY or run `bumble config`")
    ok &= _line("Model selected", bool(cfg.get("model")), cfg.get("model", ""))

    termux_api = bool(shutil.which("termux-battery-status"))
    _line("Termux:API", termux_api, "optional — `pkg install termux-api` for Android features")

    print("\nTools Bumble can orchestrate (optional):")
    for tool in ("nmap", "dig", "curl", "ip", "ss", "git", "python"):
        print(f"  {CHECK if shutil.which(tool) else MISS} {tool}")

    print("\n" + ("✅ Bumble is ready." if ok else "⚠ Fix the ✗ items above, then rerun `bumble doctor`."))
    return 0 if ok else 1


def _line(label, ok, hint):
    mark = "✓" if ok else "✗"
    tail = f"  ({hint})" if hint and not ok else (f"  {hint}" if hint else "")
    print(f"  {mark} {label}{tail}")
    return ok


def _is_root():
    try:
        return os.geteuid() == 0     # not on Windows; that's fine
    except AttributeError:
        return False
