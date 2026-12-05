"""Specialist & Supervisor AI Copilot API endpoints (sessions, pre-warm briefs, chat, E2E trace)."""

from __future__ import annotations

import json
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, nullslast, select
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_current_auth, get_db_from_app, require_roles, utcnow
from ..config import Settings, get_settings
from ..models import AgentChatMessage, AgentChatSession, AssistantNotification, Ticket
from ..security import verify_csrf
from ..services.copilot import SpecialistCopilotService, format_ticket_chat_title
from ..services.observer import ProactiveObserverService
from ..services.solution_memory import SolutionMemoryService
from ..taxonomy import TicketStatus, UserRole
from .schemas import (
    AgentChatMessageResponse,
    AgentChatSessionDetailResponse,
    AgentChatSessionListResponse,
    AgentChatSessionResponse,
    AssistantNotificationListResponse,
    AssistantNotificationResponse,
    ObserverSweepResponse,
    SendChatMessageRequest,
    SendChatMessageResponse,
    TicketE2ETraceResponse,
)
from .ws import QueueHub

logger = logging.getLogger("svr_platform.assistant")


def _require_csrf(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    verify_csrf(request, settings)


def _get_ticket_in_org(db: Session, ticket_id: str, organization_id: str) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or ticket.organization_id != organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
    return ticket


def _assert_ticket_assistant_access(ctx: AuthContext, ticket: Ticket) -> None:
    """Ticket side chats belong exclusively to the assigned specialist."""
    if ctx.role in (UserRole.ADMIN, UserRole.SUPERVISOR):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ticket side chats are reserved for assigned specialists.",
        )
    if ctx.role != UserRole.AGENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned specialists may open ticket side chats.",
        )
    if not ctx.user.linked_agent_id or ticket.assigned_agent_id != ctx.user.linked_agent_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Specialists may only access assistant sessions for cases assigned to them.",
        )


def _assert_session_access(db: Session, ctx: AuthContext, session: AgentChatSession) -> Ticket | None:
    if session.organization_id != ctx.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant session not found.")
    if session.session_type == "main":
        if session.owner_user_id != ctx.user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Main assistant sessions are private to each user.",
            )
        return None

    if ctx.role in (UserRole.ADMIN, UserRole.SUPERVISOR):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ticket side chats are reserved for assigned specialists.",
        )

    ticket = db.get(Ticket, session.ticket_id) if session.ticket_id else None
    if ctx.role == UserRole.AGENT:
        allowed = (
            (ticket is not None and bool(ctx.user.linked_agent_id) and ticket.assigned_agent_id == ctx.user.linked_agent_id)
            or (ticket is None and session.owner_user_id == ctx.user.id)
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Specialists may only access assistant sessions for cases assigned to them.",
            )
    return ticket


def _serialize_notification(notif: AssistantNotification) -> AssistantNotificationResponse:
    return AssistantNotificationResponse(
        id=notif.id,
        organization_id=notif.organization_id,
        target_user_id=notif.target_user_id,
        session_id=notif.session_id,
        ticket_id=notif.ticket_id,
        call_id=notif.call_id,
        category=notif.category,
        severity=notif.severity,
        title=notif.title,
        body=notif.body,
        payload=dict(notif.payload_json or {}),
        is_read=notif.is_read,
        read_at=notif.read_at,
        created_at=notif.created_at,
    )


def _serialize_message(msg: AgentChatMessage) -> AgentChatMessageResponse:
    return AgentChatMessageResponse(
        id=msg.id,
        session_id=msg.session_id,
        role=msg.role,
        message_kind=msg.message_kind,
        content=msg.content,
        structured_json=msg.structured_json,
        citations=list(msg.citations_json or []),
        created_at=msg.created_at,
    )


def _serialize_session(sess: AgentChatSession) -> AgentChatSessionResponse:
    return AgentChatSessionResponse(
        id=sess.id,
        organization_id=sess.organization_id,
        owner_user_id=sess.owner_user_id,
        owner_agent_id=sess.owner_agent_id,
        ticket_id=sess.ticket_id,
        session_type=sess.session_type,
        title=sess.title,
        status=sess.status,
        prewarm_status=sess.prewarm_status,
        brief=sess.brief_json,
        unread_count=sess.unread_count,
        is_activated=bool(getattr(sess, "is_activated", True)),
        agent_persona=str(getattr(sess, "agent_persona", "domain_specialist") or "domain_specialist"),
        last_message_at=sess.last_message_at,
        completed_at=sess.completed_at,
        created_at=sess.created_at,
        updated_at=sess.updated_at,
    )


