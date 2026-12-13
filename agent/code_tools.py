import subprocess
from uuid import uuid4


def run_python(code: str) -> str:
    """Execute Python code and return its printed output.

    Use this tool for algorithmic problems, complex
    calculations, simulations and programmatic computations.

    Generate executable Python code rather than manually
    performing a large number of computational steps.

    Args:
        code: Complete Python source code.
              Print the final result using print().
    """

    if not isinstance(code, str) or not code.strip():
        raise ValueError("Python code is required.")

    name = f"agent-code-{uuid4().hex}"

    command = [
        "docker", "run",
        "--rm", "-i",
        "--name", name,
        "--pull", "never",
        "--network", "none",
        "--read-only",
        "--memory", "128m",
        "--cpus", "1",
        "--pids-limit", "32",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "python:3.12-slim",
        "python", "-I", "-B", "-"
    ]

    try:
        result = subprocess.run(
            command,
            input=code,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )

    except subprocess.TimeoutExpired:
        subprocess.run(
            ["docker", "rm", "-f", name],
            capture_output=True,
            timeout=5,
        )

        raise ValueError("Code execution timed out.")

    if result.returncode != 0:
        raise ValueError(result.stderr[:4000])

    return result.stdout.strip()[:4000]