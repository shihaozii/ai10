from fastapi import APIRouter, Depends
import aiosqlite

from app.database import get_db
from app.api.auth import get_current_user
from app.api.conversations import _user_id
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

router = APIRouter(prefix="/api/stats", tags=["stats"])
security = HTTPBearer()


@router.get("")
async def get_stats(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db=Depends(get_db),
):
    username = get_current_user(credentials.credentials)
    uid = await _user_id(db, username)

    today_sql = "WHERE user_id = ? AND date(created_at) = date('now')"
    total_sql = "WHERE user_id = ?"

    async def fetch_sum(where: str) -> dict:
        cursor = await db.execute(
            f"""SELECT
                   COALESCE(SUM(input_tokens), 0) as total_input,
                   COALESCE(SUM(output_tokens), 0) as total_output
               FROM usage_logs {where}""",
            [uid],
        )
        return dict(await cursor.fetchone())

    today = await fetch_sum(today_sql)
    total = await fetch_sum(total_sql)

    # Cost estimate using Sonnet 4.6 pricing
    # $3/M input tokens, $15/M output tokens
    cost = {
        "today": (today["total_input"] / 1_000_000 * 3) + (today["total_output"] / 1_000_000 * 15),
        "total": (total["total_input"] / 1_000_000 * 3) + (total["total_output"] / 1_000_000 * 15),
    }

    # Per-conversation breakdown
    cursor = await db.execute(
        """SELECT c.title, SUM(l.input_tokens) as input_tokens, SUM(l.output_tokens) as output_tokens
           FROM usage_logs l
           JOIN conversations c ON c.id = l.conversation_id
           WHERE l.user_id = ?
           GROUP BY l.conversation_id
           ORDER BY MAX(l.created_at) DESC""",
        [uid],
    )
    per_conversation = [dict(r) for r in await cursor.fetchall()]

    return {
        "today": today,
        "total": total,
        "cost_estimate": cost,
        "per_conversation": per_conversation,
    }
