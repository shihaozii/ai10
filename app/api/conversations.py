from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import aiosqlite

from app.database import get_db
from app.api.auth import get_current_user
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

router = APIRouter(prefix="/api/conversations", tags=["conversations"])
security = HTTPBearer(auto_error=False)


class ConversationCreate(BaseModel):
    title: str = "新对话"


class ConversationUpdate(BaseModel):
    title: str


async def _user_id(db: aiosqlite.Connection, username: str) -> int:
    cursor = await db.execute("SELECT id FROM users WHERE username = ?", [username])
    row = await cursor.fetchone()
    if row:
        return row["id"]
    # Auto-create user if not exists (shared password model)
    cursor = await db.execute(
        "INSERT INTO users (username, display_name, password_hash) VALUES (?, ?, ?)",
        [username, username, ""],
    )
    await db.commit()
    return cursor.lastrowid


@router.get("")
async def list_conversations(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)
    cursor = await db.execute(
        """SELECT id, title, created_at, updated_at
           FROM conversations
           WHERE user_id = ?
           ORDER BY updated_at DESC""",
        [uid],
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]

@router.post("")
async def create_conversation(
    body: ConversationCreate,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)
    cursor = await db.execute(
        "INSERT INTO conversations (user_id, title) VALUES (?, ?)",
        [uid, body.title],
    )
    await db.commit()
    return {"id": cursor.lastrowid, "title": body.title}

@router.get("/{conv_id}")
async def get_conversation(
    conv_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)
    cursor = await db.execute(
        "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ? AND user_id = ?",
        [conv_id, uid],
    )
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="对话不存在")
    return dict(row)

@router.put("/{conv_id}")
async def update_conversation(
    conv_id: int,
    body: ConversationUpdate,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)
    await db.execute(
        "UPDATE conversations SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
        [body.title, conv_id, uid],
    )
    await db.commit()
    return {"ok": True}

@router.delete("/{conv_id}")
async def delete_conversation(
    conv_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)
    await db.execute("DELETE FROM messages WHERE conversation_id = ?", [conv_id])
    await db.execute(
        "DELETE FROM conversations WHERE id = ? AND user_id = ?",
        [conv_id, uid],
    )
    await db.commit()
    return {"ok": True}

@router.get("/{conv_id}/messages")
async def get_messages(
    conv_id: int,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)
    # Verify ownership
    cursor = await db.execute(
        "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
        [conv_id, uid],
    )
    if not await cursor.fetchone():
        raise HTTPException(status_code=404, detail="对话不存在")
    cursor = await db.execute(
        "SELECT role, content, input_tokens, output_tokens, created_at FROM messages WHERE conversation_id = ? ORDER BY id",
        [conv_id],
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]
