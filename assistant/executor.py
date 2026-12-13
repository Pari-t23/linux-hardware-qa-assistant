import json
import os
import re
import subprocess
from typing import Any, Dict
from assistant.capabilities import is_demo_mode, REQUIRED_BINARIES

# STRICT ALLOW-LIST: LLM only chooses tool keys, never raw shell commands.
ALLOW_LISTED_TOOLS = {
    "get_cpu_info": ["/usr/bin/lscpu"],
    "get_storage_devices": ["/usr/bin/lsblk", "-J", "-o", "NAME,SIZE,TYPE,MOUNTPOINT,MODEL,ROTA,TRAN"],
    "get_memory_summary": ["/usr/bin/free", "-b"],
    "get_memory_topology": ["sudo", "-n", "/usr/sbin/dmidecode", "-t", "memory"],
    "get_gpu_info": ["/usr/bin/lspci"],
}

# Realistic Linux outputs used when testing on Windows/macOS without WSL
LINUX_DEMO_FIXTURES = {
    "get_cpu_info": (
        "Architecture: x86_64\n"
        "CPU(s): 16\n"
        "Thread(s) per core: 2\n"
        "Core(s) per socket: 8\n"
        "Model name: AMD Ryzen 7 7840HS w/ Radeon 780M Graphics\n"
        "CPU max MHz: 5137.0000\n"
    ),
    "get_storage_devices": json.dumps({
        "blockdevices": [
            {
                "name": "nvme0n1",
                "size": "1T",
                "type": "disk",
                "mountpoint": None,
                "model": "SAMSUNG MZVL21T0HCLR-00B00",
                "rota": False,
                "tran": "nvme",
                "children": [
                    {"name": "nvme0n1p1", "size": "512M", "type": "part", "mountpoint": "/boot/efi"},
                    {"name": "nvme0n1p2", "size": "953.3G", "type": "part", "mountpoint": "/"}
                ]
            }
        ]
    }),
    "get_memory_summary": (
        "               total        used        free      shared  buff/cache   available\n"
        "Mem:     16432144384  6123454464  5432107008   412344320  4876582912  9654321152\n"
        "Swap:     8589934592           0  8589934592\n"
    ),
    "get_memory_topology": (
        "# dmidecode 3.5\n"
        "Physical Memory Array\n"
        "\tLocation: System Board Or Motherboard\n"
        "\tMaximum Capacity: 64 GB\n"
        "\tNumber Of Devices: 2\n\n"
        "Memory Device\n"
        "\tSize: 16 GB\n"
        "\tLocator: DIMM 0\n"
        "\tType: DDR5\n"
        "\tSpeed: 5600 MT/s\n\n"
        "Memory Device\n"
        "\tSize: No Module Installed\n"
        "\tLocator: DIMM 1\n"
        "\tType: Unknown\n"
    ),
    "get_gpu_info": (
        "00:02.0 VGA compatible controller: Intel Corporation Raptor Lake-P [Iris Xe Graphics] (rev 04)\n"
        "01:00.0 3D controller: NVIDIA Corporation AD107M [GeForce RTX 4060 Max-Q / Mobile] (rev a1)\n"
    ),
}

