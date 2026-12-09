#!/usr/bin/env python3
import json, sys, pathlib, datetime

CONVO = pathlib.Path("docs/data/conversation.json")
ARCHIVE_DIR = CONVO.parent / "archive"
INDEX = CONVO.parent / "index.json"

MAX_BYTES = 200_000
KEEP_TAIL = 4  # turns kept in active file after rotation


def _load(path):
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text())
    except Exception:
        return []


def _rotate_if_needed():
    if not CONVO.exists() or CONVO.stat().st_size < MAX_BYTES:
        return
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    target = ARCHIVE_DIR / f"conversation-{ts}.json"
    turns = _load(CONVO)
    tail = turns[-KEEP_TAIL:]
    target.write_text(json.dumps(turns[:-KEEP_TAIL], indent=2, ensure_ascii=False))
    CONVO.write_text(json.dumps(tail, indent=2, ensure_ascii=False))
    idx = _load(INDEX)
    idx.append({"file": f"archive/{target.name}", "ts": ts})
    INDEX.write_text(json.dumps(idx, indent=2))


def main():
    msg = sys.argv[1]
    final = pathlib.Path(sys.argv[2]).read_text().strip()
    thinking = pathlib.Path(sys.argv[3]).read_text().strip() if len(sys.argv) > 3 else ""
    trace_path = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else None
    trace = _load(trace_path) if trace_path else []

    turn_assistant = {"role": "assistant", "content": final,
                      "ts": datetime.datetime.utcnow().isoformat() + "Z"}
    if thinking:
        turn_assistant["thinking"] = thinking
    if trace:
        turn_assistant["tool_trace"] = trace

    CONVO.parent.mkdir(parents=True, exist_ok=True)
    history = _load(CONVO)
    now = datetime.datetime.utcnow().isoformat() + "Z"
    history.append({"role": "user", "content": msg, "ts": now})
    history.append(turn_assistant)
    CONVO.write_text(json.dumps(history, indent=2, ensure_ascii=False))
    _rotate_if_needed()


if __name__ == "__main__":
    main()
