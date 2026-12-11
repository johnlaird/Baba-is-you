#!/usr/bin/env python3
"""Initialize this Soar agent project workspace from provenance.json.

Safe to run repeatedly (idempotent). Works whether this template was cloned via `git`
or downloaded as a GitHub `.zip` archive, and handles private org repositories seamlessly
via `gh`, HTTPS git credentials, SSH, or git URL rewrites.

Assumes `SOAR_HOME` (Soar 9.6.6+) is already installed on the machine (in the environment,
`.env.local`, or `soar` on `PATH`) and verifies that `agent/load-agent.soar` loads cleanly.

Usage:
    python3 scripts/initialize.py                                    # Sync .dependencies/, verify SOAR_HOME, & build toolchains
    python3 scripts/initialize.py --deps-only                        # Sync .dependencies/ git repositories only
    python3 scripts/initialize.py --local-dep conventions=../conv    # Link a local working tree for cross-repo iteration
    python3 scripts/initialize.py --clear-local-deps                 # Remove local overrides and restore pinned releases
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPS_DIR = ROOT / ".dependencies"
PROV_FILE = ROOT / "provenance.json"
LOCAL_OVERRIDES_FILE = DEPS_DIR / ".local-overrides.json"
DISABLED_TEMPLATE_PUSH_URL = "DISABLED__CREATE_DEDICATED_TASK_REPO__SEE_GITHUB_WORKFLOW_SKILL"
MANAGED_HOOK_MARKER = "# soar-mvrp-managed-pre-push"


def is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    if hasattr(os.path, "isjunction") and os.path.isjunction(path):
        return True
    return False


def remove_link_or_tree(path: Path) -> None:
    """Safely remove a symlink/NTFS junction without traversing into its target, or remove a directory tree."""
    if is_link_or_junction(path):
        try:
            os.unlink(path)
            return
        except OSError:
            os.rmdir(path)
            return
    if path.exists():
        force_rmtree(path)


def reconfigure_utf8_stdio() -> None:
    """Prevent cp1252 UnicodeEncodeError crashes on Windows consoles/pipes."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def force_rmtree(path: Path) -> None:
    """Remove directory tree cleanly across Windows/macOS/Linux, including read-only .git packfiles."""
    if not path.exists():
        return

    def _chmod_retry(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
        except OSError:
            pass
        func(p)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_chmod_retry)
    else:
        shutil.rmtree(path, onerror=lambda fn, p, ei: _chmod_retry(fn, p, ei))


def load_dotenv_local() -> dict[str, str]:
    overrides: dict[str, str] = {}
    env_file = ROOT / ".env.local"
    if env_file.is_file():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            overrides[k.strip()] = v.strip().strip('"').strip("'")
    return overrides


def git_non_interactive_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    return env


def has_git_url_rewrite() -> bool:
    res = subprocess.run(
        ["git", "config", "--get-regexp", r"^url\..*\.insteadof"],
        capture_output=True, text=True
    )
    return res.returncode == 0 and bool(res.stdout.strip())


def gh_authenticated() -> bool:
    if not shutil.which("gh"):
        return False
    res = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True)
    return res.returncode == 0


def local_mirror_url(repo_slug: str, dotenv: dict[str, str]) -> str | None:
    """Detect sibling `../remotes/<org>/<repo>.git` (offline bundle) or SOAR_GIT_MIRROR_ROOT automatically."""
    candidates: list[Path] = []
    override = os.environ.get("SOAR_GIT_MIRROR_ROOT") or dotenv.get("SOAR_GIT_MIRROR_ROOT")
    if override:
        candidates.append(Path(override).expanduser())
    candidates.append(ROOT.parent / "remotes")
    for base in candidates:
        bare = (base / f"{repo_slug}.git").resolve()
        if bare.is_dir() and (bare / "HEAD").is_file():
            for req_sub in ("refs/heads", "refs/tags", "objects/info"):
                (bare / req_sub).mkdir(parents=True, exist_ok=True)
            return "file:///" + str(bare).replace("\\", "/").lstrip("/")
    return None


