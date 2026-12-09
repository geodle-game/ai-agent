#!/usr/bin/env python3
import json, os, re, subprocess, sys, pathlib

from build_prompt import build
from tools import TOOLS
from needle_formatter import format_tool_call

MODEL = os.environ.get("MODEL_PATH", "models/runtime/granite.gguf")
MAX_ITERS = 4
MAX_NUDGES = 2
LLAMA_BIN = os.environ["LLAMA_BIN"]

TOOL_SCHEMA = [
    {"name": "write_file", "description": "Write text to a file in the workspace.",
     "parameters": {"type": "object", "properties": {
         "path": {"type": "string"}, "content": {"type": "string"}},
         "required": ["path", "content"]}},
    {"name": "read_file", "description": "Read a file back from the workspace.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
         "required": ["path"]}},
    {"name": "list_files", "description": "List files in a workspace directory.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string", "default": "."}}}},
    {"name": "run_shell", "description": "Run a shell command in the workspace (60s timeout).",
     "parameters": {"type": "object", "properties": {"cmd": {"type": "string"}},
         "required": ["cmd"]}},
]

TOOL_TAG_RE = re.compile(
    r"<(?:tool|tools|tool_call|function_call)>\s*(\{.*?\})\s*</(?:tool|tools|tool_call|function_call)>",
    re.S,
)
THINK_RE = re.compile(r"<think>(.*?)</think>", re.S)
THINK_ORPHAN_RE = re.compile(r"^(.*?)</think>", re.S)
TRUNCATION_RE = re.compile(r"(^|\n)\s*\.\.\.\s*($|\n)")

INTENT_HINTS = (
    "tool to use", "content to write", "write_file", "read_file",
    "run_shell", "list_files", "i'll use", "i will use", "let me use",
    "calling the tool", "using the tool",
)

FORMAT_NUDGE = (
    "You did not emit a parsable tool call, or your file content was truncated. "
    "If you need a tool, respond with EXACTLY this JSON block and nothing else:\n"
    '<tool>{"name": "TOOL_NAME", "args": {"arg": "value"}}</tool>\n'
    'For write_file, the arguments are {"path": "...", "content": "..."}.\n'
    "Write the COMPLETE content. Never use '...' or placeholders.\n"
    "If you do NOT need a tool, reply with your final answer and no tool syntax."
)


def run_llama(prompt: str) -> str:
    pathlib.Path("prompt.txt").write_text(prompt)
    cmd = [
        LLAMA_BIN, "-m", MODEL, "-f", "prompt.txt",
        "-n", "2048", "--temp", "0.4", "--top-p", "0.9",
        "--repeat-penalty", "1.05", "-c", "8192", "--no-display-prompt",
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


def _extract_json_objects(text: str):
    """Yield every balanced { ... } substring in text."""
    i = 0
    while i < len(text):
        if text[i] == "{":
            depth = 0
            for j in range(i, len(text)):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        yield text[i:j+1]
                        i = j
                        break
        i += 1


def parse_calls(text: str):
    calls = []
    for m in TOOL_TAG_RE.finditer(text):
        try:
            obj = json.loads(m.group(1))
        except Exception:
            continue
        c = _normalize_call(obj)
        if c:
            calls.append(c)
    if calls:
        return calls
    for blob in _extract_json_objects(text):
        try:
            obj = json.loads(blob)
        except Exception:
            continue
        c = _normalize_call(obj)
        if c and c["name"] in TOOLS:
            calls.append(c)
    return calls


def _call_truncated(call: dict) -> bool:
    if call["name"] != "write_file":
        return False
    content = call["args"].get("content", "") or ""
    return bool(TRUNCATION_RE.search(content)) or content.rstrip().endswith("...")


def _looks_like_intent(text: str) -> bool:
    low = text.lower()
    return any(h in low for h in INTENT_HINTS)


def strip_calls(text: str) -> str:
    text = TOOL_TAG_RE.sub("", text)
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
    nudges = 0

    for i in range(MAX_ITERS):
        out = run_llama(conversation)
        calls = parse_calls(out)

        if not calls and _looks_like_intent(out):
            print(f"[iter {i}] No tool call parsed but intent detected; trying Needle")
            formatted = format_tool_call(out, TOOL_SCHEMA)
            if formatted and formatted.get("name") in TOOLS:
                print(f"[iter {i}] Needle recovered tool call: {formatted['name']}")
                calls = [formatted]
            else:
                print(f"[iter {i}] Needle could not format a call")

        if calls and any(_call_truncated(c) for c in calls) and nudges < MAX_NUDGES:
            nudges += 1
            print(f"[iter {i}] Detected truncated write_file content; nudging ({nudges}/{MAX_NUDGES})")
            _, visible = split_think(out)
            conversation += (
                "\n\nAssistant: " + visible +
                "\n\nUser: " + FORMAT_NUDGE +
                "\n\nAssistant:"
            )
            continue

        if not calls:
            if nudges < MAX_NUDGES and _looks_like_intent(out):
                nudges += 1
                print(f"[iter {i}] Nudging ({nudges}/{MAX_NUDGES})")
                _, visible = split_think(out)
                conversation += (
                    "\n\nAssistant: " + visible +
                    "\n\nUser: " + FORMAT_NUDGE +
                    "\n\nAssistant:"
                )
                continue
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
    final = strip_calls(final).strip()

    pathlib.Path("response.txt").write_text(final)
    pathlib.Path("thinking.txt").write_text(thinking)
    pathlib.Path("tool_trace.json").write_text(json.dumps(trace, indent=2))


if __name__ == "__main__":
    main()