def _read_proc_meminfo_fallback() -> Dict[str, Any]:
    """Non-root fallback when dmidecode fails due to missing sudo permissions."""
    if not os.path.exists("/proc/meminfo"):
        return {"error": "Neither dmidecode nor /proc/meminfo is accessible."}

    mem_data = {}
    with open("/proc/meminfo", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith(("MemTotal:", "MemAvailable:", "SwapTotal:")):
                k, v = line.split(":", 1)
                mem_data[k.strip()] = v.strip()
    return {
        "source": "/proc/meminfo (non-root fallback)",
        "note": "Root privileges (sudo dmidecode) unavailable; physical slot count and max motherboard capacity cannot be determined.",
        "data": mem_data,
    }

def parse_tool_output(tool_name: str, stdout: str) -> Dict[str, Any]:
    """Transforms raw CLI stdout into clean, validated JSON schemas."""
    if tool_name == "get_storage_devices":
        data = json.loads(stdout)
        devices = []
        for dev in data.get("blockdevices", []):
            is_rotational = dev.get("rota") in (True, 1, "1")
            transport = (dev.get("tran") or "unknown").lower()
            drive_kind = "HDD" if is_rotational else ("NVMe SSD" if transport == "nvme" else "SATA SSD")
            devices.append({
                "name": dev.get("name"),
                "model": (dev.get("model") or "Unknown").strip(),
                "size": dev.get("size"),
                "transport": transport,
                "classified_type": drive_kind,
            })
        return {"storage_devices": devices}

    if tool_name == "get_cpu_info":
        wanted_keys = {"Architecture", "CPU(s)", "Thread(s) per core", "Core(s) per socket", "Model name", "CPU max MHz"}
        cpu_data = {}
        for line in stdout.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                if key.strip() in wanted_keys:
                    cpu_data[key.strip()] = val.strip()
        return cpu_data

    if tool_name == "get_memory_summary":
        for line in stdout.splitlines():
            if line.startswith("Mem:"):
                parts = line.split()
                total_gb = round(int(parts[1]) / (1024 ** 3), 2)
                used_gb = round(int(parts[2]) / (1024 ** 3), 2)
                avail_gb = round(int(parts[6]) / (1024 ** 3), 2)
                return {"total_ram_gb": total_gb, "used_ram_gb": used_gb, "available_ram_gb": avail_gb}
        return {"raw_output": stdout}

    if tool_name == "get_memory_topology":
        max_cap = re.search(r"Maximum Capacity:\s*(.+)", stdout)
        sizes = re.findall(r"Size:\s*(.+)", stdout)
        types = re.findall(r"Type:\s*(.+)", stdout)
        speeds = re.findall(r"Speed:\s*(.+)", stdout)

        installed = [s.strip() for s in sizes if "No Module Installed" not in s]
        return {
            "maximum_supported_capacity": max_cap.group(1).strip() if max_cap else "Unknown",
            "total_slots": len(sizes),
            "used_slots": len(installed),
            "free_slots": len(sizes) - len(installed),
            "installed_modules": installed,
            "memory_type": next((t.strip() for t in types if t.strip() != "Unknown"), "Unknown"),
            "memory_speed": speeds[0].strip() if speeds else "Unknown",
        }

    if tool_name == "get_gpu_info":
        gpus = [
            line.strip()
            for line in stdout.splitlines()
            if any(tag in line for tag in ("VGA compatible controller", "3D controller", "Display controller"))
        ]
        return {"gpus": gpus if gpus else ["No dedicated or integrated GPU entry found in lspci."]}

    return {"raw_output": stdout}

def execute_system_tool(tool_name: str, args: dict | None = None) -> Dict[str, Any]:
    """Executes only allow-listed read-only commands with shell=False."""
    if tool_name not in ALLOW_LISTED_TOOLS:
        return {"error": f"SECURITY BLOCK: Tool '{tool_name}' is not in the allow-list."}

    if is_demo_mode():
        return parse_tool_output(tool_name, LINUX_DEMO_FIXTURES[tool_name])

    cmd = list(ALLOW_LISTED_TOOLS[tool_name])

    # Resolve binary path dynamically across distros (/bin vs /usr/bin)
    binary_idx = 2 if cmd[0] == "sudo" else 0
    binary_name = os.path.basename(cmd[binary_idx])
    resolved_path = REQUIRED_BINARIES.get(binary_name)

    if not resolved_path:
        if tool_name == "get_memory_topology":
            return _read_proc_meminfo_fallback()
        return {"error": f"Binary '{binary_name}' is not installed on this Linux distribution."}

    cmd[binary_idx] = resolved_path

    try:
        # shell=False prevents shell injection via ;, &&, |, or subshells
        result = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        return parse_tool_output(tool_name, result.stdout)
    except subprocess.CalledProcessError as e:
        if tool_name == "get_memory_topology":
            return _read_proc_meminfo_fallback()
        return {"error": f"Command failed with exit code {e.returncode}: {e.stderr.strip()}"}
    except subprocess.TimeoutExpired:
        return {"error": f"Tool '{tool_name}' timed out after 5 seconds."}