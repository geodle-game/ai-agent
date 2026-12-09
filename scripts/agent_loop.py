#!/usr/bin/env python3
import json, os, re, subprocess, sys, pathlib

from build_prompt import build
from tools import TOOLS

MODEL = "models/nanbeige-reassembled.gguf"
MAX_ITERS = 3
LLAMA_BIN = os.environ["LLAMA_BIN"]

TOOL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
THINK_RE = re.compile(r"<think>(.*?)</think>", re.S)


def run_llama(prompt: str) -> str:
    pathlib.Path("prompt.txt").write_text(prompt)
    cmd = [
        LLAMA_BIN, "-m", MODEL, "-f", "prompt.txt",
        "-n", "512", "--temp", "0.7", "--top-p", "0.9",
        "--repeat-penalty", "1.1", "-c", "4096", "--no-display-prompt",
    ]
    if os.path.basename(LLAMA_BIN) == "llama-cli":
        cmd.append("-no-cnv")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit(f"llama exited {r.returncode}")
    return r.stdout


def parse_calls(text: str):
    calls = []
    for m in TOOL_RE.finditer(text):
        try:
            obj = json.loads(m.group(1))
        except Exception:
            continue
        name = obj.get("name") or obj.get("tool")
        args = obj.get("args") or obj.get("arguments") or {}
        if name:
            calls.append({"name": name, "args": args})
    return calls


def strip_calls(text: str) -> str:
    return TOOL_RE.sub("", text).strip()


def split_think(text: str):
    m = THINK_RE.search(text)
    thinking = m.group(1).strip() if m else ""
    final = THINK_RE.sub("", text).strip()
    return thinking, final


def main():
    msg = sys.argv[1]
    conversation = build(msg)
    trace = []
    final_raw = ""

    for i in range(MAX_ITERS):
        out = run_llama(conversation)
        calls = parse_calls(out)

        if not calls:
            final_raw = out
            break

        _, visible = split_think(out)
        results = []
        for c in calls:
            fn = TOOLS.get(c["name"])
            if fn is None:
                res = f"error: unknown tool {c['name']}"
            else:
                try:
                    res = fn(**c["args"])
                except Exception as e:
                    res = f"error: {e}"
            results.append(res)
            trace.append({"iter": i, "call": c, "result": res})

        conversation += (
            "\n\n" + visible +
            "\n\n" + "\n\n".join(f"<tool_result>{r}</tool_result>" for r in results) +
            "\n\nAssistant:"
        )
    else:
        final_raw = out if 'out' in locals() else ""

    thinking, final = split_think(final_raw)
    pathlib.Path("response.txt").write_text(final)
    pathlib.Path("thinking.txt").write_text(thinking)
    pathlib.Path("tool_trace.json").write_text(json.dumps(trace, indent=2))


if __name__ == "__main__":
    main()
