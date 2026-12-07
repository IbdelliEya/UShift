import asyncio
import json
from collections import defaultdict

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..database import SessionLocal, get_db
from ..deps import get_current_user
from ..models import ChatMessage, User
from ..rate_limit import RateLimiter
from ..schemas import ChatMessageOut
from ..security import decode_access_token

router = APIRouter(tags=["chat"])

MAX_MESSAGE_LENGTH = 1000
message_limiter = RateLimiter(max_requests=20, window_seconds=10)


def to_out(msg: ChatMessage) -> ChatMessageOut:
    return ChatMessageOut(
        id=msg.id, user_id=msg.user_id, user_name=msg.user.name, content=msg.content, created_at=msg.created_at
    )


class ChatHub:
    """Keeps the open WebSocket connections, grouped by business."""

    def __init__(self) -> None:
        self.rooms: dict[int, set[WebSocket]] = defaultdict(set)
        self.lock = asyncio.Lock()

    async def join(self, business_id: int, ws: WebSocket) -> None:
        async with self.lock:
            self.rooms[business_id].add(ws)

    async def leave(self, business_id: int, ws: WebSocket) -> None:
        async with self.lock:
            self.rooms[business_id].discard(ws)

    async def broadcast(self, business_id: int, payload: dict) -> None:
        text = json.dumps(payload, default=str)
        for ws in list(self.rooms[business_id]):
            try:
                await ws.send_text(text)
            except Exception:
                await self.leave(business_id, ws)


hub = ChatHub()


@router.get("/api/chat/messages", response_model=list[ChatMessageOut])
def recent_messages(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.business_id == user.business_id)
        .options(selectinload(ChatMessage.user))
        .order_by(ChatMessage.created_at.desc())
        .limit(50)
    ).all()
    return [to_out(m) for m in reversed(messages)]


@router.websocket("/ws/chat")
async def chat_socket(ws: WebSocket):
    # Only accept connections from the frontend's own origin.
    origin = ws.headers.get("origin")
    if origin and origin not in get_settings().cors_origin_list:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws.accept()
    # The token is sent as the first message (not in the URL, so it never ends up in server logs).
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), timeout=10))
        user_id = decode_access_token(str(first.get("token", "")))
    except (asyncio.TimeoutError, ValueError, AttributeError, WebSocketDisconnect):
        user_id = None
    if user_id is None:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    with SessionLocal() as db:
        user = db.get(User, user_id)
        if user is None:
            await ws.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        business_id, user_name = user.business_id, user.name

    await hub.join(business_id, ws)
    await ws.send_text(json.dumps({"type": "ready"}))
    try:
        while True:
            raw = await ws.receive_text()
            try:
                content = str(json.loads(raw).get("content", "")).strip()
            except (ValueError, AttributeError):
                continue
            if not content or len(content) > MAX_MESSAGE_LENGTH:
                continue
            try:
                message_limiter.check(f"chat:{user_id}")
            except Exception:
                await ws.send_text(json.dumps({"type": "error", "detail": "You are sending messages too fast"}))
                continue
            with SessionLocal() as db:
                msg = ChatMessage(business_id=business_id, user_id=user_id, content=content)
                db.add(msg)
                db.commit()
                payload = {
                    "type": "message",
                    "message": ChatMessageOut(
                        id=msg.id, user_id=user_id, user_name=user_name, content=content, created_at=msg.created_at
                    ).model_dump(mode="json"),
                }
            await hub.broadcast(business_id, payload)
    except WebSocketDisconnect:
        pass
    finally:
        await hub.leave(business_id, ws)
