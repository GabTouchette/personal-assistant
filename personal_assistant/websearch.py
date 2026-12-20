"""Shared helper for Claude web-search / web-fetch tool loops returning JSON.

Server tools (`web_search_20260209`, `web_fetch_20260209`) run on Anthropic's
infrastructure — no browser. We loop on ``pause_turn`` until the turn completes,
then parse a JSON array out of the final text.
"""

import json
import logging
import re

import anthropic

from personal_assistant.config import settings

logger = logging.getLogger(__name__)

# Bounded client: cap each call so a runaway tool-loop can't balloon to minutes.
client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=120.0, max_retries=1)

WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search", "max_uses": 5}
WEB_FETCH_TOOL = {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 4}

_MAX_TURNS = 3  # pause_turn continuations before giving up on the turn


def run_search(prompt: str, tools: list[dict], model: str | None = None, max_tokens: int = 4096) -> str:
    """Run a web-search tool loop and return the final assistant text ("" on failure)."""
    model = model or settings.research_model
    messages = [{"role": "user", "content": prompt}]
    response = None
    try:
        for _ in range(_MAX_TURNS):
            response = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                thinking={"type": "disabled"},  # search/extract is mechanical; thinking adds latency
                tools=tools,
                messages=messages,
            )
            if response.stop_reason == "pause_turn":
                messages.append({"role": "assistant", "content": response.content})
                continue
            break
    except Exception as e:
        logger.warning("web search failed: %s", e)
        return ""
    if response is None:
        return ""
    return "".join(b.text for b in response.content if b.type == "text")


def run_search_json(prompt: str, tools: list[dict], model: str | None = None, max_tokens: int = 4096) -> list[dict]:
    """Gather with web tools, then force a clean JSON array. Returns [] on failure.

    Open-ended searches sometimes narrate and omit the JSON array. If the first
    pass yields no array, a no-new-search follow-up ("output ONLY the JSON array")
    extracts it reliably.
    """
    model = model or settings.research_model
    messages = [{"role": "user", "content": prompt}]
    response = None
    try:
        for _ in range(_MAX_TURNS):
            response = client.messages.create(
                model=model, max_tokens=max_tokens,
                thinking={"type": "disabled"}, tools=tools, messages=messages,
            )
            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason == "pause_turn":
                continue
            break
    except Exception as e:
        logger.warning("web search failed: %s", e)
        return []

    text = "".join(b.text for b in (response.content if response else []) if b.type == "text")
    rows = parse_json_array(text)
    if rows:
        return rows

    # The turn completed but the model narrated without emitting the JSON array.
    # Force it with a no-new-search follow-up. (Only valid after end_turn — a
    # pause_turn means a tool call is still pending and must not get a user reply.)
    if response is not None and response.stop_reason == "end_turn":
        try:
            messages.append({"role": "user", "content":
                "Based only on what you found above, output ONLY the JSON array described in my "
                "first message — no prose, no markdown fences. If you found nothing, output []."})
            r2 = client.messages.create(
                model=model, max_tokens=max_tokens,
                thinking={"type": "disabled"}, tools=tools, messages=messages,
            )
            text2 = "".join(b.text for b in r2.content if b.type == "text")
            return parse_json_array(text2)
        except Exception as e:
            logger.warning("JSON extraction follow-up failed: %s", e)
    return []


def parse_json_array(text: str) -> list[dict]:
    """Extract and parse the first JSON array of objects from ``text``."""
    text = (text or "").strip()
    start = text.find("[")
    end = text.rfind("]") + 1
    if start == -1 or end <= start:
        return []
    chunk = re.sub(r",\s*([}\]])", r"\1", text[start:end])  # strip trailing commas
    try:
        data = json.loads(chunk)
        return [d for d in data if isinstance(d, dict)]
    except Exception as e:
        logger.warning("Could not parse JSON array: %s | %s", e, chunk[:300])
        return []
