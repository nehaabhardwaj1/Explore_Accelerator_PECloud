# routes/deps.py — shared constants and helpers used by all API routers
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CLAUDE_MODEL   = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5-20251001")
CLAUDE_TIMEOUT = int(os.environ.get("CLAUDE_TIMEOUT_S", "240"))
PORT           = int(os.environ.get("PORT", "3000"))

# Writable state lives under DATA_DIR so a container can point it at a mounted
# volume; defaults to the repo root for local runs.
DATA_DIR       = Path(os.environ.get("DATA_DIR", str(ROOT)))

CACHE_PATH     = DATA_DIR / "kdd-cache.json"
DECISIONS_PATH = DATA_DIR / "decisions.json"
OUTPUT_DIR     = DATA_DIR / "output"

# The catalog is read AND rewritten at runtime (save/upload/clear), so it must
# live on the writable volume. The image ships a copy; seed the volume from it
# on first boot so a fresh deployment starts with a usable catalog.
CATALOG_PATH   = DATA_DIR / "scope-catalog.json"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

if not CATALOG_PATH.exists():
    _bundled = ROOT / "scope-catalog.json"
    if _bundled.exists() and _bundled != CATALOG_PATH:
        import shutil as _shutil
        _shutil.copy2(str(_bundled), str(CATALOG_PATH))

# BDCQ data is per-project and gitignored, so the image never ships
# bdcq-questions.json — it arrives by upload at runtime and therefore has to
# live on the writable volume, not the container filesystem. The grounding
# reference pack IS shipped in the image; seed it across on first boot so a
# fresh volume starts out usable.
BDCQ_DIR      = DATA_DIR / "bdcq"
BDCQ_PATH     = BDCQ_DIR / "bdcq-questions.json"
GROUNDING_DIR = BDCQ_DIR / "grounding"

GROUNDING_DIR.mkdir(parents=True, exist_ok=True)

_bundled_bdcq = ROOT / "bdcq"
if _bundled_bdcq != BDCQ_DIR and _bundled_bdcq.exists():
    import shutil as _shutil
    _bundled_grounding = _bundled_bdcq / "grounding"
    if _bundled_grounding.is_dir():
        for _src in _bundled_grounding.glob("*.json"):
            if not (GROUNDING_DIR / _src.name).exists():
                _shutil.copy2(str(_src), str(GROUNDING_DIR / _src.name))
    _bundled_questions = _bundled_bdcq / "bdcq-questions.json"
    if _bundled_questions.exists() and not BDCQ_PATH.exists():
        _shutil.copy2(str(_bundled_questions), str(BDCQ_PATH))


# ── Claude CLI ────────────────────────────────────────────────────────────────