def candidate_urls(entry: dict[str, str], dotenv: dict[str, str]) -> tuple[list[str], bool]:
    mirror = local_mirror_url(entry["repo"], dotenv)
    if mirror:
        return [mirror], True
    repo_slug = entry["repo"]
    https_url = entry["url"]
    ssh_url = f"git@github.com:{repo_slug}.git"
    return [https_url, ssh_url], False


def load_local_overrides(cli_pairs: list[str], clear: bool, dotenv: dict[str, str], known_deps: set[str]) -> dict[str, str]:
    saved: dict[str, str] = {}
    if not clear and LOCAL_OVERRIDES_FILE.is_file():
        try:
            saved = json.loads(LOCAL_OVERRIDES_FILE.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
    if clear and LOCAL_OVERRIDES_FILE.is_file():
        LOCAL_OVERRIDES_FILE.unlink(missing_ok=True)

    # Environment / .env.local keys: SOAR_LOCAL_CONVENTIONS, SOAR_LOCAL_COMPETENCIES, SOAR_LOCAL_AGENTGEN, etc.
    for dep in known_deps:
        env_key = "SOAR_LOCAL_" + dep.upper().replace("-", "_")
        val = os.environ.get(env_key) or dotenv.get(env_key)
        if val:
            saved[dep] = str(Path(val).expanduser().resolve())

    for item in cli_pairs:
        if "=" not in item:
            raise RuntimeError(f"Invalid --local-dep {item!r}; expected <name>=<path> (e.g. conventions=../conventions)")
        k, v = item.split("=", 1)
        k = k.strip()
        p = Path(v.strip()).expanduser().resolve()
        if not p.is_dir():
            raise RuntimeError(f"--local-dep {k}={v}: directory does not exist: {p}")
        saved[k] = str(p)

    DEPS_DIR.mkdir(parents=True, exist_ok=True)
    if saved:
        LOCAL_OVERRIDES_FILE.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
    return saved


def link_local_override(dest: Path, target: Path) -> None:
    if is_link_or_junction(dest) or dest.exists():
        remove_link_or_tree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(str(target), str(dest), target_is_directory=True)
        return
    except OSError:
        if os.name == "nt":
            res = subprocess.run(["cmd", "/c", "mklink", "/J", str(dest), str(target)], capture_output=True, text=True)
            if res.returncode == 0:
                return
    shutil.copytree(target, dest)


def install_git_handcuffs() -> dict[str, str]:
    """Disarm accidental pushes to soar-agent-template and install a local pre-push guardrail hook."""
    info: dict[str, str] = {}
    git_dir = ROOT / ".git"
    if not git_dir.is_dir() or not shutil.which("git"):
        return info

    # 1. Disarm push URL if origin still points at soar-agent-template (unless maintainer override set)
    fetch_res = subprocess.run(["git", "remote", "get-url", "origin"], cwd=str(ROOT), capture_output=True, text=True)
    if fetch_res.returncode == 0:
        origin_url = fetch_res.stdout.strip()
        if "soar-agent-template" in origin_url.lower() and os.environ.get("SOAR_TEMPLATE_MAINTAINER") != "1":
            subprocess.run(
                ["git", "remote", "set-url", "--push", "origin", DISABLED_TEMPLATE_PUSH_URL],
                cwd=str(ROOT),
                check=False,
            )
            info["origin_push_lock"] = "armed (origin points to soar-agent-template; create a dedicated task repo before pushing)"
        else:
            info["origin_push_lock"] = f"origin={origin_url}"

    # 2. Install lightweight pre-push hook blocking direct main pushes and >1 MB .zip commits
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "pre-push"
    if not hook_path.exists() or MANAGED_HOOK_MARKER in hook_path.read_text(encoding="utf-8", errors="replace"):
        hook_script = f"""#!/bin/sh
{MANAGED_HOOK_MARKER}
# Blocks accidental direct pushes to main and >1MB .zip archive commits.
remote="$1"
while read local_ref local_sha remote_ref remote_sha; do
  if [ "$remote_ref" = "refs/heads/main" ] && [ "${{SOAR_ALLOW_MAIN_PUSH:-0}}" != "1" ]; then
    echo "ERROR [pre-push]: Direct push to 'main' is blocked." >&2
    echo "  Push a topic branch (e.g. git switch -c <initials>/<topic> && git push -u origin HEAD)" >&2
    echo "  and open a Draft PR (gh pr create --draft). Set SOAR_ALLOW_MAIN_PUSH=1 only for intentional admin overrides." >&2
    exit 1
  fi
  if [ "$local_sha" != "0000000000000000000000000000000000000000" ] && [ "${{SOAR_ALLOW_ZIP_PUSH:-0}}" != "1" ]; then
    if [ "$remote_sha" = "0000000000000000000000000000000000000000" ]; then
      range="$local_sha"
    else
      range="$remote_sha..$local_sha"
    fi
    bad_zips=$(git diff-tree --no-commit-id --name-only -r "$range" 2>/dev/null | grep -i '\\.zip$' || true)
    for z in $bad_zips; do
      if [ -f "$z" ]; then
        sz=$(wc -c < "$z" | tr -d ' ')
        if [ "${{sz:-0}}" -gt 1048576 ]; then
          echo "ERROR [pre-push]: Refusing to push archive '$z' (>1 MB). Commit unpacked source files or use GitHub Releases." >&2
          exit 1
        fi
      fi
    done
  fi
done
exit 0
"""
        hook_path.write_text(hook_script, encoding="utf-8", newline="\n")
        try:
            hook_path.chmod(0o755)
        except OSError:
            pass
        info["pre_push_hook"] = "installed (.git/hooks/pre-push)"
    return info


def fetch_into_repo(dest: Path, entry: dict[str, str], dotenv: dict[str, str]) -> None:
    repo_slug = entry["repo"]
    ref = entry["ref"]
    commit = entry.get("commit", "")
    env = git_non_interactive_env()

    if not is_link_or_junction(dest) and (dest / ".git").exists():
        cur = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(dest), capture_output=True, text=True
        )
        if cur.returncode == 0 and commit and cur.stdout.strip().startswith(commit[:12]):
            print(f"  [ok] {dest.name:<22} already at {ref} ({commit[:8]})")
            return

    if is_link_or_junction(dest) or dest.exists():
        remove_link_or_tree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    urls, using_local_mirror = candidate_urls(entry, dotenv)

    # Strategy 1: `gh repo clone` when authenticated and no local mirror / URL rewrite is active
    if not using_local_mirror and not has_git_url_rewrite() and gh_authenticated():
        cmd = [
            "gh", "repo", "clone", repo_slug, str(dest), "--",
            "-c", "core.longpaths=true", "-c", "core.autocrlf=false", "-q",
        ]
        res = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if res.returncode == 0:
            subprocess.run(["git", "config", "core.longpaths", "true"], cwd=str(dest), env=env, check=False)
            subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=str(dest), env=env, check=False)
            target = commit or ref
            chk = subprocess.run(
                ["git", "-c", "core.longpaths=true", "-c", "advice.detachedHead=false", "checkout", "-q", target],
                cwd=str(dest), env=env, capture_output=True, text=True
            )
            if chk.returncode == 0:
                actual = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=str(dest), capture_output=True, text=True
                ).stdout.strip()
                print(f"  [ok] {dest.name:<22} cloned via gh @ {ref} ({actual[:8]})")
                return
            errors.append(f"gh checkout {target}: {chk.stderr.strip()}")
        else:
            errors.append(f"gh clone {repo_slug}: {res.stderr.strip()}")
        if dest.exists():
            force_rmtree(dest)

    # Strategy 2: git fetch exact commit/tag over local mirror, HTTPS, URL-rewrites, or SSH
    for url in urls:
        dest.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(["git", "-c", "core.longpaths=true", "init", "-q"], cwd=str(dest), env=env, check=True)
            subprocess.run(["git", "config", "core.longpaths", "true"], cwd=str(dest), env=env, check=True)
            subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=str(dest), env=env, check=True)
            subprocess.run(["git", "remote", "add", "origin", url], cwd=str(dest), env=env, check=True)
            target = commit or ref
            f_res = subprocess.run(
                ["git", "-c", "safe.bareRepository=all", "-c", "core.longpaths=true", "fetch", "--depth", "1", "-q", "origin", target],
                cwd=str(dest), env=env, capture_output=True, text=True
            )
            if f_res.returncode != 0 and commit and ref:
                f_res = subprocess.run(
                    ["git", "-c", "safe.bareRepository=all", "-c", "core.longpaths=true", "fetch", "--depth", "50", "-q", "origin", ref],
                    cwd=str(dest), env=env, capture_output=True, text=True
                )
            if f_res.returncode != 0:
                errors.append(f"git fetch ({url}): {f_res.stderr.strip()}")
                force_rmtree(dest)
                continue

            co_target = commit if commit else "FETCH_HEAD"
            c_res = subprocess.run(
                ["git", "-c", "core.longpaths=true", "-c", "advice.detachedHead=false", "checkout", "-q", co_target],
                cwd=str(dest), env=env, capture_output=True, text=True
            )
            if c_res.returncode != 0:
                c_res = subprocess.run(
                    ["git", "-c", "core.longpaths=true", "-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD"],
                    cwd=str(dest), env=env, capture_output=True, text=True
                )
            if c_res.returncode != 0:
                errors.append(f"git checkout ({url}): {c_res.stderr.strip()}")
                force_rmtree(dest)
                continue

            actual = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=str(dest), capture_output=True, text=True
            ).stdout.strip()
            if commit and not actual.startswith(commit[:12]):
                raise RuntimeError(f"Pinned commit mismatch for {repo_slug}: expected {commit[:12]}, got {actual[:12]}")
            print(f"  [ok] {dest.name:<22} fetched @ {ref} ({actual[:8]})")
            return
        except Exception as exc:
            errors.append(f"{url}: {exc}")
            if dest.exists():
                force_rmtree(dest)

    joined = "\n    ".join(errors)
    raise RuntimeError(
        f"Could not clone private/shared dependency {repo_slug}.\n"
        f"  Ensure you are authenticated to GitHub (e.g., run `gh auth login` or configure SSH/HTTPS git credentials).\n"
        f"  Details:\n    {joined}"
    )


