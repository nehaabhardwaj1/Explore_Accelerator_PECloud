# agents_py/context_agent.py — Stage 3: parse SAP catalog description into sections
#
# The catalog description is thin — an overview clipped to 200 characters and a
# few flow steps. Where Setu (the brain) is reachable we add the SAP facts it
# holds for the same scope item: the Fiori applications actually released for
# it, the master data objects it needs and the scope items it depends on.
# Stage 4 then names real apps instead of falling back to "To confirm in
# workshop". The brain is optional: with it unreachable this stage returns
# exactly what it returned before.
import asyncio
import logging
import re

log = logging.getLogger(__name__)

# Caps keep the prompt bounded. Measured across scope items the app list runs
# 0-66 with a median of 9, and the brain returns it alphabetically — so a tight
# cap does not just shorten the list, it biases the generator towards apps
# early in the alphabet. 100 clears the observed maximum with room to spare and
# costs under a thousand tokens in the worst case; when it does bite, the count
# travels with it so the prompt can say the list is partial.
_MAX_APPS          = 100
_MAX_PREREQUISITES = 10
_MAX_MASTER_DATA   = 8

_STOP = {"Solution Capabilities", "Industry Relevance", "Diagrams", "Accelerators"}


def _strip_html(text: str) -> str:
    """Remove HTML tags and decode common entities."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">") \
               .replace("&nbsp;", " ").replace("&#160;", " ").replace("&quot;", '"')
    return re.sub(r"\s+", " ", text).strip()


async def _brain_facts(scope_id: str) -> dict:
    """SAP facts for this scope item from the brain. {} when it cannot help.

    Never raises and never blocks generation: a brain that is off, unreachable
    or slow simply contributes nothing.
    """
    if not scope_id:
        return {}
    try:
        import brain_client
        if not brain_client.brain_configured():
            return {}
        detail, process, deps = await asyncio.gather(
            brain_client.lookup_scope_item(scope_id),
            brain_client.scope_item_process(scope_id),
            brain_client.scope_item_dependencies(scope_id),
        )
    except Exception as exc:                      # defensive: never fail a KDD run
        log.warning("%s — brain lookup failed (%s), continuing with catalog only",
                    scope_id, type(exc).__name__)
        return {}

    facts: dict = {}

    # "The brain has no apps for this item" and "the brain did not answer" are
    # different facts and must not collapse into one. If it answered about the
    # item at all, its silence on apps is informative: the catalogue lists none,
    # so any app the generator names would be invented.
    answered = any(isinstance(x, dict) for x in (detail, process, deps))

    if isinstance(process, dict):
        apps = [a for a in (process.get("applications") or []) if isinstance(a, str)]
        if apps:
            facts["fioriApps"] = apps[:_MAX_APPS]
            if len(apps) > _MAX_APPS:
                # Let the prompt say the list is partial, so "use one from the
                # list" is not asserted over a truncated set.
                facts["fioriAppsTotal"] = len(apps)
        if process.get("target_release"):
            facts["targetRelease"] = process["target_release"]

    if isinstance(detail, dict):
        md = [m for m in (detail.get("required_master_data") or []) if isinstance(m, str)]
        if md:
            facts["masterData"] = md[:_MAX_MASTER_DATA]
        if detail.get("component"):
            facts["component"] = detail["component"]

    # Prefer the dependency graph: it carries descriptions, so the generator
    # sees "BD9 — Sell from Stock" rather than a bare id it cannot interpret.
    if isinstance(deps, dict):
        reqs = []
        for d in (deps.get("requires") or []):
            if not isinstance(d, dict) or d.get("retired"):
                continue
            sid  = d.get("scope_item_id")
            desc = d.get("description")
            if sid:
                label = f"{sid} — {desc}" if desc else sid
                if d.get("conditional"):
                    label += " (conditional)"
                reqs.append(label)
        if reqs:
            facts["prerequisites"] = reqs[:_MAX_PREREQUISITES]

    if answered and not facts.get("fioriApps"):
        facts["fioriAppsNone"] = True

    if facts:
        log.info("%s — brain: %d apps%s, %d master data, %d prerequisites",
                 scope_id, len(facts.get("fioriApps", [])),
                 " (none released)" if facts.get("fioriAppsNone") else "",
                 len(facts.get("masterData", [])), len(facts.get("prerequisites", [])))
    return facts


async def run(state: dict) -> dict:
    item = state["item"]
    raw  = item.get("description") or ""

    # Strip HTML whenever any tag appears anywhere in the description (not just at the start)
    if re.search(r"<[a-zA-Z/!]", raw):
        raw = _strip_html(raw)

    lines = [l.strip() for l in raw.split("\n") if l.strip()]

    sec: dict[str, list] = {"overview": [], "flow": [], "benefits": []}
    cur = None

    for line in lines:
        if line == "Overview":          cur = "overview";  continue
        if line == "Key Process Flow":  cur = "flow";      continue
        if line == "Business Benefits": cur = "benefits";  continue
        if line in _STOP:               cur = None;        continue
        if cur:                         sec[cur].append(line)

    overview_text = " ".join(sec["overview"])[:200]

    # Fallback: use full stripped plain text when section markers weren't found
    if not overview_text and raw:
        overview_text = raw[:200]

    context = {
        "overview": overview_text,
        "flow":     "\n".join(f"{i+1}. {s}" for i, s in enumerate(sec["flow"][:6])),
        "benefits": "; ".join(sec["benefits"][:3]),
    }

    # Additive only — existing keys are never overwritten by the brain.
    context.update(await _brain_facts(item.get("id", "")))

    log.info("%s — overview %dc, %d flow steps", item["id"], len(context["overview"]), len(sec["flow"]))
    return {**state, "context": context}
