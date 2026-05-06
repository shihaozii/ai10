"""创建用户脚本
用法: python scripts/create_user.py <用户名> <密码>
示例: python scripts/create_user.py 小明 123456
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asyncio
import aiosqlite
from pathlib import Path

from app.database import init_db
from app.config import settings
from app.services.auth_service import hash_password


async def create_user(username: str, password: str):
    await init_db()
    path = Path(settings.database_path)
    db = await aiosqlite.connect(str(path))
    db.row_factory = aiosqlite.Row

    try:
        pw_hash = hash_password(password)
        cursor = await db.execute(
            "INSERT INTO users (username, password_hash, display_name) VALUES (?, ?, ?)",
            [username, pw_hash, username],
        )
        await db.commit()
        print(f"[OK] 用户创建成功: {username} (id={cursor.lastrowid})")
    except Exception as e:
        print(f"[FAIL] 创建失败: {e}")
    finally:
        await db.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("用法: python scripts/create_user.py <用户名> <密码>")
        sys.exit(1)
    asyncio.run(create_user(sys.argv[1], sys.argv[2]))
