# brain_client.py — read-only client for Setu (the brain), reached over MCP.
#
# The brain indexes SAP content: the scope-item catalog, the Best Practices
# process list, the accelerator catalogs from Process Navigator and the Activate
# Roadmap Viewer, plus a released-object graph. We only ever read from it.
# Nothing from a client engagement is sent there.
#
# Design rule: every public function degrades to None rather than raising, and
# every caller must have a local fallback. The brain is an enrichment source,
# never a hard dependency — if it is unconfigured, unreachable or slow, the
# accelerator carries on with the catalog shipped on its own volume.
#
# Credentials come from the shared `brain-access` secret as BRAIN_MCP_URL and
# BRAIN_API_KEY. Auth is the `x-api-key` header; a Bearer token is rejected,
# because the gateway in front of the brain tries to parse it as a JWT.

import asyncio
import json
import logging
import os
import time
from typing import Any

import httpx

log = logging.getLogger("accelerator.brain")

TIMEOUT_S   = float(os.environ.get("BRAIN_TIMEOUT_S", "30"))
CACHE_TTL_S = float(os.environ.get("BRAIN_CACHE_TTL_S", "3600"))

# Scope-item facts are static within an SAP release, so an hour-long cache costs
# nothing and keeps a batch of KDD items from re-asking for the same item.
_cache: dict[str, tuple[float, Any]] = {}
_client: httpx.AsyncClient | None = None
_client_lock = asyncio.Lock()


def brain_url() -> str:
    return (os.environ.get("BRAIN_MCP_URL") or "").strip()


def brain_configured() -> bool:
    """True when both the endpoint and a key are present."""
    return bool(brain_url() and (os.environ.get("BRAIN_API_KEY") or "").strip())


async def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        async with _client_lock:
            if _client is None:
                _client = httpx.AsyncClient(timeout=TIMEOUT_S)
    return _client


async def aclose() -> None:
    """Close the shared client. Safe to call when one was never created."""
    global _client
    if _client is not None:
        try:
            await _client.aclose()
        except Exception:
            pass
        _client = None


def _unwrap(raw: str) -> Any:
    """Parse an MCP reply. The transport may answer as JSON or as SSE frames."""
    text = raw.lstrip()
    if text.startswith("event:") or text.startswith("data:"):
        for line in raw.splitlines():
            if line.startswith("data:"):
                text = line[5:].strip()
                break
    envelope = json.loads(text)

    if "error" in envelope:
        raise RuntimeError(str(envelope["error"])[:300])

    result = envelope.get("result") or {}
    content = result.get("content") or []
    if content and isinstance(content[0], dict) and "text" in content[0]:
        body = content[0]["text"]
        try:
            return json.loads(body)      # tools here return JSON as text
        except ValueError:
            return body                  # plain prose is still useful
    return result


async def call_tool(name: str, arguments: dict | None = None,
                    *, use_cache: bool = True) -> Any | None:
    """Call one brain tool. Returns None on any failure, never raises."""
    if not brain_configured():
        return None

    args = arguments or {}
    key  = f"{name}:{json.dumps(args, sort_keys=True)}"
    if use_cache and (hit := _cache.get(key)) and time.monotonic() - hit[0] < CACHE_TTL_S:
        return hit[1]

    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": name, "arguments": args}}
    headers = {
        "Content-Type": "application/json",
        "Accept":       "application/json, text/event-stream",
        "x-api-key":    os.environ["BRAIN_API_KEY"],
    }

    try:
        client = await _get_client()
        resp   = await client.post(brain_url(), json=payload, headers=headers)
        resp.raise_for_status()
        value = _unwrap(resp.text)
    except Exception as exc:
        # Deliberately swallowed: the caller falls back to local data. Never log
        # the headers, they carry the key.
        log.warning("brain %s failed (%s: %s) — falling back to local data",
                    name, type(exc).__name__, str(exc)[:200])
        return None

    if use_cache:
        _cache[key] = (time.monotonic(), value)
    return value


async def list_tools() -> list | None:
    """Tool names the brain exposes. Used by /api/brain/status."""
    if not brain_configured():
        return None
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    headers = {
        "Content-Type": "application/json",
        "Accept":       "application/json, text/event-stream",
        "x-api-key":    os.environ["BRAIN_API_KEY"],
    }
    try:
        client = await _get_client()
        resp   = await client.post(brain_url(), json=payload, headers=headers)
        resp.raise_for_status()
        text = resp.text.lstrip()
        if text.startswith(("event:", "data:")):
            for line in resp.text.splitlines():
                if line.startswith("data:"):
                    text = line[5:].strip()
                    break
        return (json.loads(text).get("result") or {}).get("tools") or []
    except Exception as exc:
        log.warning("brain tools/list failed (%s: %s)", type(exc).__name__, str(exc)[:200])
        return None


# ── Convenience wrappers for the content this accelerator cares about ─────────

async def lookup_scope_item(scope_item_id: str) -> dict | None:
    """Business meaning of a scope item: description, LOB, component,
    the items it requires, its master data objects, country availability."""
    out = await call_tool("lookup_scope_item", {"scope_item_id": scope_item_id.upper()})
    return out if isinstance(out, dict) and out.get("found") else None


async def scope_item_dependencies(scope_item_id: str) -> dict | None:
    """Dependency graph: what this item requires, and what requires it."""
    out = await call_tool("scope_item_dependencies", {"scope_item_id": scope_item_id.upper()})
    return out if isinstance(out, dict) and out.get("found") else None


async def scope_item_process(scope_item_id: str, with_steps: bool = True) -> dict | None:
    """What the scope item does: Fiori applications, process steps, target release."""
    out = await call_tool("get_scope_item_process",
                          {"scope_item": scope_item_id.upper(),
                           "with_steps": with_steps, "limit": 1})
    if isinstance(out, dict) and out.get("results"):
        return out["results"][0]
    return None


async def accelerators(scope_item_id: str, phase: str = "Explore", limit: int = 10) -> list | None:
    """Accelerators SAP publishes for this scope item in a given phase."""
    out = await call_tool("lookup_accelerator",
                          {"scope_item": scope_item_id.upper(), "phase": phase, "limit": limit})
    if isinstance(out, dict):
        return out.get("results") or out.get("accelerators") or []
    return out if isinstance(out, list) else None


async def search_scope_items(query: str, limit: int = 10) -> list | None:
    """Which scope item covers X? Exact lookup over the scope-item catalog."""
    out = await call_tool("search_scope_items", {"query": query, "limit": limit})
    if isinstance(out, dict):
        return out.get("results") or []
    return out if isinstance(out, list) else None
