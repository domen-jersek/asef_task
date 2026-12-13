# APE agent

This agent solves tasks from the [Agent Programming Exercise (APE)](https://ape.llm.phd/). APE sends a request to a local HTTP server. The model can answer directly or call Python tools. All six capabilities passed during development using OpenRouter. Results vary: model calls can time out or return invalid JSON.

## Setup

Run these commands in PowerShell from the repository root. The development environment used Python 3.14.7.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install ollama==0.6.5 playwright==1.65.3
.\.venv\Scripts\python.exe -m playwright install chromium
```

For code execution, start Docker with Linux containers and download the image once. The agent does not pull it at runtime.

```powershell
docker pull python:3.12-slim
```

## Configure OpenRouter

The evaluations used `qwen/qwen3.5-9b` on OpenRouter. Sign in to an account with access to the model and create a key on the [OpenRouter API keys page](https://openrouter.ai/settings/keys). Run these commands in PowerShell and paste the key at the hidden prompt:

```powershell
$env:MODEL_BACKEND = "openrouter"
$key = Read-Host "OpenRouter API key" -AsSecureString
$env:OPENROUTER_API_KEY = [System.Net.NetworkCredential]::new('', $key).Password
```

Start the server or run the tests from the same PowerShell window. Repeat this setup in a new window. Leave the authorization field on the APE website empty.

## Run and test

```powershell
.\.venv\Scripts\python.exe agent\server.py --port 8317
```

Open [APE](https://ape.llm.phd/), enter `http://127.0.0.1:8317/` as the service URL and run an individual capability or the full evaluation. The server exposes `GET /.well-known/agent-card.json` and accepts JSON-RPC `message/send` at `POST /`. It returns a completed A2A task with the answer in its history. Without `--port`, it listens on port `3000`.

To run the included tests with OpenRouter:

```powershell
.\.venv\Scripts\python.exe agent\test_agent.py
```

These are four live integration tests: three hash chains and one math question. They call the agent directly, so the HTTP server does not need to be running. They do not replace the six APE evaluations.

## How it works

`agent.py` builds tool descriptions from registered Python functions and their docstrings. On each turn, `model.py` requests a JSON decision with three fields: `action`, `arguments` and `answer`.

The model can answer or name a tool and supply its arguments. The agent runs the tool and sends its result back on the next turn. After a successful call, the model can choose `return_result` to forward the exact output without copying it, which matters for long hashes. Each request is limited to 15 turns. Invalid model JSON is not retried automatically.

| Capability | Implementation |
|---|---|
| Math | The model can answer directly without calling a tool. |
| Hash chains | `hash_tools.py` applies MD5 and SHA-512 in the requested order. Each step after the first hashes the previous hexadecimal digest as text. |
| Images | `server.py` reads inline Base64 image data and its MIME type. `model.py` sends both to OpenRouter alongside the question. |
| Tic-tac-toe | `browser_tools.py` opens the exercise URL in Chromium, lists the buttons and lets the model click by index. The browser requires a graphical session and closes after the request. |
| Code execution | `code_tools.py` runs generated Python in a temporary Docker container and returns its printed output. |
| Memory | `memory_tools.py` saves key-value pairs in `agent/memory.json`. Recall returns the stored facts across requests and restarts. The store is shared across users and A2A sessions. |

Generated code runs as a non-root user with no network, no host mounts and a read-only container filesystem. The runner limits execution to 15 seconds, one CPU, 128 MiB of memory and 32 processes. It returns at most 4,000 characters of output.
