from typing import AsyncGenerator

from anthropic import AsyncAnthropic, APIStatusError

from app.config import settings

_client: AsyncAnthropic | None = None


def get_client() -> AsyncAnthropic:
    global _client
    if _client is None:
        kwargs = {"api_key": settings.anthropic_api_key}
        if settings.anthropic_base_url:
            kwargs["base_url"] = settings.anthropic_base_url
        _client = AsyncAnthropic(**kwargs)
    return _client


async def stream_response(
    messages: list[dict],
    model: str = "claude-sonnet-4-6",
    max_tokens: int = 64000,
    system_prompt: str | None = None,
) -> AsyncGenerator[dict, None]:
    """Stream Claude response, yielding dict events.

    Yields:
        {"type": "text", "content": "..."}  -- per text delta
        {"type": "done", "usage": {...}}     -- final
        {"type": "error", "message": "..."}  -- on failure
    """
    client = get_client()
    kwargs = dict(
        model=model,
        max_tokens=max_tokens,
        messages=messages,
    )
    if system_prompt:
        kwargs["system"] = system_prompt

    try:
        async with client.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                yield {"type": "text", "content": text}

            final = await stream.get_final_message()
            usage = {
                "input_tokens": final.usage.input_tokens,
                "output_tokens": final.usage.output_tokens,
                "cache_creation_input_tokens": final.usage.cache_creation_input_tokens,
                "cache_read_input_tokens": final.usage.cache_read_input_tokens,
            }
            yield {"type": "done", "usage": usage, "stop_reason": final.stop_reason}
    except APIStatusError as e:
        yield {"type": "error", "message": str(e), "code": e.status_code}
    except Exception as e:
        yield {"type": "error", "message": str(e), "code": "internal_error"}
