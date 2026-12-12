# ASEF interview exercise

- `agent/` contains the first exercise, the agent for the Agent Programming Exercise (APE).
- `arvo/` is the working directory for the second exercise, running a project's existing unit tests inside one ARVO image.

### APE model selection (PowerShell)

To use OpenRouter (`qwen/qwen3.5-9b`),
set `OPENROUTER_API_KEY` in your environment and select the backend before startup:

```powershell
$env:MODEL_BACKEND = "openrouter"  # Set to "ollama" to switch back.
.\.venv\Scripts\python.exe agent\server.py --port 8317
```
