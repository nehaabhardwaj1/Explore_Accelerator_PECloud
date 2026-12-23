# ai_core_client.py — LLM access via SAP AI Core (Generative AI Hub orchestration)
#
# Replaces the Claude CLI subprocess used for local runs. The CLI needs an
# interactive browser login and a Windows binary, so it cannot work in a
# container; AI Core authenticates with an OAuth service key instead.
#
# Credentials come from the standard AICORE_* environment variables, which the
# SDK reads itself (individual vars, then AICORE_SERVICE_KEY, then config file).
import asyncio
import logging
import os

log = logging.getLogger(__name__)

AICORE_MODEL = os.environ.get("AICORE_MODEL", "anthropic--claude-4.5-haiku")
AICORE_ORCHESTRATION_URL = os.environ.get("AICORE_ORCHESTRATION_URL", "")
MAX_TOKENS = int(os.environ.get("AICORE_MAX_TOKENS", "8000"))
TEMPERATURE = float(os.environ.get("AICORE_TEMPERATURE", "0.2"))

_service = None
_service_lock = asyncio.Lock()


def _build_service():
    """Construct the orchestration service. Imports are local so the module can be
    imported (and the app can start) on machines without the SDK installed."""
    from gen_ai_hub.orchestration.models.config import OrchestrationConfig
    from gen_ai_hub.orchestration.models.llm import LLM
    from gen_ai_hub.orchestration.models.message import UserMessage
    from gen_ai_hub.orchestration.models.template import Template, TemplateValue
    from gen_ai_hub.orchestration.service import OrchestrationService

    llm = LLM(
        name=AICORE_MODEL,
        version="latest",
        parameters={"max_tokens": MAX_TOKENS, "temperature": TEMPERATURE},
    )
    # The whole prompt is passed as a single template value rather than inlined,
    # so braces and SAP markup in the prompt are never parsed as template syntax.
    template = Template(
        messages=[UserMessage("{{ ?prompt }}")],
        defaults=[TemplateValue(name="prompt", value="")],
    )
    config = OrchestrationConfig(template=template, llm=llm)

    if AICORE_ORCHESTRATION_URL:
        return OrchestrationService(api_url=AICORE_ORCHESTRATION_URL, config=config)
    return OrchestrationService(config=config)


def _run_sync(prompt: str) -> str:
    from gen_ai_hub.orchestration.models.template import TemplateValue

    result = _service.run(template_values=[TemplateValue(name="prompt", value=prompt)])
    return result.orchestration_result.choices[0].message.content


async def ask_claude(prompt: str, timeout: int = 240) -> str:
    """Send a prompt to Claude via SAP AI Core and return the response text.

    Drop-in replacement for the former spawn_claude(): same signature, same
    contract — takes a prompt, returns raw text, raises on failure.
    """
    global _service
    if _service is None:
        async with _service_lock:
            if _service is None:
                try:
                    _service = await asyncio.to_thread(_build_service)
                except ImportError as exc:
                    raise RuntimeError(
                        "SAP AI Core SDK not installed — pip install 'sap-ai-sdk-gen[all]'"
                    ) from exc
                except Exception as exc:
                    raise RuntimeError(
                        f"SAP AI Core auth failed ({exc}). Check AICORE_* environment variables."
                    ) from exc

    # The SDK is synchronous; off-thread so it cannot block the event loop and
    # stall the concurrent scope items the orchestrator runs in parallel.
    try:
        return await asyncio.wait_for(asyncio.to_thread(_run_sync, prompt), timeout=timeout)
    except asyncio.TimeoutError:
        raise TimeoutError(f"AI Core request timed out after {timeout}s")
    except Exception as exc:
        raise RuntimeError(f"AI Core request failed: {exc}") from exc


# Name the rest of the codebase already calls.
spawn_claude = ask_claude
