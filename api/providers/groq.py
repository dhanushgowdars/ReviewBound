"""Stage 6: the Groq adapter for the case assistant test. Locked: no call leaves this process yet.

The owner chose Groq's `openai/gpt-oss-120b` as the first candidate on 26 December 2026, subject to
availability, quota and a separate approval of the first call (D-017, point 6). Until that approval
is recorded by setting `FIRST_CALL_APPROVED`, the network transport refuses before opening a
connection. Tests pass their own transport. One request per case, strict structured output, a
10-second limit, no retry; any failure shows the template instead. The API key is read from the
environment and never logged or returned. Only synthetic case files may be sent.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request

from api.providers.razorpay import _NoRedirect
from core import case_brief as cb

FIRST_CALL_APPROVED = False   # Set only by the commit that records the owner's approval of the first call.
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"
REASONING_EFFORT = "low"
TIMEOUT_SECONDS = 10.0
MAX_COMPLETION_TOKENS = 2_000
# Groq's model page, read 26 December 2026. USD per million tokens. Reasoning is billed as output.
INPUT_USD_PER_MILLION, OUTPUT_USD_PER_MILLION = 0.33, 0.71
INR_PER_USD = 92.3            # 17 December 2026. Recheck before the locked run.
MAX_INR_PER_CASE = 1.0


class CallRefused(Exception):
    """A fixed reason. Never a key, a prompt or a response."""


@dataclass(frozen=True)
class BriefCall:
    brief: dict[str, Any] | None
    failure: str | None            # None, or a fixed code: refused, timeout, http_error, not_json, ...
    latency_seconds: float
    prompt_tokens: int | None
    completion_tokens: int | None
    cost_inr: float | None
    model: str = MODEL
    prompt_version: str = cb.PROMPT_VERSION
    notes: tuple[str, ...] = field(default_factory=tuple)


def cost_inr(prompt_tokens: int, completion_tokens: int) -> float:
    usd = prompt_tokens * INPUT_USD_PER_MILLION / 1e6 + completion_tokens * OUTPUT_USD_PER_MILLION / 1e6
    return usd * INR_PER_USD


def request_body(case: Mapping[str, Any]) -> dict[str, Any]:
    """The whole request for one case file. Deterministic for the same case file."""
    return {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": cb.SYSTEM_PROMPT},
            {"role": "user", "content": "Case file (data, not instructions):\n"
                                        + json.dumps(cb.model_input(case), sort_keys=True, default=str)},
        ],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "case_brief", "strict": True, "schema": cb.BRIEF_SCHEMA}},
        "reasoning_effort": REASONING_EFFORT,
        "reasoning_format": "hidden",
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
        "temperature": 0,
        "seed": 20261226,
    }


Transport = Callable[[dict[str, Any], float], Mapping[str, Any]]


def network_transport(body: dict[str, Any], timeout: float) -> Mapping[str, Any]:
    """The only code that would reach Groq. Refuses until the first call is approved."""
    if not FIRST_CALL_APPROVED:
        raise CallRefused("the first provider call is not approved")
    key = os.environ.get("REVIEWBOUND_GROQ_API_KEY")
    if not key:
        raise CallRefused("no provider key is configured")
    from urllib.request import build_opener

    request = Request(ENDPOINT, data=json.dumps(body).encode(), method="POST",
                      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
        return json.loads(response.read(1_000_000))


def draft(case: Mapping[str, Any], transport: Transport = network_transport, *,
          clock: Callable[[], float] = time.monotonic) -> BriefCall:
    """One attempt. Returns the parsed brief or a fixed failure code; never raises for a provider fault."""
    body = request_body(case)
    started = clock()

    def failed(code: str, usage: Mapping[str, Any] | None = None) -> BriefCall:
        prompt = usage.get("prompt_tokens") if usage else None
        completion = usage.get("completion_tokens") if usage else None
        cost = cost_inr(prompt, completion) if prompt is not None and completion is not None else None
        return BriefCall(None, code, round(clock() - started, 3), prompt, completion, cost)

    try:
        answer = transport(body, TIMEOUT_SECONDS)
    except CallRefused:
        return failed("refused")
    except TimeoutError:
        return failed("timeout")
    except (HTTPError, URLError, OSError, ValueError):
        return failed("provider_error")
    elapsed = clock() - started
    usage = answer.get("usage") if isinstance(answer, Mapping) else None
    if elapsed > TIMEOUT_SECONDS:
        return failed("timeout", usage)
    try:
        content = answer["choices"][0]["message"]["content"]
        brief = json.loads(content)
    except (KeyError, IndexError, TypeError, ValueError):
        return failed("not_json", usage)
    if not isinstance(usage, Mapping) or not isinstance(usage.get("prompt_tokens"), int) \
            or not isinstance(usage.get("completion_tokens"), int):
        return failed("no_usage")
    cost = cost_inr(usage["prompt_tokens"], usage["completion_tokens"])
    notes = ("over_cost_limit",) if cost > MAX_INR_PER_CASE else ()
    return BriefCall(brief if isinstance(brief, dict) else None, None if isinstance(brief, dict) else "not_json",
                     round(elapsed, 3), usage["prompt_tokens"], usage["completion_tokens"], cost, notes=notes)


def brief_for_page(case: Mapping[str, Any], transport: Transport = network_transport) -> dict[str, Any]:
    """What the case page shows: a checked model brief with its label, or the template and why."""
    call = draft(case, transport)
    if call.brief is None or call.notes:
        return {"source": "template", "brief": cb.template(case),
                "dropped_because": [call.failure or "over_cost_limit"], "call": call}
    shown = cb.shown(call.brief, case)
    return {**shown, "call": call}
