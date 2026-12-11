#!/usr/bin/env python3
"""Run any Python script or command under the single unified SOAR_HOME environment.

Sets SOAR_HOME, SOAR_BIN=SOAR_HOME, LD_LIBRARY_PATH/DYLD_LIBRARY_PATH, and prepends
`.dependencies/python-shims` + `.dependencies/pysoarlib/src` + `SOAR_HOME` to PYTHONPATH
so `Python_sml_ClientInterface`, `soar_sml`, and `pysoarlib` all bind to the exact same Soar.

Usage:
    python3 scripts/soar_env.py python3 .dependencies/agentgen/tools/run_agent.py ...
    python3 scripts/soar_env.py .dependencies/soar-env-factory/run --check
"""
from __future__ import annotations
import os
import platform
import subprocess
import sys
from pathlib import Path
from initialize import DEPS_DIR, ROOT, load_dotenv_local, reconfigure_utf8_stdio, resolve_soar_home


def build_unified_env() -> dict[str, str]:
    dotenv = load_dotenv_local()
    soar_bin = str(resolve_soar_home(dotenv))
    env = os.environ.copy()
    for k, v in dotenv.items():
        env.setdefault(k, v)
    env["SOAR_HOME"] = soar_bin
    env["SOAR_BIN"] = soar_bin
    env["PYTHONIOENCODING"] = "utf-8"

    ld_key = "DYLD_LIBRARY_PATH" if platform.system() == "Darwin" else "LD_LIBRARY_PATH"
    env[ld_key] = soar_bin + (os.pathsep + env[ld_key] if env.get(ld_key) else "")
    env["PATH"] = soar_bin + os.pathsep + env.get("PATH", "")

    py_parts = [
        str(DEPS_DIR / "python-shims"),
        str(ROOT / "scripts"),
        str(ROOT),
        soar_bin,
        str(DEPS_DIR / "pysoarlib" / "src"),
    ]
    if (DEPS_DIR / "soar-env-factory").is_dir():
        py_parts.append(str(DEPS_DIR / "soar-env-factory"))
    if env.get("PYTHONPATH"):
        py_parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(py_parts)
    return env


def main() -> int:
    reconfigure_utf8_stdio()
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 1
    cmd = list(sys.argv[1:])
    # Map leading `python` / `python3` to the active interpreter so Windows machines
    # without `python3` (or with the Microsoft Store stub) run identically to macOS/Linux.
    if Path(cmd[0]).name.lower() in ("python", "python3", "python.exe", "python3.exe"):
        cmd[0] = sys.executable
    env = build_unified_env()
    return subprocess.run(cmd, env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())
