"""android.* — Termux:API integrations (vision §8).

Each probes for its termux-* binary, so `discover` reports it only when this
device actually has Termux:API installed. Never pretend a capability exists
(vision principle #4).
"""
from ..registry import capability, needs
from ..permissions import SAFE, CONFIRM
from .. import shell


@capability(
    "android.battery", "Battery level, health, and charging status.",
    risk=SAFE, category="android", probe=needs("termux-battery-status"),
)
def battery():
    return shell.run("termux-battery-status")


@capability(
    "android.wifi", "Current Wi-Fi connection info (SSID, IP, signal).",
    risk=SAFE, category="android", probe=needs("termux-wifi-connectioninfo"),
)
def wifi():
    return shell.run("termux-wifi-connectioninfo")


@capability(
    "android.clipboard_get", "Read the Android clipboard.",
    risk=SAFE, category="android", probe=needs("termux-clipboard-get"),
)
def clipboard_get():
    return shell.run("termux-clipboard-get")


@capability(
    "android.clipboard_set", "Write text to the Android clipboard.",
    params={"text": {"type": "string"}}, required=["text"],
    risk=CONFIRM, category="android", probe=needs("termux-clipboard-set"),
)
def clipboard_set(text):
    return shell.run(f"printf %s {shell_quote(text)} | termux-clipboard-set") or "Clipboard set."


@capability(
    "android.notification", "Post an Android notification.",
    params={"title": {"type": "string"}, "content": {"type": "string"}},
    required=["title"], risk=CONFIRM, category="android",
    probe=needs("termux-notification"),
)
def notification(title, content=""):
    cmd = f"termux-notification --title {shell_quote(title)}"
    if content:
        cmd += f" --content {shell_quote(content)}"
    shell.run(cmd)
    return "Notification posted."


def shell_quote(s):
    return "'" + s.replace("'", "'\\''") + "'"
