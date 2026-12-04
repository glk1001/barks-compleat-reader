import hashlib
import platform
import subprocess
import sys
from pathlib import Path

import distro

# Where Linux exposes the machine's DMI identity, and what a hypervisor writes there.
DMI_FILES = (
    Path("/sys/class/dmi/id/product_name"),
    Path("/sys/class/dmi/id/sys_vendor"),
    Path("/sys/class/dmi/id/board_vendor"),
)
VM_SIGNATURES = (
    "vmware",
    "virtualbox",
    "qemu",
    "kvm",
    "microsoft corporation",
    "xen",
    "parallels",
    "bhyve",
    "innotek",
    "virtio",
)

# Where Windows keeps the same identity: the firmware's names for the machine, which it
# copies into the registry at every start. Reading them takes no time at all; the
# systeminfo command, asked before, took four seconds, and the app asks at every boot.
# No one key has them on every machine (a VirtualBox guest's BIOS key is empty, and a
# Dell's is the one with them all), so each is read for what it has.
WINDOWS_FIRMWARE_KEYS = (
    r"SYSTEM\CurrentControlSet\Control\SystemInformation",
    r"SYSTEM\HardwareConfig\Current",
    r"HARDWARE\DESCRIPTION\System\BIOS",
)
WINDOWS_FIRMWARE_VALUES = ("SystemProductName", "SystemManufacturer", "BaseBoardManufacturer")
# What a hypervisor writes there. Its maker cannot tell a Hyper-V guest, as it does on
# Linux: on Windows "Microsoft Corporation" also made a Surface. Its product can, being
# "Virtual Machine". Nor can a mention of Hyper-V anywhere, which systeminfo makes on
# every PC ("Hyper-V Requirements"), and which had every one of them read as a guest.
WINDOWS_VM_SIGNATURES = (
    *(signature for signature in VM_SIGNATURES if signature != "microsoft corporation"),
    "virtual machine",
)


def get_hash_str(file: Path) -> str:
    with file.open("rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def get_os_name() -> str:
    """Return a human-readable OS name.

    Examples:
      - Windows
      - macOS
      - Ubuntu, Fedora, Arch, etc. (Linux distros)
      - Unknown

    """
    system = platform.system()

    # Windows
    if system == "Windows":
        return "Windows"

    # macOS
    if system == "Darwin":
        return "macOS"

    # Linux (use distro package if available)
    if system == "Linux":
        name = distro.name(pretty=True).strip()
        if name:
            return name

        # fallback
        return "Linux"

    # Everything else
    return "Unknown"


def windows_firmware_names() -> list[str]:
    """Return what the firmware calls this machine and its makers, as Windows keeps them.

    Returns:
        The product, its maker and the board's maker, from each registry key that has
        them (so a name can come more than once); none where there is no registry
        (not Windows) or no such key.

    """
    names: list[str] = []
    if sys.platform == "win32":
        import winreg  # noqa: PLC0415 (Windows only)

        for path in WINDOWS_FIRMWARE_KEYS:
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
            except OSError:
                continue  # a key this Windows does not have
            with key:
                for value in WINDOWS_FIRMWARE_VALUES:
                    try:
                        names.append(str(winreg.QueryValueEx(key, value)[0]))
                    except OSError:
                        continue  # a name this key does not have
    return names


# noinspection PyBroadException
def is_virtual_machine() -> bool:  # noqa: C901, PLR0911
    """Return whether this machine is a hypervisor's guest, as far as its OS tells.

    Quick enough to ask on the main thread at every boot: no check here may run a
    command that takes seconds.
    """
    system = platform.system()

    # -------------------------
    # Linux
    # -------------------------
    if system == "Linux":
        # systemd-detect-virt (very reliable) answers in its exit status: --quiet
        # prints nothing either way, 0 is a VM and anything else is not.
        try:
            result = subprocess.run(
                ["systemd-detect-virt", "--vm", "--quiet"],  # noqa: S607
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        except OSError:
            pass  # not installed: fall back to the DMI strings
        else:
            return result.returncode == 0

        for path in DMI_FILES:
            try:
                data = path.read_text().lower()
            except OSError:
                continue
            if any(sig in data for sig in VM_SIGNATURES):
                return True

        return False

    # -------------------------
    # Windows
    # -------------------------
    if system == "Windows":
        names = " ".join(windows_firmware_names()).lower()
        return any(signature in names for signature in WINDOWS_VM_SIGNATURES)

    # -------------------------
    # macOS
    # -------------------------
    if system == "Darwin":
        try:
            out = subprocess.check_output(["sysctl", "machdep.cpu.brand_string"], text=True).lower()  # noqa: S607

            if "virtualbox" in out or "vmware" in out:
                return True

        except Exception:  # noqa: BLE001, S110
            pass

        return False

    # Unknown OS
    return False
