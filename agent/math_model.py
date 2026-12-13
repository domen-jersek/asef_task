"""Answer integer-valued math questions with local Ollama inference."""

# Earlier experiment with a dedicated local math model.
# Kept for reference; not used by the final agent.

import json
from urllib.request import Request, urlopen


def answer_math(prompt: str) -> str:
    payload = {
        "model": "qwen2.5:1.5b",
        "messages": [
            {"role": "system", "content": "First write the calculation step by step in calculation. Then put the final integer in answer."},
            {"role": "user", "content": prompt},
        ],
        "format": {
            "type": "object",
            "properties": {"calculation": {"type": "string"}, "answer": {"type": "integer"}},
            "required": ["calculation", "answer"],
        },
        "stream": False,
        "options": {"temperature": 0, "num_ctx": 2048},
    }
    request = Request("http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=90) as response:
            content = json.load(response)["message"]["content"]
        answer = json.loads(content)["answer"]
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(f"Local Ollama request failed: {error}") from error
    if type(answer) is not int:
        raise RuntimeError("Expected an integer answer from Ollama")
    return str(answer)
