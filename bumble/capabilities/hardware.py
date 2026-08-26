"""hardware.* — detect external USB / serial hardware (vision §24).

The honest foundation for the "phone + external hardware" vision. Bumble can
*see* what's attached and run userspace tools against it (SDR, USB-serial like
ESP32/Arduino). It cannot conjure kernel drivers: WiFi monitor mode / injection
still need root or a supported kernel, external adapter or not.
"""
import glob
import shutil

from ..registry import capability
from ..permissions import SAFE
from .. import shell


@capability(
    "hardware.usb", "List attached USB devices (via termux-usb or lsusb).",
    risk=SAFE, category="hardware",
)
def usb():
    if shutil.which("termux-usb"):
        return shell.run("termux-usb -l")
    if shutil.which("lsusb"):
        return shell.run("lsusb")
    return "No USB listing tool. Try: pkg install termux-api  (or usbutils)."


@capability(
    "hardware.serial",
    "List serial devices — USB-serial boards (ESP32/Arduino), SDR, adapters.",
    risk=SAFE, category="hardware",
)
def serial():
    ports = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")
                   + glob.glob("/dev/tty.*"))
    if not ports:
        return ("No /dev/ttyUSB* or /dev/ttyACM* devices found. "
                "Connect over USB-OTG; on Termux grant access with `termux-usb`.")
    return "\n".join(ports)
