"""
llm_traffic_logger.py
mitmproxy addon for inspecting OpenAI and Anthropic API traffic.

Runs under the Python interpreter bound to the mitmproxy tool environment
(Python 3.12.13 when installed via the uv tool invocation in this tutorial).

Invoke with:
    mitmdump \
        --allow-hosts '^(api\.openai\.com|api\.anthropic\.com):443$' \
        -s ~/llm_traffic_logger.py
"""

from __future__ import annotations

import json
import logging
from typing import Any

from mitmproxy import http

# Hosts we care about. Anything else is dropped before we pretty-print.
TARGET_HOSTS = {"api.openai.com", "api.anthropic.com"}

# Header names (lowercased) whose values must never be logged or persisted.
SENSITIVE_HEADER_NAMES = {
    "authorization",
    "x-api-key",
    "anthropic-api-key",
}

# Distinct placeholder so a grep over any dumped flows catches leakage fast.
REDACTED = "[REDACTED]"

logger = logging.getLogger("llm_logger")


def _redact_headers(headers) -> dict[str, str]:
    """Return a plain dict with sensitive header values masked.

    HTTP header names are case-insensitive (RFC 9110), so we compare in
    lowercase. The dict we return preserves the original casing of the
    name for readability in the logs.
    """
    out: dict[str, str] = {}
    for name, value in headers.items():
        if name.lower() in SENSITIVE_HEADER_NAMES:
            out[name] = REDACTED
        else:
            out[name] = value
    return out


def _is_streaming_response(response: http.Response) -> bool:
    """SSE responses arrive as text/event-stream.

    OpenAI's Chat Completions and Anthropic's Messages both use SSE for
    streaming. The Content-Type is the reliable signal.
    """
    ctype = response.headers.get("content-type", "")
    return "text/event-stream" in ctype.lower()


def _safe_json(raw: bytes) -> Any:
    """Best-effort JSON parse. Returns None on failure."""
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None


def _extract_token_usage(body_json: Any) -> str | None:
    """Pull token counts out of a JSON response body, if present.

    OpenAI (non-streaming):
        body["usage"] = {"prompt_tokens", "completion_tokens", "total_tokens"}
    Anthropic (non-streaming):
        body["usage"] = {"input_tokens", "output_tokens"}

    Streaming responses don't have usage in the same place; we skip them.
    """
    if not isinstance(body_json, dict):
        return None
    usage = body_json.get("usage")
    if not isinstance(usage, dict):
        return None
    if "total_tokens" in usage:  # OpenAI shape
        return (
            f"tokens: prompt={usage.get('prompt_tokens')}, "
            f"completion={usage.get('completion_tokens')}, "
            f"total={usage.get('total_tokens')}"
        )
    if "input_tokens" in usage or "output_tokens" in usage:  # Anthropic shape
        return (
            f"tokens: input={usage.get('input_tokens')}, "
            f"output={usage.get('output_tokens')}"
        )
    return None


class LLMTrafficLogger:
    """Pretty-print and annotate OpenAI / Anthropic request/response pairs.

    Event hooks used:
        request(flow):  full request body has been read
        response(flow): full response body has been read (or full stream)
    """

    def request(self, flow: http.HTTPFlow) -> None:
        if flow.request.host not in TARGET_HOSTS:
            return

        safe_headers = _redact_headers(flow.request.headers)
        body_json = _safe_json(flow.request.get_content() or b"")

        logger.info("=" * 72)
        logger.info("REQ  %s %s", flow.request.method, flow.request.pretty_url)
        logger.info("  headers:\n%s", json.dumps(safe_headers, indent=2))
        if body_json is not None:
            logger.info("  body:\n%s", json.dumps(body_json, indent=2))
        else:
            raw = flow.request.get_content() or b""
            logger.info("  body: <non-JSON, %d bytes>", len(raw))

    def response(self, flow: http.HTTPFlow) -> None:
        if flow.request.host not in TARGET_HOSTS or flow.response is None:
            return

        streaming = _is_streaming_response(flow.response)
        safe_headers = _redact_headers(flow.response.headers)

        logger.info("-" * 72)
        logger.info(
            "RES  %s %s  [%s]",
            flow.response.status_code,
            flow.request.pretty_url,
            "STREAMING" if streaming else "buffered",
        )
        logger.info("  headers:\n%s", json.dumps(safe_headers, indent=2))

        if streaming:
            # SSE bodies are not JSON. We record the byte count but do not
            # attempt to reconstruct message text here; the structural
            # request/response pair is still useful as an audit record.
            raw = flow.response.get_content() or b""
            logger.info("  body: <server-sent events, %d bytes>", len(raw))
            return

        body_json = _safe_json(flow.response.get_content() or b"")
        if body_json is not None:
            logger.info("  body:\n%s", json.dumps(body_json, indent=2))
            usage = _extract_token_usage(body_json)
            if usage:
                logger.info("  %s", usage)
        else:
            raw = flow.response.get_content() or b""
            logger.info("  body: <non-JSON, %d bytes>", len(raw))


# mitmproxy discovers this list on import.
addons = [LLMTrafficLogger()]