def _normalize_soar_dir(cand: Path) -> Path | None:
    markers = ("Python_sml_ClientInterface.py", "libSoar.so", "Soar.dll", "libSoar.dylib")
    if cand.is_dir():
        if any((cand / m).exists() for m in markers):
            return cand
        for sub in ("bin", "out"):
            sub_dir = cand / sub
            if sub_dir.is_dir() and any((sub_dir / m).exists() for m in markers):
                return sub_dir
    return None


def resolve_soar_home(dotenv: dict[str, str]) -> Path:
    """Resolve preexisting SOAR_HOME across SoarSuite/bin, SCons Soar/out, .env.local, and PATH."""
    for key in ("SOAR_HOME", "SOAR_BIN"):
        val = os.environ.get(key) or dotenv.get(key)
        if val:
            cand = Path(val).expanduser().resolve()
            found = _normalize_soar_dir(cand)
            if found is not None:
                return found
            if cand.is_dir():
                return (cand / "bin") if (cand / "bin").is_dir() else cand

    soar_exe = shutil.which("soar")
    if soar_exe:
        parent = Path(soar_exe).resolve().parent
        return _normalize_soar_dir(parent) or parent

    for ld_key in ("DYLD_LIBRARY_PATH", "LD_LIBRARY_PATH"):
        for part in os.environ.get(ld_key, "").split(os.pathsep):
            if part.strip():
                found = _normalize_soar_dir(Path(part.strip()).expanduser().resolve())
                if found is not None:
                    return found

    raise RuntimeError(
        "SOAR_HOME is not set (and `soar` was not found on PATH).\n"
        "Set SOAR_HOME in your environment or in `.env.local` pointing to your Soar 9.6.6a2+ bin/ (or out/) directory\n"
        "(from the `Soar 9.6.6a2-draft-20261210` / `fix/lean4-kernel-defects` build, not stock 9.6.6),\n"
        "then re-run `python3 scripts/initialize.py`."
    )


