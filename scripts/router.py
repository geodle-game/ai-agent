#!/usr/bin/env python3
import os, subprocess, sys, pathlib

MODEL_DIR = pathlib.Path("models/runtime")
MODEL_DIR.mkdir(parents=True, exist_ok=True)

CODE_KEYWORDS = [
    "write", "run", "script", "debug", "function", "code", "file",
    "create", "edit", "modify", "python", "javascript", "shell", "bash",
    "compile", "test", "refactor", "syntax", "algorithm", "program",
    "fix", "implement", "class", "import", "error", "bug",
]

REGISTRY_REPO = "geodle-game/model-registry"
REGISTRY_TAG  = "v1.0"   # must match the release tag you dispatched


def choose_model(message: str) -> str:
    lower = message.lower()
    if any(kw in lower for kw in CODE_KEYWORDS):
        return "qwen2.5-coder-7b"
    return "granite-4.1-3b"


def _gh_download(pattern: str):
    subprocess.run(
        ["gh", "release", "download", REGISTRY_TAG,
         "--repo", REGISTRY_REPO,
         "--pattern", pattern,
         "--dir", str(MODEL_DIR),
         "--clobber"],
        check=True,
    )


def _reassemble(parts: list, out_name: str) -> pathlib.Path:
    out = MODEL_DIR / out_name
    with open(out, "wb") as f:
        for p in parts:
            f.write((MODEL_DIR / p).read_bytes())
    for p in parts:
        (MODEL_DIR / p).unlink()
    return out


def download_qwen() -> pathlib.Path:
    # 1500M parts from a ~4.4 GB Q4_K_M file -> 3 chunks
    parts = [
        "qwen2.5-coder-7b-instruct-Q4_K_M-part01.gguf",
        "qwen2.5-coder-7b-instruct-Q4_K_M-part02.gguf",
        "qwen2.5-coder-7b-instruct-Q4_K_M-part03.gguf",
    ]
    for p in parts:
        _gh_download(p)
    return _reassemble(parts, "qwen.gguf")


def download_granite() -> pathlib.Path:
    # 1150M parts from the ~2.3 GB UD-Q4_K_XL file -> 2 chunks
    parts = [
        "granite-4.1-3b-UD-Q4_K_XL-part01.gguf",
        "granite-4.1-3b-UD-Q4_K_XL-part02.gguf",
    ]
    for p in parts:
        _gh_download(p)
    return _reassemble(parts, "granite.gguf")


def main():
    msg = sys.argv[1]
    choice = choose_model(msg)
    print(f"Router chose: {choice}")

    if choice == "qwen2.5-coder-7b":
        path = download_qwen()
    else:
        path = download_granite()

    print(f"Model assembled at: {path}")
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.write(f"MODEL_PATH={path}\n")
        f.write(f"MODEL_CHOICE={choice}\n")


if __name__ == "__main__":
    main()
