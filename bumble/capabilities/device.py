"""device.* — hardware/OS facts available without Termux:API (vision §8)."""
import os
import platform
import shutil

from ..registry import capability
from ..permissions import SAFE


@capability(
    "device.info", "Summarize the device: OS, architecture, CPU, RAM, storage.",
    risk=SAFE, category="device",
)
def info():
    lines = [
        f"System: {platform.system()} {platform.release()}",
        f"Architecture: {platform.machine()}",
        f"Python: {platform.python_version()}",
    ]
    andro = os.environ.get("ANDROID_ROOT") or shutil.which("getprop")
    if andro and shutil.which("getprop"):
        from .. import shell
        ver = shell.run("getprop ro.build.version.release")
        lines.insert(0, f"Android: {ver}")
    mem = _meminfo()
    if mem:
        lines.append(mem)
    disk = _disk()
    if disk:
        lines.append(disk)
    return "\n".join(lines)


@capability(
    "device.storage", "Show total and free storage on the main filesystem.",
    risk=SAFE, category="device",
)
def storage():
    return _disk() or "Storage info unavailable."


def _meminfo():
    try:
        with open("/proc/meminfo") as fh:
            kv = dict(l.split(":") for l in fh if ":" in l)
        total = int(kv["MemTotal"].split()[0]) * 1024
        avail = int(kv["MemAvailable"].split()[0]) * 1024
        return f"RAM: {_gb(total)} total, {_gb(avail)} free"
    except (OSError, KeyError, ValueError):
        return None


def _disk():
    try:
        u = shutil.disk_usage(os.path.expanduser("~"))
        return f"Storage: {_gb(u.total)} total, {_gb(u.free)} free"
    except OSError:
        return None


def _gb(n):
    return f"{n / 1_000_000_000:.1f} GB"