def _build_session_detail(
    db: Session,
    *,
    copilot: SpecialistCopilotService,
    ctx: AuthContext,
    session: AgentChatSession,
    mark_read: bool,
) -> AgentChatSessionDetailResponse:
    if mark_read and session.unread_count > 0:
        session.unread_count = 0
        db.commit()
        db.refresh(session)

    stmt = (
        select(AgentChatMessage)
        .where(AgentChatMessage.session_id == session.id)
        .order_by(AgentChatMessage.created_at.asc())
    )
    if session.session_type == "main":
        stmt = stmt.where(AgentChatMessage.message_kind.notin_(("notification", "daily_briefing")))
    messages = list(db.scalars(stmt).all())
    trace: dict | None = None
    if session.ticket_id:
        viewer_agent = ctx.user.linked_agent_id if ctx.role == UserRole.AGENT else None
        viewer_dept = ctx.user.department_id if ctx.role == UserRole.SUPERVISOR else None
        trace = copilot.tools.trace_ticket_e2e(
            db,
            organization_id=ctx.organization_id,
            ticket_id=session.ticket_id,
            viewer_agent_id=viewer_agent,
            viewer_department_id=viewer_dept,
        )
    return AgentChatSessionDetailResponse(
        session=_serialize_session(session),
        messages=[_serialize_message(m) for m in messages],
        ticket_trace=trace,
    )


