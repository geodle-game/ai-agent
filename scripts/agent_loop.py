#!/usr/bin/env python3
import json, os, re, subprocess, sys, pathlib

from build_prompt import build
from tools import TOOLS

MODEL = os.environ.get("MODEL_PATH", "models/runtime/granite.gguf")
MAX_ITERS = 3
LLAMA_BIN = os.environ["LLAMA_BIN"]

# Granite / Hermes style
TOOL_CALL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
# Qwen2.5-Coder style
TOOLS_TAG_RE = re.compile(r"<tools>\s*(\{.*?\})\s*</tools>", re.S)
# Thinking
THINK_RE = re.compile(r"<think>(.*?)</think>", re.S)
THINK_ORPHAN_RE = re.compile(r"^(.*?)</think>", re.S)
# Fallback bare JSON
BARE_JSON_RE = re.compile(r"\{[^{}]*\"(?:name|tool)\"[^{}]*\}", re.S)


def run_llama(prompt: str) -> str:
    pathlib.Path("prompt.txt").write_text(prompt)
    cmd = [
        LLAMA_BIN, "-m", MODEL, "-f", "prompt.txt",
        "-n", "512", "--temp", "0.7", "--top-p", "0.9",
        "--repeat-penalty", "1.1", "-c", "4096", "--no-display-prompt",
    ]
    if os.path.basename(LLAMA_BIN) == "llama-cli":
        cmd.append("-no-cnv")
    if "granite" in MODEL:
        cmd.append("--jinja")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit(f"llama exited {r.returncode}")
    return r.stdout


def _normalize_call(obj: dict):
    name = obj.get("name") or obj.get("tool")
    if not name:
        return None
    args = obj.get("args") or obj.get("arguments") or obj.get("parameters")
    if not isinstance(args, dict):
        args = {k: v for k, v in obj.items() if k not in ("name", "tool")}
    return {"name": name, "args": args}


def parse_calls(text: str):
    calls = []
    for regex in (TOOL_CALL_RE, TOOLS_TAG_RE):
        for m in regex.finditer(text):
            try:
                obj = json.loads(m.group(1))
            except Exception:
                continue
            c = _normalize_call(obj)
            if c:
                calls.append(c)
    if calls:
        return calls
    for m in BARE_JSON_RE.finditer(text):
        try:
            obj = json.loads(m.group(0))
        except Exception:
            continue
        c = _normalize_call(obj)
        if c and c["name"] in TOOLS:
            calls.append(c)
    return calls


def strip_calls(text: str) -> str:
    text = TOOL_CALL_RE.sub("", text)
    text = TOOLS_TAG_RE.sub("", text)
    return text.strip()


def split_think(text: str):
    m = THINK_RE.search(text)
    if m:
        return m.group(1).strip(), THINK_RE.sub("", text).strip()
    m = THINK_ORPHAN_RE.search(text)
    if m:
        return m.group(1).strip(), text[m.end():].strip()
    return "", text.strip()


def main():
    msg = sys.argv[1]
    if not pathlib.Path(MODEL).exists():
        raise SystemExit(f"ERROR: MODEL_PATH does not exist: {MODEL}")
    print(f"Using model: {MODEL}")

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
    final = strip_calls(final)
    final = BARE_JSON_RE.sub("", final).strip()

    pathlib.Path("response.txt").write_text(final)
    pathlib.Path("thinking.txt").write_text(thinking)
    pathlib.Path("tool_trace.json").write_text(json.dumps(trace, indent=2))


if __name__ == "__main__":
    main()
