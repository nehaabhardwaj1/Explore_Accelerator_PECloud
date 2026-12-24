# agents_py/generation_agent.py — Stage 4: generate KDDs via Claude CLI
# Three sequential async subprocess calls:
#   Call 1 (~25-40s) — 15 questions, 6 core fields
#   Call 2 (~20-35s) — enrich with rationale, owner, phase, notes
#   Call 3 (~15-30s) — RICEF classification for Gap/Partial rows
import asyncio
import json
import logging
import os
import re
import sys
import tempfile
import time

from .shared import CLAUDE_MODEL, CLAUDE_TIMEOUT_S, LOB_MODULE, PROMPT_VERSION, ROOT, correct_lob

log = logging.getLogger(__name__)


# ── Claude CLI resolution (Windows) ──────────────────────────────────────────
def _resolve_claude() -> str:
    if sys.platform != "win32":
        return "claude"
    if (p := os.environ.get("CLAUDE_PATH")) and os.path.exists(p):
        return p
    home       = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    appdata    = os.environ.get("APPDATA")    or os.path.join(home, "AppData", "Roaming")
    localappdata = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    candidates = [
        os.path.join(home,        ".local", "bin", "claude.exe"),
        os.path.join(localappdata, "Programs", "claude", "claude.exe"),
        os.path.join(appdata,     "npm", "claude.exe"),
        os.path.join(appdata,     "npm", "claude.cmd"),
        os.path.join(home,        ".local", "bin", "claude.cmd"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    try:
        import subprocess
        out = subprocess.check_output(["where", "claude"], text=True, timeout=5,
                                      stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            line = line.strip()
            if line and os.path.exists(line):
                return line
    except Exception:
        pass
    return "claude"


_CLAUDE_EXE = _resolve_claude()


def _make_env() -> dict:
    home    = os.path.expanduser("~")
    appdata = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
    sep     = ";" if sys.platform == "win32" else ":"
    extra   = sep.join([
        os.path.join(home, ".local", "bin"),
        os.path.join(home, "AppData", "Local", "Programs", "claude"),
        os.path.join(appdata, "npm"),
        os.environ.get("PATH", ""),
    ])
    return {**os.environ, "PATH": extra}


async def _spawn_claude(prompt: str, timeout: int = CLAUDE_TIMEOUT_S) -> str:
    from routes.deps import aicore_configured
    if aicore_configured():
        from ai_core_client import ask_claude
        return await ask_claude(prompt, timeout)

    # Local Claude CLI path. The prompt goes to a temp file rather than stdin —
    # the CLI gives up on stdin after 3s, which it can exceed on enterprise
    # machines where MCP policy checks delay startup.
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False,
                                      encoding="utf-8", dir=tempfile.gettempdir())
    try:
        tmp.write(prompt)
        tmp.flush()
        tmp.close()
        return await _spawn_claude_file(tmp.name, timeout)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


async def _spawn_claude_file(prompt_path: str, timeout: int = CLAUDE_TIMEOUT_S) -> str:
    is_cmd = sys.platform == "win32" and _CLAUDE_EXE.lower().endswith((".cmd", ".bat"))
    args   = [_CLAUDE_EXE, "--model", CLAUDE_MODEL, "--print", "--dangerously-skip-permissions"]

    with open(prompt_path, "rb") as stdin_file:
        if is_cmd:
            shell_args = f'"{_CLAUDE_EXE}" --model {CLAUDE_MODEL} --print --dangerously-skip-permissions'
            proc = await asyncio.create_subprocess_shell(
                shell_args,
                stdin=stdin_file,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=_make_env(),
                cwd=tempfile.gettempdir(),
            )
        else:
            proc = await asyncio.create_subprocess_exec(
                *args,
                stdin=stdin_file,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=_make_env(),
                cwd=tempfile.gettempdir(),
            )

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=timeout
        )
    except (asyncio.TimeoutError, asyncio.CancelledError):
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        await proc.wait()
        raise

    if proc.returncode != 0:
        msg = stderr.decode("utf-8", errors="replace")[:300].strip()
        # Filter out enterprise MCP policy warnings — they are not real errors
        real_errors = [l for l in msg.splitlines()
                       if not l.startswith("Warning:") and not l.startswith("Note:") and l.strip()]
        real_msg = "\n".join(real_errors).strip()
        if real_msg:
            raise RuntimeError(f"Claude exited {proc.returncode}: {real_msg}")
        raise RuntimeError(f"Claude exited {proc.returncode} (no stderr — transient API error)")

    return stdout.decode("utf-8", errors="replace")


def _extract_json(raw: str) -> list:
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    cleaned = re.sub(r"^```\s*$", "", cleaned, flags=re.MULTILINE).strip()

    s = cleaned.find("[")
    e = cleaned.rfind("]")
    if s < 0 or e < 0:
        preview = cleaned[:300].replace("\n", "↵") if cleaned else "(empty)"
        log.error("No JSON array in Claude response. Preview: %s", preview)
        raise ValueError(f"No JSON array in response. Claude said: {preview[:120]}")
    json_str = cleaned[s:e + 1]

    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # Repair: fix unescaped newlines inside strings, trailing commas
    repaired = re.sub(
        r'"(?:[^"\\]|\\.)*"',
        lambda m: m.group().replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"),
        json_str,
    )
    repaired = re.sub(r",(\s*[}\]])", r"\1", repaired)
    try:
        return json.loads(repaired)
    except json.JSONDecodeError:
        preview = json_str[:300].replace("\n", "↵")
        raise ValueError(f"JSON parse failed. Preview: {preview}")


def _fill_defaults(rows: list, item: dict, mod: str) -> list:
    out = []
    for i, r in enumerate(rows):
        out.append({
            "kddId":            r.get("kddId")            or f"{item['id']}-KDD-{i+1:03d}",
            "scopeItemId":      item["id"],
            "scopeItemName":    item["name"],
            "designQuestion":   r.get("designQuestion")   or "",
            "fitGap":           r.get("fitGap")           or "Fit",
            "complexity":       r.get("complexity")       or "Low",
            "status":           "Open",
            "module":           mod,
            "l1":               item.get("lob") or r.get("l1") or "",
            "l2":               r.get("l2")               or "",
            "l3":               "",
            "l4":               "",
            "decisionOwner":    r.get("decisionOwner")    or "",
            "sapActivatePhase": r.get("sapActivatePhase") or "Explore",
            "rationale":        r.get("rationale")        or "",
            "impactActions":    r.get("impactActions")    or "",
            "notes":            r.get("notes")            or "",
            "decisionMade":     "",
            "sapConsultant":    "",
            "ricefTitle":       "",
            "ricefType":        "None",
            "extensibilityType":"None",
            "btpRequired":      "No",
            "effortEstimate":   "None",
            "source":           "SAP for Me - Process Navigator",
            "dataSource":       "SAP for Me",
        })
    return out


# ── Call 1+2 (merged): Question Generation + Enrichment ──────────────────────
async def _generate_and_enrich(item: dict, context: dict, past_decisions: list,
                                retry: int = 0) -> list:
    lob = correct_lob(item.get("name", ""), item.get("lob", ""))
    mod = LOB_MODULE.get(lob, "Cross")

    desc_parts = []
    if context.get("overview"):
        desc_parts.append(f"Overview: {context['overview']}")
    if context.get("flow"):
        desc_parts.append(f"Key Process Flow:\n{context['flow']}")
    if context.get("benefits"):
        desc_parts.append(f"Business Benefits: {context['benefits']}")

    # SAP facts from the brain (Stage 3). Absent when the brain is unreachable,
    # in which case the prompt is exactly what it was before.
    apps      = context.get("fioriApps") or []
    apps_total = context.get("fioriAppsTotal")        # set only when truncated
    if apps:
        header = (f"SAP Fiori apps released for this scope item "
                  f"(showing {len(apps)} of {apps_total}):"
                  if apps_total else
                  "SAP Fiori apps released for this scope item:")
        desc_parts.append(header + "\n" + "\n".join(f"- {a}" for a in apps))
    if context.get("masterData"):
        desc_parts.append("Master data objects this process requires: "
                          + ", ".join(context["masterData"]))
    if context.get("prerequisites"):
        desc_parts.append("Prerequisite scope items:\n"
                          + "\n".join(f"- {p}" for p in context["prerequisites"]))
    desc_block = "\n\n".join(desc_parts)

    if apps:
        partial  = (" The list above is partial, so a real app may be missing from it."
                    if apps_total else "")
        app_rule = ('IMPORTANT: Put the SAP Fiori app name inside the question text itself, copied '
                    'character for character from the released list above. Naming the app is the '
                    'point — do NOT paraphrase it or describe what it does instead of naming it. '
                    'Write "configured in Create Dunning Notices", not "how dunning notices are '
                    'created".' + partial + ' If no listed app fits a question, write that question as '
                    '"To confirm in workshop: [category] configuration approach" — do NOT invent an '
                    'app name.')
    elif context.get("fioriAppsNone"):
        # The brain answered about this scope item and listed no released apps,
        # so every app name the model could produce would be invented. Without
        # this branch the standing "name a specific Fiori app" rule pushes it
        # into exactly that.
        app_rule = ('IMPORTANT: The SAP catalogue lists NO released SAP Fiori apps for this scope item. '
                    'There is therefore no app name you could use correctly — do NOT name a Fiori app '
                    'anywhere. Where a question would otherwise name one, write it as '
                    '"To confirm in workshop: [category] configuration approach". Questions about '
                    'master data, number ranges, organisational structure, authorisation, integration '
                    'and reporting are still expected and should be written normally. '
                    'This absence is background for you, not wording for the client: never write '
                    '"without a dedicated Fiori app", "since no app exists" or similar into a question. '
                    'Ask about the business decision directly instead.')
    else:
        app_rule = ('IMPORTANT: If the description does not give enough detail to name a real Fiori app, '
                    'write the question as "To confirm in workshop: [category] configuration approach" '
                    '— do NOT fabricate an app name.')

    # The standing rule below demands an app name on every question. Where the
    # catalogue has none to give, that demand is an instruction to invent.
    if context.get("fioriAppsNone") and not apps:
        naming_clause = ("Name a specific BTP service only where one genuinely applies; "
                         "do not name a Fiori app.")
    else:
        naming_clause = "Each question must name a specific Fiori app or BTP service."

    # A KDD row records a design decision, so the question has to be answerable
    # only by making one. A yes/no opener ("Will you use X?") is answerable with
    # one word that decides nothing, and it silently narrows the workshop to the
    # options the generator happened to think of. Open forms make the client
    # supply the design. Measured on BDQ this shows up as compound questions —
    # "Will X be required, and what are the rules?" — which still lead with the
    # dead yes/no half, so the rule targets the opening word specifically.
    phrasing_rule = (
        'PHRASING: Every designQuestion must be open-ended and must begin with '
        '"How", "What", "Which", "Where" or "Who". Never begin a question with '
        'Will/Do/Does/Is/Are/Should/Can/Has/Must or any other yes-no verb, and never '
        'offer a closed either/or choice. The answer has to BE the design decision, '
        'not a yes or no that leaves the decision unmade. If a question would naturally '
        'start "Will X be required…", rewrite it as "What X is required…" or '
        '"Under what conditions is X required…". Do not evade this by welding a yes-no '
        'opener onto an open follow-up — "Will X be needed, and how is it set up?" is '
        'still wrong; ask only the open half. '
        'Open phrasing does NOT excuse dropping the app name — both rules bind the same '
        'sentence, and measurement shows the app name is what gets sacrificed. '
        '"What authorisation roles are required for users accessing Display Customer '
        'Balances (Version 2)?" satisfies both; "What authorisation roles are required '
        'for AR users?" fails the naming rule. Keep the app name in authorisation, number '
        'range, organisational structure and data migration questions especially, since '
        'those are the easiest ones to leave generic.'
    )

    past_block = ""
    if past_decisions:
        lines = "\n".join(f"• {d['question']} [{d.get('fitGap','?')}]" for d in past_decisions)
        past_block = f"\nPast decisions for {item['id']}:\n{lines}"

    prompt = f"""Generate exactly 15 KDD entries for SAP S/4HANA Cloud Public Edition.

Scope: {item['id']} — {item['name']} | LOB: {item.get('lob','')} | Module: {mod}

{desc_block}
{past_block}

Rules: Cloud PE only. {naming_clause} No ABAP/ECC/SAP GUI/on-premise.
{app_rule}
{phrasing_rule}

Cover: [2] Fiori Config  [2] Master Data  [2] Approval/Workflow  [1] Outputs/Forms
       [2] Integration  [1] Reporting  [1] Authorisation  [2] Data Migration
       [1] Org Structure  [1] Number Ranges

Return ONLY a JSON array of exactly 15 objects:
[{{
  "kddId": "{item['id']}-KDD-001",
  "designQuestion": "open question starting How/What/Which/Where/Who, naming Fiori app (max 150 chars)",
  "fitGap": "Fit"|"Partial Fit"|"Gap",
  "complexity": "Low"|"Medium"|"High",
  "l1": "top-level area e.g. Finance",
  "l2": "sub-area e.g. Accounts Payable",
  "decisionOwner": "role e.g. Finance Lead / IT Security Lead / Plant Manager",
  "sapActivatePhase": "Explore"|"Realize"|"Deploy",
  "rationale": "1 sentence why this matters for Cloud PE (max 100 chars)",
  "impactActions": "1 sentence consequence if not decided before go-live (max 100 chars)",
  "notes": "exact Fiori app name or BTP service (max 80 chars)"
}}]
Cloud PE only. No ABAP/ECC/SAP GUI. If you cannot determine a field, write "To be confirmed" — never fabricate.
JSON only. No markdown."""

    out  = await _spawn_claude(prompt)
    rows = _extract_json(out)

    if not isinstance(rows, list) or len(rows) != 15:
        if retry == 0:
            log.warning("%s call-1+2 wrong count — retrying", item["id"])
            return await _generate_and_enrich(item, context, past_decisions, 1)
        raise ValueError(f"Call 1+2: expected 15 rows, got {len(rows) if isinstance(rows, list) else type(rows)}")

    log.info("%s — call-1+2 done (%d questions)", item["id"], len(rows))
    return rows


# ── Call 3: RICEF Classification ──────────────────────────────────────────────
async def _classify_ricef(item: dict, rows: list) -> list:
    targets = [r for r in rows if r.get("fitGap") in ("Gap", "Partial Fit")]
    if not targets:
        return rows

    lines = "\n".join(
        f"{i+1}. [{r['kddId']}] [{r.get('fitGap','')}] {r.get('designQuestion','')}"
        for i, r in enumerate(targets)
    )
    prompt = f"""SAP S/4HANA Cloud PE extensibility classifier. Scope: {item['id']} — {item['name']}.

{lines}

Return ONLY JSON array of exactly {len(targets)} objects:
[{{
  "kddId": "...",
  "ricefTitle": "short title — {item['id']}",
  "ricefType": "R"|"I"|"C"|"E"|"F"|"W"|"None",
  "extensibilityType": "Key User In-App"|"Developer ABAP Cloud"|"Side-by-Side BTP"|"None",
  "btpRequired": "Yes"|"No"|"Possible",
  "effortEstimate": "S"|"M"|"L"|"XL"|"None"
}}]
No on-premise ABAP.
IMPORTANT: If fitGap does not clearly indicate an extensibility need, set ricefType to "None" and extensibilityType to "None" — do not guess. JSON only."""

    try:
        out        = await asyncio.wait_for(_spawn_claude(prompt), timeout=60)
        classified = _extract_json(out)
        by_id      = {c["kddId"]: c for c in classified}
        return [
            {**r, **{
                "ricefTitle":       by_id[r["kddId"]].get("ricefTitle", ""),
                "ricefType":        by_id[r["kddId"]].get("ricefType", "None"),
                "extensibilityType":by_id[r["kddId"]].get("extensibilityType", "None"),
                "btpRequired":      by_id[r["kddId"]].get("btpRequired", "No"),
                "effortEstimate":   by_id[r["kddId"]].get("effortEstimate", "None"),
            }} if r["kddId"] in by_id else r
            for r in rows
        ]
    except asyncio.CancelledError:
        # asyncio.wait_for raises CancelledError (not TimeoutError) when the outer timeout
        # fires; _spawn_claude's except asyncio.TimeoutError block won't catch it, so we
        # must propagate cancellation cleanly without accumulating zombie processes.
        # The subprocess is already killed by _spawn_claude's finally path; just re-raise.
        log.warning("%s RICEF cancelled (timeout)", item["id"])
        raise
    except Exception as e:
        log.warning("%s RICEF skipped: %s", item["id"], e)
        return rows


# ── Agent entry point ─────────────────────────────────────────────────────────
async def run(state: dict) -> dict:
    item           = state["item"]
    context        = state.get("context", {})
    past_decisions = state.get("past_decisions", [])
    on_event       = state.get("on_event")
    mod            = LOB_MODULE.get(correct_lob(item.get("name", ""), item.get("lob", "")), "Cross")
    t0             = time.monotonic()

    def emit(msg: str):
        if on_event:
            on_event({"type": "progress", "item": item["id"], "name": item["name"], "message": msg})

    emit("[4a/5] Generating 15 questions with full detail…")
    enriched = await _generate_and_enrich(item, context, past_decisions)
    emit(f"[4b/5] Questions ready ({int(time.monotonic()-t0)}s) — classifying RICEF…")

    full_rows  = _fill_defaults(enriched, item, mod)
    with_ricef = await _classify_ricef(item, full_rows)

    total_s = int(time.monotonic() - t0)
    log.info("%s — done in %ds (2 calls)", item["id"], total_s)

    # Approximate token counts (merged call — 11 fields, 15 rows, ~600 token prompt)
    input_tokens  = round((min(len(item.get("description", "")), 600) + 500) / 4)
    output_tokens = round(11 * 20 * 15 / 4)

    versioned = [{**r, "promptVersion": PROMPT_VERSION} for r in with_ricef]
    return {
        **state,
        "source":        "claude",
        "rows":          versioned,
        "input_tokens":  input_tokens,
        "output_tokens": output_tokens,
        "generation_ms": total_s * 1000,
        "promptVersion": PROMPT_VERSION,
    }
