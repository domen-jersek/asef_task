import json
import os
from urllib.request import Request, urlopen

from ollama import chat

BACKEND = os.getenv("MODEL_BACKEND", "ollama")
MODELS = {"ollama": "qwen3.5:2b", "openrouter": "qwen/qwen3.5-9b"}
MODEL = MODELS[BACKEND]


def _ask_openrouter(messages, schema):
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("Set OPENROUTER_API_KEY to use OpenRouter.")


    formatted_messages = []
    for message in messages:
        if message.get("images"):
            content = [{"type": "text", "text": message["content"]}]
            for image in message["images"]:
                url = f"data:{image['mime_type']};base64,{image['data']}"
                content.append({"type": "image_url", "image_url": {"url": url}})
            message = {"role": message["role"], "content": content}
        formatted_messages.append(message)


    payload = {
        "model": MODEL,
        "messages": formatted_messages, #messages,
        "temperature": 0,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "agent_action", "schema": schema},
        },
    }
    request = Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=120) as response:
            content = json.load(response)["choices"][0]["message"]["content"]
    except OSError as error:
        raise RuntimeError(f"OpenRouter request failed: {error}") from error
    #return json.loads(content)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        print("Invalid model response:", repr(content))
        raise


def ask_model(messages, actions):
    """Ask the model to choose its next action."""

    schema = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": actions,
            },
            "arguments": {
                "type": "object",
                "additionalProperties": True,
            },
            "answer": {
                "type": "string",
            },
        },
        "required": ["action", "arguments", "answer"],
        "additionalProperties": False,
    }

    if BACKEND == "openrouter":
        return _ask_openrouter(messages, schema)

    response = chat(
        model=MODEL,
        messages=messages,
        format=schema,
        think=True,
        keep_alive="20m",
        options={
            "temperature": 0,
            "num_ctx": 4096,
        },
    )

    print(f"Model time: {response.total_duration / 1e9:.2f} s")
    print(f"Generated tokens: {response.eval_count}")

    return json.loads(response.message.content)
