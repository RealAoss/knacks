"""Shared helpers for the test suite (standard library only)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folders free of __pycache__

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"


def load(skill: str, script: str):
    """Import skills/<skill>/scripts/<script> as a module."""
    path = SKILLS / skill / "scripts" / script
    name = "knacks_" + path.stem
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run_main(module, argv: list[str]) -> tuple[int, str, str]:
    """Call module.main(argv) and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = module.main([str(a) for a in argv])
        except SystemExit as exc:  # argparse errors
            code = exc.code if isinstance(exc.code, int) else 2
    return code, out.getvalue(), err.getvalue()


def snapshot(folder: Path) -> dict[str, bytes]:
    """Every file under folder with its bytes, to prove nothing was changed."""
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in sorted(folder.rglob("*")) if p.is_file()}
