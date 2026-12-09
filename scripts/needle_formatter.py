#!/usr/bin/env python3
import json, os, subprocess, sys

NEEDLE_MODEL = os.environ.get("NEEDLE_MODEL", "models/needle2.cact")

def format_tool_call(prose: str, tool_schema: dict) -> dict | None:
    """
    Feed the model's prose intent + the tool schema to Needle 2.
    Returns a parsed {"name": ..., "args": {...}} dict, or None on failure.
    """
    payload = {
        "tools": tool_schema,
        "query": prose,
    }
    cmd = ["needle", "--model", NEEDLE_MODEL, "--json"]
    r = subprocess.run(
        cmd, input=json.dumps(payload), capture_output=True, text=True, timeout=60
    )
    if r.returncode != 0:
        sys.stderr.write(f"needle failed: {r.stderr}\n")
        return None
    try:
        return json.loads(r.stdout)
    except Exception:
        return None
