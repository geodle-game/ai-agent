#!/usr/bin/env python3
import json, os, subprocess, sys

NEEDLE_MODEL = os.environ.get("NEEDLE_MODEL", "models/needle2.cact")


def format_tool_call(prose: str, tool_schema: list) -> dict | None:
    """
    Shell out to the Needle 2 CLI. Feed it the model's prose intent and
    the tool schema. Return a parsed {"name": ..., "args": {...}} dict,
    or None on failure.

    The exact CLI flags depend on the Needle version you installed.
    This uses the `needle run` form documented for v2:
        needle run --model <path> --tools <schema_json> --query <text>
    Adjust if your build expects different flags.
    """
    payload = {
        "tools": tool_schema,
        "query": prose,
    }
    cmd = [
        "needle", "run",
        "--model", NEEDLE_MODEL,
        "--tools", json.dumps(tool_schema),
        "--query", prose,
    ]
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60
        )
    except FileNotFoundError:
        sys.stderr.write("needle CLI not found on PATH\n")
        return None
    except subprocess.TimeoutExpired:
        sys.stderr.write("needle timed out\n")
        return None

    if r.returncode != 0:
        sys.stderr.write(f"needle failed: {r.stderr}\n")
        return None

    raw = r.stdout.strip()
    if not raw:
        return None

    # Needle may wrap the call in <tool_call>...</tool_call> or return bare JSON.
    if raw.startswith("<tool_call>"):
        raw = raw[len("<tool_call>"):].strip()
    if raw.endswith("</tool_call>"):
        raw = raw[:-len("</tool_call>")].strip()

    try:
        obj = json.loads(raw)
    except Exception:
        sys.stderr.write(f"needle returned non-JSON: {raw[:200]}\n")
        return None

    # Normalise to the same shape the agent loop expects.
    if isinstance(obj, list) and obj:
        obj = obj[0]
    if not isinstance(obj, dict):
        return None

    name = obj.get("name") or obj.get("tool")
    args = obj.get("arguments") or obj.get("args") or obj.get("parameters")
    if not name or not isinstance(args, dict):
        return None
    return {"name": name, "args": args}
