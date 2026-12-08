#!/usr/bin/env python3
import json, sys, pathlib, datetime

CONVO = pathlib.Path("docs/data/conversation.json")
CONVO.parent.mkdir(parents=True, exist_ok=True)

msg = sys.argv[1]
reply = pathlib.Path(sys.argv[2]).read_text().strip()

# Strip llama.cpp timing/log noise if present
reply = "\n".join(
    line for line in reply.splitlines()
    if not line.startswith("llama_")
).strip()

history = json.loads(CONVO.read_text()) if CONVO.exists() else []
now = datetime.datetime.utcnow().isoformat() + "Z"
history.append({"role": "user",      "content": msg,   "ts": now})
history.append({"role": "assistant", "content": reply, "ts": now})
CONVO.write_text(json.dumps(history, indent=2, ensure_ascii=False))