def detect_sml_python_minor(soar_bin: Path) -> str | None:
    """Inspect compiled _Python_sml_ClientInterface binary for non-ABI3 Python minor version link (e.g. '3.12')."""
    import re
    for ext in ("_Python_sml_ClientInterface.pyd", "_Python_sml_ClientInterface.so", "_Python_sml_ClientInterface.dylib"):
        p = soar_bin / ext
        if p.is_file():
            data = p.read_bytes()
            m = re.search(rb"python3\.?(\d{1,2})", data, re.IGNORECASE)
            if m:
                return f"3.{int(m.group(1))}"
    return None


def is_supported_soar_version(ver: str) -> bool:
    """Require Soar 9.6.6a2+ (or 9.6.50 / 9.6.7+), rejecting 9.6.5 and stock 9.6.6 which lack $ and EBC fixes."""
    import re
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)(?:([a-zA-Z]+)(\d+))?", ver.strip())
    if not m:
        return True
    maj, mn, pat = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if (maj, mn) > (9, 6):
        return True
    if (maj, mn) < (9, 6):
        return False
    if pat >= 7:
        return True
    if pat < 6:
        return False
    # pat == 6: stock '9.6.6' has no pre/post tag here; require 9.6.6a2+
    tag = (m.group(4) or "").lower()
    num = int(m.group(5)) if m.group(5) else 0
    if not tag:
        return False
    return tag > "a" or (tag == "a" and num >= 2)


