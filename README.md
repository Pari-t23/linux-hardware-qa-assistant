# Local Linux Hardware Q&A Assistant

A security-hardened, local conversational CLI assistant that inspects a Linux machine's hardware specifications in real time and answers natural-language questions accurately without guessing or hallucinating.

---

## 1. Architecture & Execution Flow

Instead of allowing an LLM to generate arbitrary shell commands, the assistant follows a strict **Tool-Calling + Allow-List + Structured Normalization** pipeline:

```text
+-------------------------------------------------------------------+
| 1. User Natural-Language Query (Rich CLI)                         |
|    e.g., "Can I add more RAM, and how much?"                      |
+-------------------------------------------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| 2. LLM Orchestrator & Conversation Memory                         |
|    Selects only pre-defined tool names (no raw bash strings)      |
+-------------------------------------------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| 3. Safe Execution Engine (`assistant/executor.py`)                |
|    - Strict Allow-List verification                               |
|    - Subprocess execution with `shell=False` (no shell injection) |
|    - Non-root fallback (`/proc/meminfo` if `sudo dmidecode` fails)|
+-------------------------------------------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| 4. Deterministic Output Parsers                                   |
|    Normalizes raw stdout (`lscpu`, `lsblk`, `free`, `dmidecode`)  |
|    into clean, validated JSON schemas                             |
+-------------------------------------------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| 5. Grounded Answer Synthesis                                      |
|    LLM answers strictly from verified JSON data                   |
+-------------------------------------------------------------------+