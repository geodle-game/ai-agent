#!/usr/bin/env python3
import json, sys, pathlib

CONVO = pathlib.Path("docs/data/conversation.json")
MAX_TURNS = 12

msg = sys.argv[1]
history = json.loads(CONVO.read_text()) if CONVO.exists() else []
history = history[-MAX_TURNS:]

parts = []
for turn in history:
    role = "User" if turn["role"] == "user" else "Assistant"
    parts.append(f"{role}: {turn['content'].strip()}")
parts.append(f"User: {msg.strip()}")
parts.append("Assistant:")

print("\n\n".join(parts))
