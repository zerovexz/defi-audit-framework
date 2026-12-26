"""Normalize a bounded Responses API stream using its terminal response envelope."""
from chat_stream import event_data
from providers import ProviderError


TERMINAL = frozenset({"response.completed", "response.failed", "response.incomplete", "response.cancelled"})
ITEM_TYPES = {"message", "reasoning"}
LIMIT = 8192


def usage_counts(usage):
    if not isinstance(usage, dict):
        return None
    counts = usage.get("input_tokens"), usage.get("output_tokens")
    return counts if all(type(value) is int and value >= 0 for value in counts) else None


def output_text(payload):
    pieces = {}
    for output, item in enumerate(payload["output"]):
        kind = item["type"]
        if kind not in ITEM_TYPES:
            raise ProviderError("provider_stream_tool_call")
        if kind == "reasoning":
            continue
        if item.get("role", "assistant") != "assistant" or item.get("status", "completed") != "completed":
            raise ProviderError("invalid_provider_envelope")
        for content, part in enumerate(item["content"]):
            if part["type"] == "refusal":
                raise ProviderError("provider_refusal")
            if part["type"] != "output_text" or not isinstance(part["text"], str):
                raise ProviderError("invalid_provider_envelope")
            pieces[output, content] = part["text"]
    if not pieces:
        raise ProviderError("invalid_provider_envelope")
    if sum(map(len, pieces.values())) > LIMIT:
        raise ProviderError("response_limit")
    return pieces


def envelope(data, strict_json, canonical):
    terminal, deltas, total = None, {}, 0
    done = False
    try:
        for record in event_data(data):
            if record == b"[DONE]" and terminal is not None and not done:
                done = True
                continue
            if terminal is not None or record == b"[DONE]":
                raise ProviderError("invalid_provider_envelope")
            event = strict_json(record)
            kind = event["type"]
            if kind in TERMINAL:
                terminal = event["response"]
                if not isinstance(terminal, dict) or terminal["status"] != kind.removeprefix("response."):
                    raise ValueError
            elif kind == "error":
                raise ProviderError("provider_stream_error")
            elif kind in {"response.output_item.added", "response.output_item.done"}:
                if event["item"]["type"] not in ITEM_TYPES:
                    raise ProviderError("provider_stream_tool_call")
            elif kind in {"response.refusal.delta", "response.refusal.done"}:
                raise ProviderError("provider_refusal")
            elif kind == "response.output_text.delta":
                part = event["delta"]
                key = event["output_index"], event["content_index"]
                if not isinstance(part, str) or any(type(index) is not int or index < 0 for index in key):
                    raise ValueError
                total += len(part)
                if total > LIMIT:
                    raise ProviderError("response_limit")
                deltas.setdefault(key, []).append(part)
        if terminal is None:
            raise ProviderError("provider_stream_incomplete")
        if terminal["status"] == "completed":
            pieces = output_text(terminal)
            if deltas and {key: "".join(values) for key, values in deltas.items()} != pieces:
                raise ProviderError("provider_stream_text_mismatch")
        return canonical(terminal)
    except ProviderError as error:
        if terminal is not None:
            error.usage = usage_counts(terminal.get("usage"))
        raise
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
        raise ProviderError("invalid_provider_envelope") from None