def write_unified_python_shims(soar_bin: Path) -> Path:
    """Create .dependencies/python-shims/soar_sml.py bound strictly to SOAR_HOME so no tool ever hits a second Soar."""
    shim_dir = DEPS_DIR / "python-shims"
    shim_dir.mkdir(parents=True, exist_ok=True)
    shim_code = f'''"""Auto-generated by scripts/initialize.py: binds `import soar_sml` strictly to SOAR_HOME."""
import os, sys
from pathlib import Path

def _pick_soar_bin() -> str:
    raw = os.environ.get("SOAR_HOME") or os.environ.get("SOAR_BIN") or {str(soar_bin)!r}
    p = Path(raw).expanduser().resolve()
    markers = ("Python_sml_ClientInterface.py", "libSoar.so", "Soar.dll", "libSoar.dylib")
    if not any((p / m).exists() for m in markers):
        for sub in ("bin", "out"):
            if (p / sub).is_dir() and any((p / sub / m).exists() for m in markers):
                p = p / sub
                break
    return str(p)

_SOAR_BIN = _pick_soar_bin()
if hasattr(os, "add_dll_directory") and os.path.isdir(_SOAR_BIN):
    os.add_dll_directory(_SOAR_BIN)
if _SOAR_BIN not in sys.path:
    sys.path.insert(0, _SOAR_BIN)
from Python_sml_ClientInterface import *  # noqa: F401,F403,E402
'''
    (shim_dir / "soar_sml.py").write_text(shim_code, encoding="utf-8")
    return shim_dir


def verify_soar_load(soar_bin: Path) -> str:
    want_py = detect_sml_python_minor(soar_bin)
    cur_py = f"{sys.version_info.major}.{sys.version_info.minor}"
    if want_py and want_py != cur_py:
        raise RuntimeError(
            f"Python version mismatch for SOAR_HOME={soar_bin}:\n"
            f"  `_Python_sml_ClientInterface` was compiled for Python {want_py}, "
            f"but the current interpreter is Python {cur_py} ({sys.executable}).\n"
            f"  Re-run using Python {want_py} (e.g. `python{want_py} scripts/initialize.py` or `py -{want_py} scripts/initialize.py`), "
            f"or rebuild Soar's `sml_python` target under Python {cur_py}."
        )

    code = f"""
import os, sys
soar_bin = {str(soar_bin)!r}
if hasattr(os, "add_dll_directory") and os.path.isdir(soar_bin):
    os.add_dll_directory(soar_bin)
sys.path.insert(0, soar_bin)
import Python_sml_ClientInterface as sml
k = sml.Kernel.CreateKernelInCurrentThread(True, sml.Kernel.kSuppressListener)
a = k.CreateAgent("init_check")
os.chdir({str(ROOT / "agent")!r})
out = a.ExecuteCommandLine("source load-agent.soar")
ver = k.GetSoarKernelVersion()
prods = len([ln for ln in a.ExecuteCommandLine("print").splitlines() if ln.strip()])
k.Shutdown()
if "Error" in out or "error:" in out.lower():
    raise SystemExit(out)
print(f"{{ver}}|Soar {{ver}} (SOAR_HOME={{soar_bin}}) loaded agent/load-agent.soar ({{prods}} competency rules)")
"""
    env = os.environ.copy()
    env["SOAR_HOME"] = str(soar_bin)
    env["PYTHONIOENCODING"] = "utf-8"
    ld_key = "DYLD_LIBRARY_PATH" if platform.system() == "Darwin" else "LD_LIBRARY_PATH"
    env[ld_key] = str(soar_bin) + os.pathsep + env.get(ld_key, "")
    env["PATH"] = str(soar_bin) + os.pathsep + env.get("PATH", "")
    res = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    if res.returncode == 0 and "|" in res.stdout.strip():
        ver, msg = res.stdout.strip().splitlines()[-1].split("|", 1)
        if not is_supported_soar_version(ver):
            raise RuntimeError(
                f"Unsupported Soar kernel version '{ver}' at SOAR_HOME={soar_bin}.\n"
                f"  This pipeline requires Soar 9.6.6a2+ (`Soar 9.6.6a2-draft-20261210` / `fix/lean4-kernel-defects` build),\n"
                f"  NOT stock 9.6.6 or 9.6.5, because `soar-library v2.51` relies on the `$` constant-match and EBC fixes."
            )
        return msg
    err_tail = res.stderr.strip().splitlines()[-1] if res.stderr.strip() else res.stdout.strip()
    raise RuntimeError(f"Soar verification failed using SOAR_HOME={soar_bin}: {err_tail}")


