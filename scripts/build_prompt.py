#!/usr/bin/env python3
import json, pathlib, sys, re

CONVO = pathlib.Path("docs/data/conversation.json")
ARCHIVE_DIR = pathlib.Path("docs/data/archive")
SYSTEM = pathlib.Path("context/system.md")
MAX_TURNS = 12
MIN_TURNS = 6


def _load(path):
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text())
    except Exception:
        return []


def _recent_history():
    turns = _load(CONVO)
    # top up from the most recent archive if the active file is short
    if len(turns) < MIN_TURNS and ARCHIVE_DIR.exists():
        archives = sorted(ARCHIVE_DIR.glob("conversation-*.json"))
        if archives:
            prev = _load(archives[-1])
            turns = prev + turns
    return turns[-MAX_TURNS:]


def build(msg: str) -> str:
    system = SYSTEM.read_text().strip() if SYSTEM.exists() else ""
    parts = []
    if system:
        parts.append(f"System: {system}")
    for t in _recent_history():
        role = "User" if t.get("role") == "user" else "Assistant"
        parts.append(f"{role}: {t.get('content','').strip()}")
    parts.append(f"User: {msg.strip()}")
    parts.append("Assistant:")
    return "\n\n".join(parts)


def main():
    msg = sys.argv[1]
    sys.stdout.write(build(msg))


if __name__ == "__main__":
    main()
