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

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search", "max_uses": 5}
WEB_FETCH_TOOL = {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 5}


def run_search(prompt: str, tools: list[dict], model: str | None = None, max_tokens: int = 4096) -> str:
    """Run a web-search tool loop and return the final assistant text ("" on failure)."""
    model = model or settings.research_model
    messages = [{"role": "user", "content": prompt}]
    response = None
    try:
        for _ in range(6):
            response = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                thinking={"type": "adaptive"},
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
