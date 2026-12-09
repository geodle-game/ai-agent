
#!/usr/bin/env python3
import pathlib, subprocess, os

WORKSPACE = pathlib.Path("workspace").resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)
ALLOW_SHELL = os.environ.get("ALLOW_SHELL", "false").lower() == "true"


def _safe(path: str) -> pathlib.Path:
    target = (WORKSPACE / path).resolve()
    if WORKSPACE not in target.parents and target != WORKSPACE:
        raise ValueError(f"path escapes workspace: {path}")
    return target


def write_file(path: str, content: str = "") -> str:
    t = _safe(path)
    t.parent.mkdir(parents=True, exist_ok=True)
    t.write_text(content)
    return f"ok: wrote {len(content)} bytes to {path}"


def append_file(path: str, content: str = "") -> str:
    t = _safe(path)
    t.parent.mkdir(parents=True, exist_ok=True)
    with open(t, "a") as f:
        f.write(content)
    return f"ok: appended {len(content)} bytes to {path}"


def read_file(path: str) -> str:
    return _safe(path).read_text()


def list_files(path: str = ".") -> str:
    root = _safe(path)
    if not root.exists():
        return f"(empty: {path})"
    files = sorted(str(p.relative_to(WORKSPACE)) for p in root.rglob("*") if p.is_file())
    return "\n".join(files) if files else "(no files)"


def run_shell(cmd: str) -> str:
    if not ALLOW_SHELL:
        return "error: shell disabled (set ALLOW_SHELL=true)"
    try:
        r = subprocess.run(cmd, shell=True, cwd=WORKSPACE, capture_output=True,
                           text=True, timeout=60)
        return f"exit={r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    except subprocess.TimeoutExpired:
        return "error: timed out (60s)"


TOOLS = {
    "write_file": write_file,
    "append_file": append_file,
    "read_file": read_file,
    "list_files": list_files,
    "run_shell": run_shell,
}
