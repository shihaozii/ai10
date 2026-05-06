from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
import aiosqlite

from app.services.auth_service import verify_password, hash_password, create_access_token, decode_access_token
from app.database import get_db
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class CreateUserRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


@router.post("/login")
async def login(req: LoginRequest, db=Depends(get_db)) -> TokenResponse:
    cursor = await db.execute(
        "SELECT id, password_hash FROM users WHERE username = ?",
        [req.username],
    )
    user = await cursor.fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    pw_hash = user["password_hash"]
    if pw_hash and (pw_hash.startswith("$2b$") or pw_hash.startswith("$2a$")):
        if not verify_password(req.password, pw_hash):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
    elif req.password != pw_hash:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token = create_access_token(req.username)
    return TokenResponse(access_token=token, username=req.username)


@router.post("/users")
async def create_user(
    req: CreateUserRequest,
    authorization: str = Header(...),
    db=Depends(get_db),
):
    # Verify admin password
    if authorization != f"Bearer {settings.admin_password}":
        raise HTTPException(status_code=403, detail="无权限")

    pw_hash = hash_password(req.password)
    try:
        cursor = await db.execute(
            "INSERT INTO users (username, password_hash, display_name) VALUES (?, ?, ?)",
            [req.username, pw_hash, req.username],
        )
        await db.commit()
        return {"id": cursor.lastrowid, "username": req.username}
    except Exception:
        raise HTTPException(status_code=400, detail="用户名已存在")


@router.get("/me")
async def get_me(
    authorization: str = Header(...),
    db=Depends(get_db),
):
    try:
        token = authorization.split(" ", 1)[1]
    except (IndexError, AttributeError):
        raise HTTPException(status_code=401, detail="未授权")

    username = decode_access_token(token)
    if not username:
        raise HTTPException(status_code=401, detail="Token 无效")

    cursor = await db.execute(
        "SELECT id, username, display_name FROM users WHERE username = ?",
        [username],
    )
    user = await cursor.fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return dict(user)


def get_current_user(token: str) -> str:
    username = decode_access_token(token)
    if username is None:
        raise HTTPException(status_code=401, detail="Token 无效或已过期")
    return username
