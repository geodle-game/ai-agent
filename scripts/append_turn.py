#!/usr/bin/env python3
import json, sys, pathlib, datetime, re

CONVO = pathlib.Path("docs/data/conversation.json")
CONVO.parent.mkdir(parents=True, exist_ok=True)

msg = sys.argv[1]
reply = pathlib.Path(sys.argv[2]).read_text()

# Drop reasoning trace if the model emitted one
reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.S)

# Drop known llama.cpp noise lines (banner, REPL, timings, spinner frames)
noise = (
    "llama_", "Loading model", "available commands:", "build      :",
    "model      :", "ftype      :", "modalities :", "[ Prompt:",
    "Exiting", "> User:", "> Assistant:", "/exit", "/regen", "/clear",
    "/read", "/glob", "▄▄", "██", "▀▀",
)
kept = []
for line in reply.splitlines():
    s = line.strip()
    if not s:
        kept.append("")
        continue
    if s.startswith(noise):
        continue
    if re.fullmatch(r"[|\-\\/\b\s]+", s):   # spinner frames like |-\|/
        continue
    kept.append(line)
reply = "\n".join(kept).strip()

# If a prompt echo slipped through, keep only what follows the last "Assistant:"
if "Assistant:" in reply:
    reply = reply.rsplit("Assistant:", 1)[1].strip()

history = json.loads(CONVO.read_text()) if CONVO.exists() else []
now = datetime.datetime.utcnow().isoformat() + "Z"
history.append({"role": "user",      "content": msg,   "ts": now})
history.append({"role": "assistant", "content": reply, "ts": now})
CONVO.write_text(json.dumps(history, indent=2, ensure_ascii=False))