def verify_env_factory(soar_bin: Path) -> str:
    sef_dir = DEPS_DIR / "soar-env-factory"
    pysoar_src = DEPS_DIR / "pysoarlib" / "src"
    if not sef_dir.is_dir():
        return "not present"
    env = os.environ.copy()
    env["SOAR_HOME"] = str(soar_bin)
    ld_key = "DYLD_LIBRARY_PATH" if platform.system() == "Darwin" else "LD_LIBRARY_PATH"
    env[ld_key] = str(soar_bin) + os.pathsep + env.get(ld_key, "")
    py_parts = [str(sef_dir)]
    if pysoar_src.is_dir():
        py_parts.append(str(pysoar_src))
    py_parts.append(str(soar_bin))
    if env.get("PYTHONPATH"):
        py_parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(py_parts)
    code = "import pysoarlib, harness.runner, harness.connector; print('ready (soar-env-factory harness + pysoarlib importable)')"
    res = subprocess.run([sys.executable, "-c", code], cwd=str(sef_dir), env=env, capture_output=True, text=True)
    if res.returncode == 0:
        return res.stdout.strip()
    err_tail = res.stderr.strip().splitlines()[-1] if res.stderr.strip() else res.stdout.strip()
    return f"warning: {err_tail}"


def find_lake() -> str | None:
    found = shutil.which("lake")
    if found:
        return found
    bin_name = "lake.exe" if os.name == "nt" else "lake"
    elan_roots: list[Path] = []
    if os.environ.get("ELAN_HOME"):
        elan_roots.append(Path(os.environ["ELAN_HOME"]).expanduser())
    elan_roots.append(Path.home() / ".elan")
    for root in elan_roots:
        cand = root / "bin" / bin_name
        if cand.is_file():
            return str(cand)
    return None


def find_node_and_npm() -> tuple[str | None, str | None]:
    """Locate node and npm even when a GUI IDE on macOS/Linux/Windows inherits a minimal PATH."""
    node_cmd = shutil.which("node")
    npm_cmd = shutil.which("npm")
    if node_cmd and npm_cmd:
        return node_cmd, npm_cmd

    extra_dirs: list[Path] = []
    if os.name == "nt":
        for pf in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if pf:
                extra_dirs.append(Path(pf) / "nodejs")
    else:
        extra_dirs.extend([Path("/opt/homebrew/bin"), Path("/usr/local/bin")])
        nvm_vers = Path.home() / ".nvm" / "versions" / "node"
        if nvm_vers.is_dir():
            extra_dirs.extend(sorted((p / "bin" for p in nvm_vers.iterdir() if (p / "bin").is_dir()), reverse=True))

    node_name = "node.exe" if os.name == "nt" else "node"
    npm_name = "npm.cmd" if os.name == "nt" else "npm"
    for d in extra_dirs:
        if not node_cmd and (d / node_name).is_file():
            node_cmd = str(d / node_name)
        if not npm_cmd and (d / npm_name).is_file():
            npm_cmd = str(d / npm_name)
        if node_cmd and npm_cmd:
            break
    return node_cmd, npm_cmd


