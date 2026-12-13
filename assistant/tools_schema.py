from google.genai import types

HARDWARE_TOOLS = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="get_cpu_info",
                description="Retrieves CPU architecture, processor model name, physical cores, threads, and max clock speed.",
                parameters=types.Schema(type="OBJECT", properties={}),
            ),
            types.FunctionDeclaration(
                name="get_memory_summary",
                description="Retrieves currently active total, used, and available RAM in GB.",
                parameters=types.Schema(type="OBJECT", properties={}),
            ),
            types.FunctionDeclaration(
                name="get_memory_topology",
                description="Retrieves physical RAM stick count, used vs free DIMM slots, DDR generation, speed, and maximum motherboard RAM capacity.",
                parameters=types.Schema(type="OBJECT", properties={}),
            ),
            types.FunctionDeclaration(
                name="get_storage_devices",
                description="Retrieves disks/drives, storage capacities, models, and whether each drive is an NVMe SSD, SATA SSD, or HDD.",
                parameters=types.Schema(type="OBJECT", properties={}),
            ),
            types.FunctionDeclaration(
                name="get_gpu_info",
                description="Retrieves integrated and dedicated GPU controllers detected on the PCI bus.",
                parameters=types.Schema(type="OBJECT", properties={}),
            ),
        ]
    )
]