import os
import platform
import shutil

REQUIRED_BINARIES = {
    "lscpu": shutil.which("lscpu"),
    "lsblk": shutil.which("lsblk"),
    "free": shutil.which("free"),
    "lspci": shutil.which("lspci"),
    "dmidecode": shutil.which("dmidecode"),
}

def is_linux_native() -> bool:
    return platform.system().lower() == "linux"

def is_demo_mode() -> bool:
    """Automatically enables Linux fixture mode on Windows/macOS or when DEMO_MODE=1."""
    if os.getenv("DEMO_MODE", "").lower() in ("1", "true", "yes"):
        return True
    return not is_linux_native()

def get_system_capabilities() -> dict:
    if is_demo_mode():
        return {
            "mode": "LINUX_SIMULATION_FIXTURE (Cross-platform demo mode)",
            "available_tools": ["lscpu", "lsblk", "free", "lspci", "dmidecode"],
            "missing_tools": [],
        }

    available = [name for name, path in REQUIRED_BINARIES.items() if path is not None]
    missing = [name for name, path in REQUIRED_BINARIES.items() if path is None]
    return {
        "mode": "NATIVE_LINUX",
        "available_tools": available,
        "missing_tools": missing,
    }