def _resolve_claude() -> str:
    if sys.platform != "win32":
        return "claude"
    if (p := os.environ.get("CLAUDE_PATH")) and Path(p).exists():
        return p
    home    = os.environ.get("USERPROFILE") or str(Path.home())
    appdata = os.environ.get("APPDATA") or str(Path(home, "AppData", "Roaming"))
    for candidate in [
        Path(home, ".local", "bin", "claude.exe"),
        Path(home, "AppData", "Local", "Programs", "claude", "claude.exe"),
        Path(appdata, "npm", "claude.exe"),
        Path(appdata, "npm", "claude.cmd"),
    ]:
        if candidate.exists():
            return str(candidate)
    try:
        out = subprocess.check_output(["where", "claude"], text=True, timeout=5, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            line = line.strip()
            if line and Path(line).exists():
                return line
    except Exception:
        pass
    return "claude"


CLAUDE_EXE = _resolve_claude()


def make_env() -> dict:
    home    = str(Path.home())
    appdata = os.environ.get("APPDATA") or str(Path(home, "AppData", "Roaming"))
    sep     = ";" if sys.platform == "win32" else ":"
    extra   = sep.join([
        str(Path(home, ".local", "bin")),
        str(Path(home, "AppData", "Local", "Programs", "claude")),
        str(Path(appdata, "npm")),
        os.environ.get("PATH", ""),
    ])
    return {**os.environ, "PATH": extra}


def aicore_configured() -> bool:
    """True when SAP AI Core credentials are present. The container always has
    them; a local dev machine usually does not and falls back to the Claude CLI."""
    key_file = os.environ.get("AICORE_KEY_FILE", "")
    return bool(
        os.environ.get("AICORE_SERVICE_KEY")
        or (key_file and os.path.isfile(key_file))
        or (os.environ.get("AICORE_CLIENT_ID") and os.environ.get("AICORE_CLIENT_SECRET"))
    )


LLM_BACKEND = "SAP AI Core" if aicore_configured() else "Claude CLI"


async def spawn_claude(prompt: str, timeout: int = CLAUDE_TIMEOUT) -> str:
    if aicore_configured():
        from ai_core_client import ask_claude
        return await ask_claude(prompt, timeout)
    return await _spawn_claude_cli(prompt, timeout)


async def _spawn_claude_cli(prompt: str, timeout: int = CLAUDE_TIMEOUT) -> str:
    is_cmd = sys.platform == "win32" and CLAUDE_EXE.lower().endswith((".cmd", ".bat"))
    if is_cmd:
        proc = await asyncio.create_subprocess_shell(
            f'"{CLAUDE_EXE}" --model {CLAUDE_MODEL} --print --dangerously-skip-permissions',
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, env=make_env(), cwd=tempfile.gettempdir(),
        )
    else:
        proc = await asyncio.create_subprocess_exec(
            CLAUDE_EXE, "--model", CLAUDE_MODEL, "--print", "--dangerously-skip-permissions",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, env=make_env(), cwd=tempfile.gettempdir(),
        )
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(prompt.encode("utf-8")), timeout=timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        await proc.wait()  # prevent zombie process accumulation
        raise TimeoutError(f"Claude timed out after {timeout}s")
    except asyncio.CancelledError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        await proc.wait()  # prevent zombie on request cancellation
        raise
    if proc.returncode != 0:
        stderr_text = _.decode("utf-8", errors="replace")[:400] if _ else ""
        raise RuntimeError(f"Claude exited {proc.returncode}: {stderr_text.strip()}")
    return stdout.decode("utf-8", errors="replace")


# ── Data helpers ──────────────────────────────────────────────────────────────

def load_catalog() -> dict:
    if not CATALOG_PATH.exists():
        return {"items": []}
    data = json.loads(CATALOG_PATH.read_text("utf-8"))
    if isinstance(data, list):
        items = data
        data  = {"items": items}
    elif "processes" in data and "items" not in data:
        items = data["processes"]
        data  = {**data, "items": items}
    else:
        items = data.get("items", [])

    # Correct LOBs that SAP mis-tags in the catalog (e.g. 54V "Produce and Sell" → Manufacturing)
    from agents_py.shared import correct_lob
    for item in items:
        item["lob"] = correct_lob(item.get("name", ""), item.get("lob", ""))

    return data


def load_cache():
    if not CACHE_PATH.exists():
        return None
    return json.loads(CACHE_PATH.read_text("utf-8"))


def load_decisions() -> list:
    if not DECISIONS_PATH.exists():
        return []
    try:
        return json.loads(DECISIONS_PATH.read_text("utf-8"))
    except Exception:
        return []


def save_decisions(decisions: list):
    DECISIONS_PATH.write_text(json.dumps(decisions, indent=2, ensure_ascii=False), "utf-8")


def get_past_decisions(scope_id: str) -> list:
    return [d for d in load_decisions() if d.get("scopeItemId") == scope_id][:5]


def append_run_log(entry: dict):
    try:
        with open(OUTPUT_DIR / "runs.log", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


def sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


def slugify(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", s.strip())[:40] if s.strip() else "default"


def kdd_data_path(session_id: str = "default") -> Path:
    """Session-scoped kdd-data file — prevents parallel users from clobbering each other."""
    safe = slugify(session_id) or "default"
    return OUTPUT_DIR / f"kdd-data-{safe}.json"