def build_mcp_if_available() -> str:
    mcp_dir = DEPS_DIR / "soar-code-extension"
    mcp_js = mcp_dir / "dist" / "mcpServer.js"
    if mcp_js.is_file():
        return f"ready ({mcp_js.relative_to(ROOT)})"
    offline_dist = ROOT.parent / "offline-cache" / "soar-code-extension-dist"
    if (offline_dist / "mcpServer.js").is_file():
        shutil.copytree(offline_dist, mcp_dir / "dist", dirs_exist_ok=True)
        return f"copied prebuilt offline bundle ({mcp_js.relative_to(ROOT)})"
    node_cmd, npm_cmd = find_node_and_npm()
    if not npm_cmd or not node_cmd:
        return "skipped (install Node.js 22+ and re-run initialize.py to enable Soar MCP)"
    ver_res = subprocess.run([node_cmd, "-p", "process.versions.node"], capture_output=True, text=True)
    if ver_res.returncode == 0:
        major = int(ver_res.stdout.strip().split(".")[0])
        if major < 22:
            return f"skipped (Soar MCP v0.9.0 requires Node.js 22+, found v{ver_res.stdout.strip()})"
    env = os.environ.copy()
    env["PATH"] = str(Path(node_cmd).parent) + os.pathsep + env.get("PATH", "")
    print("[build] Building Soar MCP server in .dependencies/soar-code-extension ...")
    ci = subprocess.run([npm_cmd, "ci", "--no-audit", "--no-fund"], cwd=str(mcp_dir), env=env, capture_output=True, text=True)
    if ci.returncode != 0:
        ci = subprocess.run([npm_cmd, "install", "--no-audit", "--no-fund"], cwd=str(mcp_dir), env=env, capture_output=True, text=True)
    if ci.returncode != 0:
        return f"npm install failed: {ci.stderr.strip()[:200]}"
    comp = subprocess.run([npm_cmd, "run", "compile"], cwd=str(mcp_dir), env=env, capture_output=True, text=True)
    if comp.returncode != 0 or not mcp_js.is_file():
        return f"npm compile failed: {comp.stderr.strip()[:200]}"
    return f"built ({mcp_js.relative_to(ROOT)})"


def build_lean_if_available() -> str:
    ag_root = DEPS_DIR / "agentgen"
    bin_ext = ".exe" if os.name == "nt" else ""
    soar_lean = ag_root / "cmcsoar" / ".lake" / "build" / "bin" / f"soar-lean{bin_ext}"
    worldcheck = ag_root / "agentgen" / ".lake" / "build" / "bin" / f"worldcheck{bin_ext}"
    rosiegen = ag_root / "agentgen" / ".lake" / "build" / "bin" / f"rosiegen{bin_ext}"
    if soar_lean.is_file() and worldcheck.is_file() and rosiegen.is_file():
        return "ready (soar-lean, agentgen, worldcheck, rosiegen already built)"
    lake = find_lake()
    if not lake:
        return (
            "skipped (Lean 4 / elan not found; install elan or run "
            "`bash .dependencies/agentgen/install-lean-sandbox.sh` in Linux sandboxes, then re-run initialize.py)"
        )
    env = os.environ.copy()
    elan_bin = str(Path(lake).parent)
    env["PATH"] = elan_bin + os.pathsep + env.get("PATH", "")
    env.setdefault("LEAN_NUM_THREADS", "2")

    print("[build] Building Lean 4 formal Soar spec & soar-lean oracle (.dependencies/agentgen/cmcsoar) ...")
    for tgt in ("CMC", "Soar", "soar-lean"):
        r1 = subprocess.run([lake, "build", tgt], cwd=str(ag_root / "cmcsoar"), env=env)
        if r1.returncode != 0:
            return f"failed building cmcsoar:{tgt} (check Lean 4.35.0 toolchain)"

    print("[build] Building Lean 4 generators & checkers (.dependencies/agentgen/agentgen) ...")
    for tgt in ("agentgen", "worldcheck", "rosiegen"):
        r2 = subprocess.run([lake, "build", tgt], cwd=str(ag_root / "agentgen"), env=env)
        if r2.returncode != 0:
            return f"failed building agentgen:{tgt}"
    return "built (soar-lean, agentgen, worldcheck, rosiegen)"


