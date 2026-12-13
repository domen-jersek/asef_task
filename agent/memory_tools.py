import json
from pathlib import Path
from threading import Lock


MEMORY_FILE = Path(__file__).with_name("memory.json")
MEMORY_LOCK = Lock()


def load_memory() -> dict:
    """Load stored information from disk."""

    if not MEMORY_FILE.exists():
        return {}

    return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))


def remember(key: str, value: str) -> str:
    """Store facts, associations or information for future requests.

    Use this tool when the user provides information that
    should be retained for later use.

    Preserve exact values and relationships between entities.
    Use distinct keys for distinct facts to avoid overwriting
    unrelated information.

    Args:
        key: A unique descriptive identifier for the fact.
        value: The complete information to retain.
    """

    with MEMORY_LOCK:
        memory = load_memory()
        memory[key] = value

        MEMORY_FILE.write_text(
            json.dumps(memory, indent=4, ensure_ascii=False),
            encoding="utf-8",
        )

    return f"Saved: {key}"


def recall(key: str) -> str:
    """Retrieve previously stored information.

    Args:
        key: The name of the information to retrieve.
    """

    with MEMORY_LOCK:
        memory = load_memory()

    return memory.get(key, "Information not found.")


def get_memory_context() -> str:
    """Return stored information as context for the model."""

    with MEMORY_LOCK:
        memory = load_memory()

    if not memory:
        return ""

    return json.dumps(memory, ensure_ascii=False)

def recall_memory() -> str:
    """Retrieve saved facts from previous conversations.

    Use this tool when the user asks about previously
    remembered information, preferences or personal facts.
    """
    with MEMORY_LOCK:
        memory = load_memory()

    return json.dumps(memory, ensure_ascii=False)