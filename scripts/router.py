#!/usr/bin/env python3
import json, os, subprocess, sys, pathlib, urllib.request

MODEL_DIR = pathlib.Path("models/runtime")
MODEL_DIR.mkdir(parents=True, exist_ok=True)

CODE_KEYWORDS = [
    "write", "run", "script", "debug", "function", "code", "file",
    "create", "edit", "modify", "python", "javascript", "shell", "bash",
    "compile", "test", "refactor", "syntax", "algorithm", "program",
    "fix", "implement", "class", "import", "error", "bug",
]

REGISTRY_REPO = "geodle-game/model-registry"
REGISTRY_TAG  = "v1.0"
RELEASE_BASE  = f"https://github.com/{REGISTRY_REPO}/releases/download/{REGISTRY_TAG}"
API_URL       = f"https://api.github.com/repos/{REGISTRY_REPO}/releases/tags/{REGISTRY_TAG}"


def choose_model(message: str) -> str:
    lower = message.lower()
    if any(kw in lower for kw in CODE_KEYWORDS):
        return "qwen2.5-coder-7b"
    return "granite-4.1-3b"


def _list_assets() -> list:
    try:
        req = urllib.request.Request(API_URL, headers={"User-Agent": "router"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        return [a["name"] for a in data.get("assets", [])]
    except Exception as e:
        return [f"<could not list assets: {e}>"]


def _download(asset: str) -> pathlib.Path:
    url = f"{RELEASE_BASE}/{asset}"
    out = MODEL_DIR / asset
    print(f"GET {url}")
    r = subprocess.run(
        ["curl", "-L", "-f", "--retry", "3", "--retry-delay", "2",
         "-o", str(out), url],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        print(f"ERROR downloading {asset}")
        print("Assets available in release:")
        for name in _list_assets():
            print(f"  - {name}")
        sys.exit(1)
    return out


def _reassemble(parts: list, out_name: str) -> pathlib.Path:
    out = MODEL_DIR / out_name
    with open(out, "wb") as f:
        for p in parts:
            f.write((MODEL_DIR / p).read_bytes())
    for p in parts:
        (MODEL_DIR / p).unlink()
    return out


def download_qwen() -> pathlib.Path:
    parts = [
        "qwen2.5-coder-7b-instruct-Q4_K_M-part01.gguf",
        "qwen2.5-coder-7b-instruct-Q4_K_M-part02.gguf",
        "qwen2.5-coder-7b-instruct-Q4_K_M-part03.gguf",
    ]
    for p in parts:
        _download(p)
    return _reassemble(parts, "qwen.gguf")


def download_granite() -> pathlib.Path:
    parts = [
        "granite-4.1-3b-UD-Q4_K_XL-part01.gguf",
        "granite-4.1-3b-UD-Q4_K_XL-part02.gguf",
    ]
    for p in parts:
        _download(p)
    return _reassemble(parts, "granite.gguf")


def main():
    msg = sys.argv[1]
    choice = choose_model(msg)
    print(f"Router chose: {choice}")

    path = download_qwen() if choice == "qwen2.5-coder-7b" else download_granite()

    print(f"Model assembled at: {path}")
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.write(f"MODEL_PATH={path}\n")
        f.write(f"MODEL_CHOICE={choice}\n")


if __name__ == "__main__":
    main()