def main() -> int:
    reconfigure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deps-only", action="store_true", help="Only clone/verify .dependencies/ git repositories")
    ap.add_argument(
        "--local-dep",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="Link .dependencies/<NAME> to a local working tree for cross-repo iteration (repeatable)",
    )
    ap.add_argument(
        "--clear-local-deps",
        action="store_true",
        help="Clear any saved --local-dep overrides and restore pinned release checkouts",
    )
    args = ap.parse_args()

    if not (ROOT / ".git").exists() and shutil.which("git"):
        subprocess.run(["git", "init", "-b", "main", "-q"], cwd=str(ROOT), check=False)

    handcuffs = install_git_handcuffs()

    prov = json.loads(PROV_FILE.read_text(encoding="utf-8"))
    dotenv = load_dotenv_local()
    known_deps = set(prov.get("dependencies", {}).keys()) | {"conventions", "competencies", "agentgen", "soar-env-factory"}
    local_overrides = load_local_overrides(args.local_dep, args.clear_local_deps, dotenv, known_deps)

    print("=== 1. Syncing pinned repositories (with transitive dependencies) into .dependencies/ ===")
    DEPS_DIR.mkdir(parents=True, exist_ok=True)
    queue: list[tuple[str, dict[str, str], str]] = [
        (name, entry, "provenance.json") for name, entry in prov.get("dependencies", {}).items()
    ]
    resolved_commits: dict[str, tuple[str, str]] = {}

    while queue:
        name, entry, declared_by = queue.pop(0)
        want_commit = entry.get("commit", "")
        if name in resolved_commits:
            have_commit, prev_src = resolved_commits[name]
            if (
                name not in local_overrides
                and want_commit
                and have_commit
                and not have_commit.startswith(want_commit[:12])
                and not want_commit.startswith(have_commit[:12])
            ):
                print(
                    f"  [WARN] Version skew on '{name}': {prev_src} pinned {have_commit[:8]}, "
                    f"while {declared_by} expects {want_commit[:8]}",
                    file=sys.stderr,
                )
            continue

        dest = DEPS_DIR / name
        if name in local_overrides:
            local_target = Path(local_overrides[name]).resolve()
            link_local_override(dest, local_target)
            actual = "local-override"
            if (local_target / ".git").exists():
                r_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(local_target), capture_output=True, text=True)
                if r_head.returncode == 0:
                    actual = r_head.stdout.strip()
            print(f"  [LOCAL-OVERRIDE] {name:<14} -> {local_target} ({actual[:8]})")
        else:
            fetch_into_repo(dest, entry, dotenv)
            actual = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=str(dest), capture_output=True, text=True, check=True
            ).stdout.strip()
        resolved_commits[name] = (actual, declared_by)

        sub_prov_file = dest / "provenance.json"
        if sub_prov_file.is_file():
            sub_prov = json.loads(sub_prov_file.read_text(encoding="utf-8"))
            for sub_name, sub_entry in sub_prov.get("dependencies", {}).items():
                if sub_name not in resolved_commits:
                    queue.append((sub_name, sub_entry, f"{name}/provenance.json"))

    status: dict[str, str] = {"dependencies": "local-override" if local_overrides else "ok"}
    status.update(handcuffs)
    if not args.deps_only:
        print("\n=== 2. Verifying SOAR_HOME & preparing local toolchains ===")
        soar_bin = resolve_soar_home(dotenv)
        write_unified_python_shims(soar_bin)
        status["soar_home"] = str(soar_bin)
        status["soar_runtime"] = verify_soar_load(soar_bin)
        status["env_harness"] = verify_env_factory(soar_bin)
        status["soar_mcp"] = build_mcp_if_available()
        status["lean_tools"] = build_lean_if_available()

    (DEPS_DIR / "INITIALIZED.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")

    print("\n=== Workspace Initialization Summary ===")
    for k, v in status.items():
        print(f"  {k:<16}: {v}")
    print("\nReady. Read CLAUDE.md for the project directory layout and workflow.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
