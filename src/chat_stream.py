"""Normalize a bounded OpenAI-compatible Chat Completions event stream."""
from providers import ProviderError


def event_data(data):
    fields = []
    for line in data.splitlines():
        if not line:
            if fields:
                yield b"\n".join(fields)
                fields.clear()
            continue
        if line.startswith(b"data:"):
            value = line[5:]
            fields.append(value[1:] if value.startswith(b" ") else value)
    if fields:
        raise ProviderError("provider_stream_incomplete")


def envelope(data, strict_json, canonical):
    text = []
    characters = 0
    usage = None
    finish = None
    terminated = False
    try:
        for record in event_data(data):
            if terminated:
                raise ProviderError("invalid_provider_envelope")
            if record == b"[DONE]":
                terminated = True
                continue
            frame = strict_json(record)
            if frame.get("error"):
                raise ProviderError("provider_stream_error")
            if frame.get("usage") is not None:
                if not isinstance(frame["usage"], dict):
                    raise ValueError
                usage = frame["usage"]
            choices = frame.get("choices", [])
            if type(choices) is not list:
                raise ValueError
            if not choices:
                continue
            choice, = choices
            if choice.get("index", 0) != 0 or finish is not None:
                raise ValueError
            delta = choice.get("delta") or {}
            content = delta.get("content")
            if delta.get("tool_calls") or delta.get("function_call"):
                raise ProviderError("provider_stream_tool_call")
            if content is not None:
                if not isinstance(content, str):
                    raise ValueError
                characters += len(content)
                if characters > 8192:
                    raise ProviderError("response_limit")
                text.append(content)
            finish = choice.get("finish_reason")
    except ProviderError:
        raise
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
        raise ProviderError("invalid_provider_envelope") from None
    if not terminated or finish is None:
        error = ProviderError("provider_stream_incomplete")
        if isinstance(usage, dict):
            counts = usage.get("prompt_tokens"), usage.get("completion_tokens")
            if all(type(value) is int and value >= 0 for value in counts):
                error.usage = counts
        raise error
    if usage is None:
        raise ProviderError("provider_usage_missing")
    return canonical({"choices": [{"finish_reason": finish, "message": {"content": "".join(text)}}],
                      "usage": usage})
