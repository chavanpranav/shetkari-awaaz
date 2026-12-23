import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import run_in_threadpool

from app.auth import get_current_user
from app.database import get_db
from app.llm.chain import run_crop_price_voice_chat
from app.llm.router import ModelConfigurationError
from app.llm.search import SearchConfigurationError
from app.models import ChatMessage, ChatMessageAudio, ChatSession, User
from app.schemas import (
    ChatTurnResponse,
    MessageOut,
    SessionCreateRequest,
    SessionDetailOut,
    SessionOut,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])

MAX_HISTORY_MESSAGES = 6
MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB


def _get_owned_session(
    db: Session,
    session_id: int,
    user_id: int,
    with_messages: bool = False,
) -> ChatSession:
    stmt = select(ChatSession).where(
        ChatSession.id == session_id,
        ChatSession.user_id == user_id,
    )
    if with_messages:
        stmt = stmt.options(
            selectinload(ChatSession.messages).selectinload(ChatMessage.audio)
        )
    chat_session = db.scalar(stmt)
    if chat_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voice session not found.",
        )
    return chat_session


def _serialize_message(msg: ChatMessage) -> MessageOut:
    audio_row = msg.audio
    return MessageOut(
        id=msg.id,
        session_id=msg.session_id,
        role=msg.role,
        has_audio=audio_row is not None,
        audio_mime=audio_row.mime_type if audio_row is not None else None,
        metadata_json=msg.metadata_json,
        created_at=msg.created_at,
    )


def _build_title(label: str | None) -> str:
    clean = " ".join((label or "").strip().split())
    if not clean:
        return "Voice lookup"
    if len(clean) <= 50:
        return clean
    return clean[:47].rstrip() + "..."


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionOut]:
    stmt = (
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(desc(ChatSession.updated_at), desc(ChatSession.id))
    )
    sessions = db.scalars(stmt).all()
    return [SessionOut.model_validate(s) for s in sessions]


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionOut:
    title = (payload.title.strip() if payload and payload.title else "") or "New voice chat"
    chat_session = ChatSession(user_id=current_user.id, title=title)
    db.add(chat_session)
    db.commit()
    db.refresh(chat_session)
    return SessionOut.model_validate(chat_session)


@router.get("/sessions/{session_id}", response_model=SessionDetailOut)
def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionDetailOut:
    chat_session = _get_owned_session(db, session_id, current_user.id, with_messages=True)
    return SessionDetailOut(
        id=chat_session.id,
        title=chat_session.title,
        created_at=chat_session.created_at,
        updated_at=chat_session.updated_at,
        messages=[_serialize_message(m) for m in chat_session.messages],
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    chat_session = _get_owned_session(db, session_id, current_user.id)
    db.delete(chat_session)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/messages/{message_id}/audio")
def get_message_audio(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    stmt = (
        select(ChatMessageAudio)
        .join(ChatMessage, ChatMessage.id == ChatMessageAudio.message_id)
        .join(ChatSession, ChatSession.id == ChatMessage.session_id)
        .where(
            ChatMessageAudio.message_id == message_id,
            ChatSession.user_id == current_user.id,
        )
    )
    audio_row = db.scalar(stmt)
    if audio_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audio recording not found.",
        )
    return Response(content=audio_row.data, media_type=audio_row.mime_type)


@router.post("/sessions/{session_id}/voice", response_model=ChatTurnResponse)
async def send_voice_message(
    session_id: int,
    audio: UploadFile = File(...),
    language: str = Form(default="auto"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatTurnResponse:
    audio_bytes = await audio.read()
    if not audio_bytes or len(audio_bytes) < 256:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Audio recording was empty or too short. Please try speaking again.",
        )
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio recording is too large. Please keep it under 15 MB.",
        )

    content_type = (audio.content_type or "audio/webm").split(";")[0].strip()
    filename = audio.filename or "recording.webm"

    chat_session = _get_owned_session(db, session_id, current_user.id, with_messages=True)
    prior_messages = chat_session.messages[-MAX_HISTORY_MESSAGES:]
    history_pairs = [(m.role, m.content) for m in prior_messages]

    try:
        result = await run_in_threadpool(
            run_crop_price_voice_chat,
            history=history_pairs,
            audio_bytes=audio_bytes,
            filename=filename,
            mime_type=content_type,
            language_hint=language,
        )
    except (ModelConfigurationError, SearchConfigurationError) as exc:
        logger.error("Configuration error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Error processing voice crop price query: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to process your voice request right now. Please try again.",
        ) from exc

    user_message = ChatMessage(
        session_id=chat_session.id,
        role="user",
        content=result.user_transcript,
        metadata_json={"language": result.language_code},
    )
    user_message.audio = ChatMessageAudio(
        mime_type=content_type,
        data=audio_bytes,
    )

    assistant_message = ChatMessage(
        session_id=chat_session.id,
        role="assistant",
        content=result.assistant_text,
        metadata_json=result.metadata,
    )
    assistant_message.audio = ChatMessageAudio(
        mime_type=result.assistant_audio_mime,
        data=result.assistant_audio,
    )

    if len(chat_session.messages) == 0 and chat_session.title in ("New voice chat", "New chat"):
        chat_session.title = _build_title(result.session_label)
    chat_session.updated_at = datetime.now(timezone.utc)

    db.add(user_message)
    db.add(assistant_message)
    db.commit()
    db.refresh(chat_session)
    db.refresh(user_message)
    db.refresh(assistant_message)

    return ChatTurnResponse(
        session=SessionOut.model_validate(chat_session),
        user_message=_serialize_message(user_message),
        assistant_message=_serialize_message(assistant_message),
    )
