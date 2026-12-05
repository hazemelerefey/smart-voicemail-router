"""Callback call recording, outcome resolution, audio playback, and report endpoints."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from cryptography.fernet import InvalidToken
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_current_auth, get_db_from_app, record_audit_event, utcnow
from ..config import Settings, get_settings
from ..crypto import EncryptionService
from ..database import DatabaseManager
from ..models import Agent, AgentSolutionMemory, CallbackCall, CallbackReport, Ticket, Voicemail
from ..security import verify_csrf
from ..services.intake import (
    IntakeValidationError,
    read_upload_limited,
    validate_and_probe_audio,
)
from ..services.memory import AgentMemoryService
from ..services.post_call_learning import PostCallLearningService
from ..services.routing import release_active_assignment
from ..services.sla import record_first_callback_response
from ..services.solution_memory import SolutionMemoryService
from ..services.stt import BaseSTTService
from ..taxonomy import TicketStatus, UserRole
from .schemas import (
    CallbackCallResponse,
    CallbackDiarizedSegment,
    CallbackFinishResponse,
    CallbackReportBrief,
    CallbackReportItem,
    CallbackReportListResponse,
    CallbackStartResponse,
    SolutionMemoryItem,
    SolutionMemoryListResponse,
)
from .ws import QueueHub

logger = logging.getLogger("svr_platform.callbacks")

CALLBACK_MAX_BYTES = 50 * 1024 * 1024  # 50 MB for multi-minute specialist calls
CALLBACK_MAX_DURATION_S = 600.0  # 10 minutes
_ALLOWED_OUTCOMES = frozenset({"resolved", "follow_up"})

_CALLBACK_MEDIA_TYPES: dict[str, str] = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
}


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


def _assert_ticket_callback_access(ctx: AuthContext, ticket: Ticket) -> None:
    """Enforce read-only callback visibility for managers and own-ticket visibility for agents."""
    if ctx.role == UserRole.SUPERVISOR and ctx.user.department_id is not None:
        if ticket.department_id != ctx.user.department_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Department supervisors may only access tickets within their department.",
            )
    if ctx.role != UserRole.AGENT:
        return
    if not ctx.user.linked_agent_id or ticket.assigned_agent_id != ctx.user.linked_agent_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agents may only view callbacks for tickets assigned to them.",
        )


def _assert_callback_mutate_access(ctx: AuthContext, ticket: Ticket) -> None:
    """Only the assigned specialist may start, record, or finish customer callbacks."""
    if ctx.role != UserRole.AGENT or not ctx.user.linked_agent_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned specialist may start, record, or complete customer callbacks.",
        )
    if ticket.assigned_agent_id != ctx.user.linked_agent_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Specialists may only manage callbacks for cases assigned to them.",
        )


def _build_report_brief(report: CallbackReport | None) -> CallbackReportBrief | None:
    if report is None:
        return None
    return CallbackReportBrief(
        id=report.id,
        call_id=report.call_id,
        outcome=report.outcome,
        problem_category=report.problem_category,
        attempt_number=report.attempt_number,
        call_summary=report.call_summary,
        resolution_summary=report.resolution_summary,
        next_action=report.next_action,
        learned_memory_id=report.learned_memory_id,
        created_at=report.created_at,
    )


def _build_call_response(
    call: CallbackCall,
    *,
    agent_name: str | None = None,
    report: CallbackReport | None = None,
) -> CallbackCallResponse:
    segments = [
        CallbackDiarizedSegment(
            speaker_id=str(seg.get("speaker_id") or "S1"),
            role=str(seg.get("role") or "speaker"),
            start_s=float(seg.get("start_s") or 0.0),
            end_s=float(seg.get("end_s") or 0.0),
            text=str(seg.get("text") or ""),
        )
        for seg in (call.diarized_segments_json or [])
        if isinstance(seg, dict)
    ]
    return CallbackCallResponse(
        id=call.id,
        ticket_id=call.ticket_id,
        organization_id=call.organization_id,
        agent_id=call.agent_id,
        agent_name=agent_name,
        recorded_by_user_id=call.recorded_by_user_id,
        attempt_number=call.attempt_number,
        file_name=call.file_name,
        format=call.format,
        size_bytes=call.size_bytes,
        duration_seconds=call.duration_seconds,
        audio_url=f"/api/callbacks/{call.id}/audio" if call.file_path else None,
        outcome=call.outcome,
        processing_status=call.processing_status,
        diarized_segments=segments,
        full_transcript=call.full_transcript,
        specialist_note=call.specialist_note,
        report=_build_report_brief(report),
        started_at=call.started_at,
        ended_at=call.ended_at,
        created_at=call.created_at,
    )


def _ticket_ws_payload(ticket: Ticket, *, previous_agent_id: str | None = None) -> dict[str, Any]:
    return {
        "type": "ticket_update",
        "organization_id": ticket.organization_id,
        "ticket_id": ticket.id,
        "status": ticket.status,
        "priority_score": ticket.priority_score,
        "queue_priority": ticket.queue_priority,
        "assigned_agent_id": ticket.assigned_agent_id,
        "previous_agent_id": previous_agent_id,
        "department_id": ticket.department_id,
        "needs_human_review": ticket.needs_human_review,
        "review_reason": ticket.review_reason,
        "callback_attempts_count": ticket.callback_attempts_count,
    }


def _next_attempt_number(db: Session, ticket_id: str) -> int:
    max_attempt = db.scalar(
        select(func.max(CallbackCall.attempt_number)).where(CallbackCall.ticket_id == ticket_id)
    )
    return int(max_attempt or 0) + 1


def _run_callback_learning_bg(app: FastAPI, call_id: str) -> None:
    db_mgr: DatabaseManager = app.state.db_manager
    crypto: EncryptionService = app.state.crypto
    stt_service: BaseSTTService = app.state.stt_service
    memory_service: AgentMemoryService = app.state.memory_service
    solution_memory: SolutionMemoryService = app.state.solution_memory
    learner: PostCallLearningService = app.state.post_call_learner
    queue_hub: QueueHub = app.state.queue_hub

    with db_mgr.session_factory() as db:
        try:
            learner.process_callback_call(
                db,
                call_id=call_id,
                crypto=crypto,
                stt_service=stt_service,
                memory_service=memory_service,
                solution_memory=solution_memory,
                copilot=getattr(app.state, "copilot", None),
                observer=getattr(app.state, "observer", None),
                on_update=lambda evt: queue_hub.broadcast_threadsafe(evt["organization_id"], evt),
            )
        except Exception as exc:
            logger.exception("Background post-call learning failed for call %s: %s", call_id, exc)


def _run_prewarm_bg(app: FastAPI, ticket_id: str, reason: str) -> None:
    copilot = getattr(app.state, "copilot", None)
    if copilot is None:
        return
    db_mgr: DatabaseManager = app.state.db_manager
    memory_service: AgentMemoryService = app.state.memory_service
    solution_memory: SolutionMemoryService = app.state.solution_memory
    queue_hub: QueueHub = app.state.queue_hub
    with db_mgr.session_factory() as db:
        try:
            copilot.prewarm_ticket_session(
                db,
                ticket_id=ticket_id,
                memory_service=memory_service,
                solution_memory=solution_memory,
                reason=reason,
                on_update=lambda evt: queue_hub.broadcast_threadsafe(evt["organization_id"], evt),
            )
        except Exception as exc:
            logger.warning("Background copilot prewarm failed for ticket %s: %s", ticket_id, exc)


def _enqueue_or_run_prewarm(
    app: FastAPI,
    background_tasks: BackgroundTasks,
    ticket_id: str,
    reason: str = "follow_up_retry",
) -> None:
    cfg: Settings = app.state.settings
    if cfg.redis_url:
        try:
            import redis

            client = redis.Redis.from_url(cfg.redis_url, decode_responses=True, socket_timeout=3.0)
            client.rpush(
                cfg.redis_learning_queue_key,
                json.dumps({"job": "prewarm_ticket", "ticket_id": ticket_id, "reason": reason}),
            )
            return
        except Exception as exc:
            logger.warning("Redis RPUSH failed for prewarm %s (%s); running in-process.", ticket_id, exc)
    background_tasks.add_task(_run_prewarm_bg, app, ticket_id, reason)


def _enqueue_or_run_callback_learning(
    app: FastAPI,
    background_tasks: BackgroundTasks,
    call_id: str,
) -> None:
    cfg: Settings = app.state.settings
    if cfg.redis_url:
        try:
            import redis

            client = redis.Redis.from_url(cfg.redis_url, decode_responses=True, socket_timeout=3.0)
            client.rpush(
                cfg.redis_learning_queue_key,
                json.dumps({"job": "process_callback", "call_id": call_id}),
            )
            return
        except Exception as exc:
            logger.warning("Redis RPUSH failed for callback %s (%s); running in-process.", call_id, exc)
    background_tasks.add_task(_run_callback_learning_bg, app, call_id)


def create_callbacks_router() -> APIRouter:
    """Create the callback recording and post-call reports FastAPI router."""
    router = APIRouter()

    @router.post(
        "/api/tickets/{ticket_id}/callbacks/start",
        response_model=CallbackStartResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Callbacks"],
    )
    async def start_callback(
        ticket_id: str,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> CallbackStartResponse:
        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_callback_mutate_access(ctx, ticket)

        allowed_start = {
            TicketStatus.READY.value,
            TicketStatus.IN_PROGRESS.value,
            TicketStatus.FOLLOW_UP.value,
        }
        if ticket.status not in allowed_start:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot start callback for ticket in '{ticket.status}' state.",
            )

        existing_call = db.scalar(
            select(CallbackCall)
            .where(
                CallbackCall.organization_id == ctx.organization_id,
                CallbackCall.ticket_id == ticket.id,
                CallbackCall.outcome == "in_call",
            )
            .order_by(CallbackCall.attempt_number.desc())
        )
        agent = db.get(Agent, ticket.assigned_agent_id) if ticket.assigned_agent_id else None

        if existing_call is not None:
            dirty = False
            if ticket.status != TicketStatus.IN_PROGRESS.value:
                ticket.status = TicketStatus.IN_PROGRESS.value
                dirty = True
            if ticket.first_callback_at is None:
                record_first_callback_response(ticket, callback_at=existing_call.started_at)
                dirty = True
            if dirty:
                db.commit()
            return CallbackStartResponse(
                call=_build_call_response(existing_call, agent_name=agent.name if agent else None),
                ticket_status=ticket.status,
            )

        attempt = _next_attempt_number(db, ticket.id)
        started_at = utcnow()
        call = CallbackCall(
            organization_id=ctx.organization_id,
            ticket_id=ticket.id,
            agent_id=ticket.assigned_agent_id,
            recorded_by_user_id=ctx.user.id,
            attempt_number=attempt,
            outcome="in_call",
            processing_status="recording",
            started_at=started_at,
        )
        db.add(call)
        record_first_callback_response(ticket, callback_at=started_at)

        old_status = ticket.status
        ticket.status = TicketStatus.IN_PROGRESS.value
        vm = db.get(Voicemail, ticket.voicemail_id)
        if vm is not None:
            vm.status = TicketStatus.IN_PROGRESS.value

        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            entity_type="ticket",
            entity_id=ticket.id,
            action="callback_started",
            actor=ctx.user.email,
            old_value={"status": old_status},
            new_value={"status": ticket.status, "call_id": call.id, "attempt_number": attempt},
        )
        db.commit()
        db.refresh(call)
        db.refresh(ticket)

        queue_hub: QueueHub = request.app.state.queue_hub
        await queue_hub.broadcast(ctx.organization_id, _ticket_ws_payload(ticket))

        return CallbackStartResponse(
            call=_build_call_response(call, agent_name=agent.name if agent else None),
            ticket_status=ticket.status,
        )

    @router.post(
        "/api/tickets/{ticket_id}/callbacks/{call_id}/finish",
        response_model=CallbackFinishResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Callbacks"],
    )
    async def finish_callback(
        ticket_id: str,
        call_id: str,
        request: Request,
        background_tasks: BackgroundTasks,
        outcome: str = Form(...),
        specialist_note: str = Form(default=""),
        file: UploadFile | None = File(default=None),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
        cfg: Settings = Depends(get_settings),
    ) -> CallbackFinishResponse:
        clean_outcome = (outcome or "").strip().lower()
        if clean_outcome not in _ALLOWED_OUTCOMES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Callback outcome must be 'resolved' or 'follow_up'.",
            )

        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_callback_mutate_access(ctx, ticket)

        call = db.get(CallbackCall, call_id)
        if (
            call is None
            or call.organization_id != ctx.organization_id
            or call.ticket_id != ticket.id
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Callback call not found.")
        if call.outcome != "in_call":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Callback call is already finalized with outcome '{call.outcome}'.",
            )

        clean_note = (specialist_note or "").strip()[:2000]
        now = utcnow()
        has_audio = file is not None and bool((file.filename or "").strip())

        if has_audio and file is not None:
            try:
                raw_bytes = await read_upload_limited(file, limit_bytes=CALLBACK_MAX_BYTES)
                probe = validate_and_probe_audio(
                    raw_bytes,
                    file.filename or f"callback_{call.attempt_number}.wav",
                    ffprobe_bin=cfg.ffprobe_bin,
                    max_bytes=CALLBACK_MAX_BYTES,
                    max_duration_s=CALLBACK_MAX_DURATION_S,
                )
            except IntakeValidationError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.detail) from exc

            enc_path = cfg.svr_storage_dir / "callbacks" / f"{call.id}.{probe.format}.enc"
            crypto: EncryptionService = request.app.state.crypto
            crypto.write_encrypted_file(enc_path, raw_bytes)

            call.file_name = probe.file_name
            call.file_path = str(enc_path)
            call.format = probe.format
            call.size_bytes = probe.size_bytes
            call.duration_seconds = probe.duration_seconds
            call.encrypted = True
            call.processing_status = "queued"
        else:
            call.processing_status = "completed"

        call.outcome = clean_outcome
        call.specialist_note = clean_note
        call.ended_at = now
        record_first_callback_response(ticket, callback_at=call.started_at)

        old_status = ticket.status
        finished_attempts = db.scalar(
            select(func.count(CallbackCall.id)).where(
                CallbackCall.ticket_id == ticket.id,
                CallbackCall.outcome.in_(("resolved", "follow_up")),
            )
        )
        # Include the current call now marked resolved/follow_up
        ticket.callback_attempts_count = max(
            int(finished_attempts or 0) + 1,
            call.attempt_number,
        )
        ticket.last_call_id = call.id
        ticket.status = clean_outcome
        ticket.needs_human_review = False
        ticket.review_reason = None

        vm = db.get(Voicemail, ticket.voicemail_id)
        if vm is not None:
            vm.status = clean_outcome

        if clean_outcome == TicketStatus.RESOLVED.value:
            ticket.resolved_at = now
            release_active_assignment(db, ticket, final_status="completed")

        default_summary = (
            clean_note
            or (
                f"Callback attempt #{call.attempt_number} resolved the subscriber issue."
                if clean_outcome == "resolved"
                else f"Callback attempt #{call.attempt_number} requires follow-up."
            )
        )
        report = CallbackReport(
            organization_id=ctx.organization_id,
            ticket_id=ticket.id,
            call_id=call.id,
            outcome=clean_outcome,
            problem_category=ticket.complaint_category,
            attempt_number=call.attempt_number,
            call_summary=default_summary,
            resolution_summary=(
                clean_note or f"Resolved during callback attempt #{call.attempt_number}."
                if clean_outcome == "resolved"
                else ""
            ),
            next_action=(
                ""
                if clean_outcome == "resolved"
                else (clean_note or "Schedule next specialist callback and review call recording.")
            ),
        )
        db.add(report)

        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            entity_type="ticket",
            entity_id=ticket.id,
            action=f"callback_{clean_outcome}",
            actor=ctx.user.email,
            old_value={"status": old_status},
            new_value={
                "status": ticket.status,
                "call_id": call.id,
                "attempt_number": call.attempt_number,
                "has_audio": has_audio,
            },
        )
        db.commit()
        db.refresh(call)
        db.refresh(report)
        db.refresh(ticket)

        agent = db.get(Agent, ticket.assigned_agent_id) if ticket.assigned_agent_id else None
        queue_hub: QueueHub = request.app.state.queue_hub
        await queue_hub.broadcast(ctx.organization_id, _ticket_ws_payload(ticket))
        await queue_hub.broadcast(
            ctx.organization_id,
            {
                "type": "callback_recorded",
                "organization_id": ctx.organization_id,
                "ticket_id": ticket.id,
                "call_id": call.id,
                "outcome": clean_outcome,
                "attempt_number": call.attempt_number,
                "assigned_agent_id": ticket.assigned_agent_id,
            },
        )

        if has_audio:
            _enqueue_or_run_callback_learning(request.app, background_tasks, call.id)
        elif clean_outcome == TicketStatus.FOLLOW_UP.value:
            _enqueue_or_run_prewarm(request.app, background_tasks, ticket.id, reason="follow_up_retry")

        copilot = getattr(request.app.state, "copilot", None)
        if copilot is not None and clean_outcome == TicketStatus.RESOLVED.value:
            copilot.complete_ticket_session_with_farewell(
                db,
                ticket_id=ticket.id,
                call_id=call.id,
                attempt_number=call.attempt_number,
                on_update=lambda evt: queue_hub.broadcast_threadsafe(ctx.organization_id, evt),
            )

        return CallbackFinishResponse(
            call=_build_call_response(call, agent_name=agent.name if agent else None, report=report),
            report=_build_report_brief(report),  # type: ignore[arg-type]
            ticket_status=ticket.status,
            callback_attempts_count=ticket.callback_attempts_count,
        )

    @router.post(
        "/api/tickets/{ticket_id}/callbacks/{call_id}/cancel",
        response_model=CallbackCallResponse,
        dependencies=[Depends(_require_csrf)],
        tags=["Callbacks"],
    )
    async def cancel_callback(
        ticket_id: str,
        call_id: str,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> CallbackCallResponse:
        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_callback_mutate_access(ctx, ticket)

        call = db.get(CallbackCall, call_id)
        if (
            call is None
            or call.organization_id != ctx.organization_id
            or call.ticket_id != ticket.id
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Callback call not found.")
        if call.outcome != "in_call":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only active in-progress callbacks can be cancelled.",
            )

        call.outcome = "cancelled"
        call.processing_status = "completed"
        call.ended_at = utcnow()

        prior_follow_up = db.scalar(
            select(CallbackCall.id).where(
                CallbackCall.ticket_id == ticket.id,
                CallbackCall.outcome == "follow_up",
            )
        )
        restored_status = (
            TicketStatus.FOLLOW_UP.value if prior_follow_up is not None else TicketStatus.READY.value
        )
        ticket.status = restored_status
        vm = db.get(Voicemail, ticket.voicemail_id)
        if vm is not None:
            vm.status = restored_status

        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            entity_type="ticket",
            entity_id=ticket.id,
            action="callback_cancelled",
            actor=ctx.user.email,
            old_value={"status": TicketStatus.IN_PROGRESS.value, "call_id": call.id},
            new_value={"status": restored_status},
        )
        db.commit()
        db.refresh(call)
        db.refresh(ticket)

        agent = db.get(Agent, ticket.assigned_agent_id) if ticket.assigned_agent_id else None
        queue_hub: QueueHub = request.app.state.queue_hub
        await queue_hub.broadcast(ctx.organization_id, _ticket_ws_payload(ticket))
        return _build_call_response(call, agent_name=agent.name if agent else None)

    @router.get(
        "/api/tickets/{ticket_id}/callbacks",
        response_model=list[CallbackCallResponse],
        tags=["Callbacks"],
    )
    def list_ticket_callbacks(
        ticket_id: str,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> list[CallbackCallResponse]:
        ticket = _get_ticket_in_org(db, ticket_id, ctx.organization_id)
        _assert_ticket_callback_access(ctx, ticket)

        calls = db.scalars(
            select(CallbackCall)
            .where(
                CallbackCall.organization_id == ctx.organization_id,
                CallbackCall.ticket_id == ticket.id,
            )
            .order_by(CallbackCall.attempt_number.desc(), CallbackCall.created_at.desc())
        ).all()
        if not calls:
            return []

        call_ids = [c.id for c in calls]
        reports = {
            r.call_id: r
            for r in db.scalars(
                select(CallbackReport).where(CallbackReport.call_id.in_(call_ids))
            ).all()
        }
        agent_ids = {c.agent_id for c in calls if c.agent_id}
        agents = (
            {a.id: a.name for a in db.scalars(select(Agent).where(Agent.id.in_(agent_ids))).all()}
            if agent_ids
            else {}
        )
        return [
            _build_call_response(
                c,
                agent_name=agents.get(c.agent_id) if c.agent_id else None,
                report=reports.get(c.id),
            )
            for c in calls
        ]

    @router.get("/api/callbacks/{call_id}/audio", tags=["Callbacks"])
    def stream_callback_audio(
        call_id: str,
        request: Request,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> Response:
        call = db.get(CallbackCall, call_id)
        if call is None or call.organization_id != ctx.organization_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Callback call not found.")

        ticket = _get_ticket_in_org(db, call.ticket_id, ctx.organization_id)
        _assert_ticket_callback_access(ctx, ticket)

        if not call.file_path:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No audio recorded for this call.")

        audio_path = Path(call.file_path)
        if not audio_path.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Callback audio file unavailable.")

        crypto: EncryptionService = request.app.state.crypto
        try:
            raw_audio = crypto.read_encrypted_file(audio_path) if call.encrypted else audio_path.read_bytes()
        except InvalidToken as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Callback audio cannot be decrypted with the active encryption key.",
            ) from exc

        fmt = (call.format or "wav").lower()
        media_type = _CALLBACK_MEDIA_TYPES.get(fmt, "application/octet-stream")
        safe_name = (call.file_name or f"callback-{call.id[:8]}.{fmt}").replace('"', "").replace("\r", "").replace("\n", "")
        return Response(
            content=raw_audio,
            media_type=media_type,
            headers={
                "Content-Disposition": f'inline; filename="{safe_name}"',
                "Cache-Control": "no-store",
            },
        )

    def _query_outcome_reports(
        db: Session,
        *,
        ctx: AuthContext,
        outcome: str,
        category: str | None,
        q: str | None,
        limit: int,
        offset: int,
    ) -> CallbackReportListResponse:
        target_statuses = (
            (TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value)
            if outcome == "resolved"
            else (TicketStatus.FOLLOW_UP.value,)
        )

        # Latest report per ticket matching target outcome & ticket status
        latest_subq = (
            select(
                CallbackReport.ticket_id,
                func.max(CallbackReport.attempt_number).label("max_attempt"),
            )
            .where(
                CallbackReport.organization_id == ctx.organization_id,
                CallbackReport.outcome == outcome,
            )
            .group_by(CallbackReport.ticket_id)
            .subquery()
        )

        stmt = (
            select(CallbackReport, Ticket, CallbackCall)
            .join(Ticket, Ticket.id == CallbackReport.ticket_id)
            .join(CallbackCall, CallbackCall.id == CallbackReport.call_id)
            .join(
                latest_subq,
                (CallbackReport.ticket_id == latest_subq.c.ticket_id)
                & (CallbackReport.attempt_number == latest_subq.c.max_attempt),
            )
            .where(
                CallbackReport.organization_id == ctx.organization_id,
                Ticket.status.in_(target_statuses),
            )
        )

        if ctx.role == UserRole.AGENT:
            if not ctx.user.linked_agent_id:
                return CallbackReportListResponse(items=[], total=0, limit=limit, offset=offset)
            stmt = stmt.where(Ticket.assigned_agent_id == ctx.user.linked_agent_id)
        elif ctx.role == UserRole.SUPERVISOR and ctx.user.department_id is not None:
            stmt = stmt.where(Ticket.department_id == ctx.user.department_id)

        if category and category != "all":
            stmt = stmt.where(Ticket.complaint_category == category)

        if q and q.strip():
            needle = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    Ticket.id.ilike(needle),
                    CallbackCall.id.ilike(needle),
                    CallbackReport.call_summary.ilike(needle),
                    CallbackReport.resolution_summary.ilike(needle),
                    CallbackReport.next_action.ilike(needle),
                    Ticket.summary.ilike(needle),
                )
            )

        rows = db.execute(stmt.order_by(CallbackReport.created_at.desc())).all()
        total = len(rows)
        paged = rows[offset : offset + limit]

        agent_ids = {t.assigned_agent_id for _, t, _ in paged if t.assigned_agent_id}
        agent_names = (
            {a.id: a.name for a in db.scalars(select(Agent).where(Agent.id.in_(agent_ids))).all()}
            if agent_ids
            else {}
        )

        items = [
            CallbackReportItem(
                ticket_id=ticket.id,
                call_id=call.id,
                voicemail_id=ticket.voicemail_id,
                ticket_status=ticket.status,
                outcome=report.outcome,
                problem_category=report.problem_category or ticket.complaint_category,
                complaint_urgency=ticket.complaint_urgency,
                customer_state=ticket.customer_state,
                churn_risk=ticket.churn_risk,
                queue_priority=ticket.queue_priority,
                priority_score=ticket.priority_score,
                attempt_number=report.attempt_number,
                assigned_agent_id=ticket.assigned_agent_id,
                assigned_agent_name=agent_names.get(ticket.assigned_agent_id) if ticket.assigned_agent_id else None,
                call_summary=report.call_summary,
                resolution_summary=report.resolution_summary,
                next_action=report.next_action,
                full_transcript=call.full_transcript,
                specialist_note=call.specialist_note,
                audio_url=f"/api/callbacks/{call.id}/audio" if call.file_path else None,
                voicemail_summary=ticket.summary,
                learned_memory_id=report.learned_memory_id,
                resolved_at=ticket.resolved_at,
                created_at=report.created_at,
            )
            for report, ticket, call in paged
        ]
        return CallbackReportListResponse(items=items, total=total, limit=limit, offset=offset)

    @router.get(
        "/api/reports/resolved",
        response_model=CallbackReportListResponse,
        tags=["Callbacks"],
    )
    def list_resolved_reports(
        category: str | None = Query(default=None),
        q: str | None = Query(default=None),
        limit: int = Query(default=25, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> CallbackReportListResponse:
        return _query_outcome_reports(
            db,
            ctx=ctx,
            outcome="resolved",
            category=category,
            q=q,
            limit=limit,
            offset=offset,
        )

    @router.get(
        "/api/reports/follow-up",
        response_model=CallbackReportListResponse,
        tags=["Callbacks"],
    )
    def list_follow_up_reports(
        category: str | None = Query(default=None),
        q: str | None = Query(default=None),
        limit: int = Query(default=25, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> CallbackReportListResponse:
        return _query_outcome_reports(
            db,
            ctx=ctx,
            outcome="follow_up",
            category=category,
            q=q,
            limit=limit,
            offset=offset,
        )

    @router.get(
        "/api/assistant/knowledge",
        response_model=SolutionMemoryListResponse,
        tags=["Assistant"],
    )
    def list_solution_knowledge(
        memory_type: str | None = Query(default=None),
        category: str | None = Query(default=None),
        q: str | None = Query(default=None),
        limit: int = Query(default=30, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> SolutionMemoryListResponse:
        stmt = select(AgentSolutionMemory).where(
            AgentSolutionMemory.organization_id == ctx.organization_id,
            AgentSolutionMemory.active.is_(True),
        )
        if memory_type and memory_type != "all":
            stmt = stmt.where(AgentSolutionMemory.memory_type == memory_type)
        if category and category != "all":
            stmt = stmt.where(AgentSolutionMemory.complaint_category == category)
        if q and q.strip():
            needle = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    AgentSolutionMemory.problem_signature.ilike(needle),
                    AgentSolutionMemory.root_cause.ilike(needle),
                    AgentSolutionMemory.failure_reason.ilike(needle),
                    AgentSolutionMemory.what_to_avoid.ilike(needle),
                )
            )
        rows = db.scalars(
            stmt.order_by(
                AgentSolutionMemory.support_count.desc(),
                AgentSolutionMemory.updated_at.desc(),
            )
        ).all()
        total = len(rows)
        paged = rows[offset : offset + limit]
        return SolutionMemoryListResponse(
            items=[
                SolutionMemoryItem(
                    id=r.id,
                    organization_id=r.organization_id,
                    memory_type=r.memory_type,
                    complaint_category=r.complaint_category,
                    source_ticket_id=r.source_ticket_id,
                    source_call_id=r.source_call_id,
                    linked_call_ids=list(r.linked_call_ids_json or [r.source_call_id]),
                    problem_signature=r.problem_signature,
                    root_cause=r.root_cause,
                    winning_intro=r.winning_intro,
                    diagnostic_questions=list(r.diagnostic_questions_json or []),
                    resolution_steps=list(r.resolution_steps_json or []),
                    verification_check=r.verification_check,
                    failed_steps=list(r.failed_steps_json or []),
                    failure_reason=r.failure_reason,
                    what_to_avoid=r.what_to_avoid,
                    recommended_next_step=r.recommended_next_step,
                    support_count=r.support_count,
                    success_count=r.success_count,
                    attempts_to_resolve_avg=r.attempts_to_resolve_avg,
                    confidence_score=r.confidence_score,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                )
                for r in paged
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    return router
