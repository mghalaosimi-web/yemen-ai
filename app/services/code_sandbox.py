"""Restricted Python Code Sandbox with AST safety check, stripped env, and timeout."""

from __future__ import annotations

import ast
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_BLOCKED_MODULES = {"os", "subprocess", "socket", "ctypes", "shutil", "pathlib", "http", "urllib", "importlib"}
_BLOCKED_CALLS = {"exec", "eval", "__import__", "open", "compile", "input"}


def _check_ast_safety(code: str) -> list[str]:
    issues: list[str] = []
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in _BLOCKED_MODULES:
                    issues.append(f"Blocked import: `{root}`")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            if root in _BLOCKED_MODULES:
                issues.append(f"Blocked import: `{root}`")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _BLOCKED_CALLS
        ):
            issues.append(f"Blocked builtin call: `{node.func.id}()`")
    return issues


def run_safe_python(code: str, timeout_sec: float = 4.0) -> dict[str, Any]:
    src = (code or "").strip()
    if not src:
        raise ValueError("Code cannot be empty.")
    try:
        issues = _check_ast_safety(src)
    except SyntaxError as exc:
        return {"ok": False, "stdout": "", "stderr": f"SyntaxError: {exc}", "exit_code": 2, "blocked": False}

    if issues:
        return {"ok": False, "stdout": "", "stderr": "; ".join(issues), "exit_code": 1, "blocked": True}

    with tempfile.TemporaryDirectory() as tmpdir:
        script = Path(tmpdir) / "snippet.py"
        script.write_text(src, encoding="utf-8")
        try:
            proc = subprocess.run(  # noqa: S603
                [sys.executable, "-I", str(script)],
                check=False,
                capture_output=True,
                text=True,
                timeout=max(1.0, min(8.0, float(timeout_sec))),
                cwd=tmpdir,
                env={"PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1"},
            )
            return {
                "ok": proc.returncode == 0,
                "stdout": proc.stdout[:4000],
                "stderr": proc.stderr[:2000],
                "exit_code": proc.returncode,
                "blocked": False,
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "stdout": "", "stderr": "Execution timed out.", "exit_code": 124, "blocked": False}