def create_assistant_router() -> APIRouter:
    """Create the AI Copilot workspace and per-ticket drawer FastAPI router."""
    router = APIRouter()

    @router.get(
        "/api/assistant/sessions",
        response_model=AgentChatSessionListResponse,
        tags=["Assistant"],
    )
    async def list_assistant_sessions(
        request: Request,
        status_filter: Literal["all", "active", "completed"] = Query(default="all"),
        limit: int = Query(default=40, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AgentChatSessionListResponse:
        copilot: SpecialistCopilotService = request.app.state.copilot
        main_sess = copilot.ensure_main_session(
            db,
            organization_id=ctx.organization_id,
            user_id=ctx.user.id,
            linked_agent_id=ctx.user.linked_agent_id,
            role=ctx.role.value,
            department_id=ctx.user.department_id,
        )

        # Admin & Department Supervisor assistants use Main only (no per-ticket side chats).
        if ctx.role in (UserRole.ADMIN, UserRole.SUPERVISOR):
            return AgentChatSessionListResponse(
                main_session=_serialize_session(main_sess),
                ticket_sessions=[],
                total_ticket_sessions=0,
            )

        # Specialist side chats are lazily activated when used on an assigned case.
        if ctx.role == UserRole.AGENT:
            if not ctx.user.linked_agent_id:
                return AgentChatSessionListResponse(
                    main_session=_serialize_session(main_sess),
                    ticket_sessions=[],
                    total_ticket_sessions=0,
                )
            base_stmt = (
                select(AgentChatSession)
                .join(Ticket, Ticket.id == AgentChatSession.ticket_id)
                .where(
                    AgentChatSession.organization_id == ctx.organization_id,
                    AgentChatSession.session_type == "ticket",
                    AgentChatSession.is_activated.is_(True),
                    Ticket.assigned_agent_id == ctx.user.linked_agent_id,
                )
            )
            count_stmt = (
                select(func.count(AgentChatSession.id))
                .join(Ticket, Ticket.id == AgentChatSession.ticket_id)
                .where(
                    AgentChatSession.organization_id == ctx.organization_id,
                    AgentChatSession.session_type == "ticket",
                    AgentChatSession.is_activated.is_(True),
                    Ticket.assigned_agent_id == ctx.user.linked_agent_id,
                )
            )
        else:
            base_stmt = select(AgentChatSession).where(
                AgentChatSession.organization_id == ctx.organization_id,
                AgentChatSession.session_type == "ticket",
                AgentChatSession.is_activated.is_(True),
            )
            count_stmt = select(func.count(AgentChatSession.id)).where(
                AgentChatSession.organization_id == ctx.organization_id,
                AgentChatSession.session_type == "ticket",
                AgentChatSession.is_activated.is_(True),
            )

        if status_filter != "all":
            base_stmt = base_stmt.where(AgentChatSession.status == status_filter)
            count_stmt = count_stmt.where(AgentChatSession.status == status_filter)

        total = int(db.scalar(count_stmt) or 0)
        sessions = list(
            db.scalars(
                base_stmt.order_by(
                    nullslast(AgentChatSession.last_message_at.desc()),
                    AgentChatSession.updated_at.desc(),
                )
                .offset(offset)
                .limit(limit)
            ).all()
        )
        t_ids = [s.ticket_id for s in sessions if s.ticket_id]
        if t_ids:
            tk_map = {t.id: t for t in db.scalars(select(Ticket).where(Ticket.id.in_(t_ids))).all()}
            renamed = False
            for s in sessions:
                tk = tk_map.get(s.ticket_id or "")
                if tk is not None:
                    friendly = format_ticket_chat_title(tk)
                    if s.title != friendly:
                        s.title = friendly
                        renamed = True
            if renamed:
                db.commit()
        return AgentChatSessionListResponse(
            main_session=_serialize_session(main_sess),
            ticket_sessions=[_serialize_session(s) for s in sessions],
            total_ticket_sessions=total,
        )

    @router.get(
        "/api/assistant/sessions/by-ticket/{ticket_id}",
        response_model=AgentChatSessionDetailResponse,
        tags=["Assistant"],
    )
    async def get_ticket_assistant_session(
        ticket_id: str,
        request: Request,
        mark_read: bool = Query(default=True),
        activate: bool = Query(default=True),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AgentChatSessionDetailResponse:
        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_ticket_assistant_access(ctx, ticket)

        copilot: SpecialistCopilotService = request.app.state.copilot
        session = copilot.ensure_ticket_session(db, ticket=ticket, activate=activate)

        if session.prewarm_status == "pending" and ticket.status not in (
            TicketStatus.RECEIVED.value,
            TicketStatus.PROCESSING.value,
            TicketStatus.RESOLVED.value,
            TicketStatus.CLOSED.value,
        ):
            queue_hub: QueueHub = request.app.state.queue_hub
            prewarmed = copilot.prewarm_ticket_session(
                db,
                ticket_id=ticket.id,
                memory_service=getattr(request.app.state, "memory_service", None),
                solution_memory=getattr(request.app.state, "solution_memory", None),
                reason="follow_up_retry" if ticket.status == TicketStatus.FOLLOW_UP.value else "ticket_ready",
                activate=activate,
                on_update=lambda evt: queue_hub.broadcast_threadsafe(ctx.organization_id, evt),
            )
            if prewarmed is not None:
                session = prewarmed
        else:
            db.commit()
            db.refresh(session)

        return _build_session_detail(db, copilot=copilot, ctx=ctx, session=session, mark_read=mark_read)

    @router.post(
        "/api/assistant/sessions/by-ticket/{ticket_id}/prewarm",
        response_model=AgentChatSessionDetailResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def refresh_ticket_assistant_brief(
        ticket_id: str,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AgentChatSessionDetailResponse:
        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_ticket_assistant_access(ctx, ticket)

        copilot: SpecialistCopilotService = request.app.state.copilot
        queue_hub: QueueHub = request.app.state.queue_hub
        session = copilot.prewarm_ticket_session(
            db,
            ticket_id=ticket.id,
            memory_service=getattr(request.app.state, "memory_service", None),
            solution_memory=getattr(request.app.state, "solution_memory", None),
            reason="manual_refresh",
            activate=True,
            on_update=lambda evt: queue_hub.broadcast_threadsafe(ctx.organization_id, evt),
        )
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
        return _build_session_detail(db, copilot=copilot, ctx=ctx, session=session, mark_read=True)

    @router.get(
        "/api/assistant/sessions/{session_id}/messages",
        response_model=AgentChatSessionDetailResponse,
        tags=["Assistant"],
    )
    async def get_assistant_session_messages(
        session_id: str,
        request: Request,
        mark_read: bool = Query(default=True),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AgentChatSessionDetailResponse:
        session = db.get(AgentChatSession, session_id)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant session not found.")
        _assert_session_access(db, ctx, session)

        copilot: SpecialistCopilotService = request.app.state.copilot
        return _build_session_detail(db, copilot=copilot, ctx=ctx, session=session, mark_read=mark_read)

    @router.post(
        "/api/assistant/sessions/{session_id}/messages",
        response_model=SendChatMessageResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def post_assistant_session_message(
        session_id: str,
        body: SendChatMessageRequest,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> SendChatMessageResponse:
        session = db.get(AgentChatSession, session_id)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant session not found.")
        _assert_session_access(db, ctx, session)

        copilot: SpecialistCopilotService = request.app.state.copilot
        solution_memory: SolutionMemoryService | None = getattr(request.app.state, "solution_memory", None)
        queue_hub: QueueHub = request.app.state.queue_hub
        viewer_agent_id = ctx.user.linked_agent_id if ctx.role == UserRole.AGENT else None

        try:
            user_msg, assistant_msg = copilot.send_user_message(
                db,
                session=session,
                viewer_agent_id=viewer_agent_id,
                viewer_role=ctx.role.value,
                viewer_department_id=ctx.user.department_id,
                content=body.content,
                images=body.images or None,
                solution_memory=solution_memory,
                on_update=lambda evt: queue_hub.broadcast_threadsafe(ctx.organization_id, evt),
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        db.refresh(session)
        return SendChatMessageResponse(
            session=_serialize_session(session),
            user_message=_serialize_message(user_msg),
            assistant_message=_serialize_message(assistant_msg),
        )

    @router.post(
        "/api/assistant/sessions/{session_id}/messages/stream",
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def stream_assistant_session_message(
        session_id: str,
        body: SendChatMessageRequest,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> StreamingResponse:
        session = db.get(AgentChatSession, session_id)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant session not found.")
        _assert_session_access(db, ctx, session)

        copilot: SpecialistCopilotService = request.app.state.copilot
        solution_memory: SolutionMemoryService | None = getattr(request.app.state, "solution_memory", None)
        queue_hub: QueueHub = request.app.state.queue_hub
        db_manager = request.app.state.db_manager
        viewer_agent_id = ctx.user.linked_agent_id if ctx.role == UserRole.AGENT else None
        viewer_role = ctx.role.value
        viewer_dept_id = ctx.user.department_id
        org_id = ctx.organization_id

        def _event_generator():
            try:
                with db_manager.session_factory() as stream_db:
                    stream_session = stream_db.get(AgentChatSession, session_id)
                    if stream_session is None:
                        yield f"data: {json.dumps({'type': 'error', 'detail': 'Assistant session not found.'}, ensure_ascii=False)}\n\n"
                        return
                    for evt in copilot.stream_user_message(
                        stream_db,
                        session=stream_session,
                        viewer_agent_id=viewer_agent_id,
                        viewer_role=viewer_role,
                        viewer_department_id=viewer_dept_id,
                        content=body.content,
                        images=body.images or None,
                        solution_memory=solution_memory,
                        on_update=lambda upd: queue_hub.broadcast_threadsafe(org_id, upd),
                    ):
                        if evt.get("type") == "done":
                            sess_obj = evt["session"]
                            stream_db.refresh(sess_obj)
                            payload = {
                                "type": "done",
                                "session": _serialize_session(sess_obj).model_dump(mode="json"),
                                "user_message": _serialize_message(evt["user_message"]).model_dump(mode="json"),
                                "assistant_message": _serialize_message(evt["assistant_message"]).model_dump(mode="json"),
                            }
                        else:
                            payload = evt
                        yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            except ValueError as exc:
                yield f"data: {json.dumps({'type': 'error', 'detail': str(exc)}, ensure_ascii=False)}\n\n"
            except Exception as exc:
                logger.exception("Copilot stream error for session %s: %s", session_id, exc)
                yield f"data: {json.dumps({'type': 'error', 'detail': 'Assistant processing failed.'}, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            _event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.delete(
        "/api/assistant/sessions/{session_id}/messages",
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def reset_assistant_session_messages(
        session_id: str,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> dict[str, int]:
        session = db.get(AgentChatSession, session_id)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant session not found.")
        _assert_session_access(db, ctx, session)

        deleted = db.execute(
            delete(AgentChatMessage).where(AgentChatMessage.session_id == session.id)
        ).rowcount or 0
        session.unread_count = 0
        session.last_message_at = None
        db.commit()
        return {"deleted": int(deleted)}

    @router.get(
        "/api/assistant/tickets/{ticket_id}/trace",
        response_model=TicketE2ETraceResponse,
        tags=["Assistant"],
    )
    async def get_ticket_e2e_trace(
        ticket_id: str,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> TicketE2ETraceResponse:
        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_ticket_assistant_access(ctx, ticket)

        copilot: SpecialistCopilotService = request.app.state.copilot
        viewer_agent_id = ctx.user.linked_agent_id if ctx.role == UserRole.AGENT else None
        viewer_dept_id = ctx.user.department_id if ctx.role == UserRole.SUPERVISOR else None
        trace = copilot.tools.trace_ticket_e2e(
            db,
            organization_id=ctx.organization_id,
            ticket_id=ticket.id,
            viewer_agent_id=viewer_agent_id,
            viewer_department_id=viewer_dept_id,
        )
        if trace is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket trace not available.")
        return TicketE2ETraceResponse(trace=trace)

    @router.get(
        "/api/assistant/notifications",
        response_model=AssistantNotificationListResponse,
        tags=["Assistant"],
    )
    async def list_assistant_notifications(
        unread_only: bool = Query(default=False),
        limit: int = Query(default=30, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AssistantNotificationListResponse:
        base_filters = [
            AssistantNotification.organization_id == ctx.organization_id,
            AssistantNotification.target_user_id == ctx.user.id,
        ]
        unread_count = int(
            db.scalar(
                select(func.count(AssistantNotification.id)).where(
                    *base_filters, AssistantNotification.is_read.is_(False)
                )
            )
            or 0
        )
        filters = list(base_filters)
        if unread_only:
            filters.append(AssistantNotification.is_read.is_(False))
        total = int(db.scalar(select(func.count(AssistantNotification.id)).where(*filters)) or 0)
        rows = list(
            db.scalars(
                select(AssistantNotification)
                .where(*filters)
                .order_by(AssistantNotification.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        return AssistantNotificationListResponse(
            items=[_serialize_notification(r) for r in rows],
            unread_count=unread_count,
            total=total,
        )

    @router.post(
        "/api/assistant/notifications/{notification_id}/read",
        response_model=AssistantNotificationResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def mark_notification_read(
        notification_id: str,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AssistantNotificationResponse:
        notif = db.get(AssistantNotification, notification_id)
        if notif is None or notif.organization_id != ctx.organization_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
        if notif.target_user_id != ctx.user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify another user's notification.",
            )
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = utcnow()
            db.commit()
            db.refresh(notif)
        return _serialize_notification(notif)

    @router.post(
        "/api/assistant/notifications/read-all",
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def mark_all_notifications_read(
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> dict[str, int]:
        rows = list(
            db.scalars(
                select(AssistantNotification).where(
                    AssistantNotification.organization_id == ctx.organization_id,
                    AssistantNotification.target_user_id == ctx.user.id,
                    AssistantNotification.is_read.is_(False),
                )
            ).all()
        )
        now = utcnow()
        for r in rows:
            r.is_read = True
            r.read_at = now
        if rows:
            db.commit()
        return {"marked_read": len(rows)}

    @router.post(
        "/api/assistant/briefing/generate",
        response_model=AssistantNotificationResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def generate_briefing_now(
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> AssistantNotificationResponse:
        observer: ProactiveObserverService = request.app.state.observer
        copilot: SpecialistCopilotService = request.app.state.copilot
        queue_hub: QueueHub = request.app.state.queue_hub
        notif = observer.generate_daily_briefing(
            db,
            organization_id=ctx.organization_id,
            user=ctx.user,
            copilot=copilot,
            on_update=lambda evt: queue_hub.broadcast_threadsafe(ctx.organization_id, evt),
            force=True,
        )
        if notif is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to generate briefing.")
        return _serialize_notification(notif)

    @router.post(
        "/api/assistant/observer/run",
        response_model=ObserverSweepResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Assistant"],
    )
    async def run_observer_sweep_now(
        request: Request,
        ctx: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
        db: Session = Depends(get_db_from_app),
    ) -> ObserverSweepResponse:
        observer: ProactiveObserverService = request.app.state.observer
        copilot: SpecialistCopilotService = request.app.state.copilot
        queue_hub: QueueHub = request.app.state.queue_hub
        created = observer.run_sweep(
            db,
            organization_id=ctx.organization_id,
            copilot=copilot,
            on_update=lambda evt: queue_hub.broadcast_threadsafe(ctx.organization_id, evt),
        )
        return ObserverSweepResponse(
            emitted_count=len(created),
            notifications=[_serialize_notification(n) for n in created],
        )

    return router
