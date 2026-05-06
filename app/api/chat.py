import json
import asyncio

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import aiosqlite

from app.database import get_db
from app.api.auth import get_current_user
from app.api.conversations import _user_id
from app.services.anthropic_service import stream_response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

router = APIRouter(prefix="/api/chat", tags=["chat"])
security = HTTPBearer()


class ChatRequest(BaseModel):
    conversation_id: int
    message: str
    max_tokens: int = 64000


@router.post("/stream")
async def chat_stream(
    req: ChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)

    # Verify conversation ownership
    cursor = await db.execute(
        "SELECT id, system_prompt FROM conversations WHERE id = ? AND user_id = ?",
        [req.conversation_id, uid],
    )
    conv = await cursor.fetchone()
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")

    system_prompt = conv["system_prompt"]

    # Load conversation history
    cursor = await db.execute(
        "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id",
        [req.conversation_id],
    )
    rows = await cursor.fetchall()
    messages = [{"role": r["role"], "content": r["content"]} for r in rows]
    messages.append({"role": "user", "content": req.message})

    # Save user message immediately
    cursor = await db.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
        [req.conversation_id, req.message],
    )
    user_msg_id = cursor.lastrowid
    await db.commit()

    # Update conversation timestamp
    await db.execute(
        "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        [req.conversation_id],
    )
    await db.commit()

    async def event_generator():
        collected = ""
        usage_info = None
        model = "claude-sonnet-4-6"

        try:
            async for event in stream_response(
                messages=messages,
                model=model,
                max_tokens=req.max_tokens,
                system_prompt=system_prompt,
            ):
                if event["type"] == "text":
                    collected += event["content"]
                line = f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                yield line.encode("utf-8")
                if event["type"] in ("done", "error"):
                    if event["type"] == "done":
                        usage_info = event["usage"]
                    return
        except asyncio.CancelledError:
            # Client disconnected
            return
        finally:
            # Save assistant response and usage to DB
            if collected:
                cursor = await db.execute(
                    """INSERT INTO messages (conversation_id, role, content, input_tokens, output_tokens, model)
                       VALUES (?, 'assistant', ?, ?, ?, ?)""",
                    [
                        req.conversation_id,
                        collected,
                        (usage_info or {}).get("input_tokens", 0),
                        (usage_info or {}).get("output_tokens", 0),
                        model,
                    ],
                )
                msg_id = cursor.lastrowid

                if usage_info:
                    await db.execute(
                        """INSERT INTO usage_logs
                           (user_id, conversation_id, message_id, model, input_tokens, output_tokens,
                            cache_creation_tokens, cache_read_tokens)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        [
                            uid,
                            req.conversation_id,
                            msg_id,
                            model,
                            usage_info.get("input_tokens", 0),
                            usage_info.get("output_tokens", 0),
                            usage_info.get("cache_creation_input_tokens", 0),
                            usage_info.get("cache_read_input_tokens", 0),
                        ],
                    )
                await db.commit()
            await db.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
