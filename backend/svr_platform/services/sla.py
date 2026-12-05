"""Priority-driven SLA callback countdown, overdue delay tracking, and response time engine."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from ..models import Ticket


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_sla_target_minutes(
    priority_score: int | None,
    complaint_urgency: str | None = None,
) -> int:
    """Map ticket urgency/priority score (1..6) to callback SLA target window in minutes.

    - Score 6 (Urgent / critical combination): 15 min
    - Score 5 (High): 30 min
    - Score 3-4 (Normal): 60 min
    - Score 1-2 (Low): 120 min
    """
    if priority_score is not None:
        score = int(priority_score)
        if score >= 6:
            return 15
        if score == 5:
            return 30
        if score >= 3:
            return 60
        return 120

    urg = (complaint_urgency or "").strip().lower()
    if urg == "high":
        return 30
    if urg == "medium":
        return 60
    return 120


def start_ticket_sla(
    ticket: Ticket,
    *,
    started_at: datetime | None = None,
    force_reset: bool = False,
) -> None:
    """Initialize or refresh SLA target window and deadline when a ticket is assigned."""
    target_min = resolve_sla_target_minutes(ticket.priority_score, ticket.complaint_urgency)
    ticket.sla_target_minutes = target_min

    if force_reset or ticket.sla_started_at is None:
        start_dt = _as_utc(started_at) or _utcnow()
        ticket.sla_started_at = start_dt
    else:
        start_dt = _as_utc(ticket.sla_started_at) or _utcnow()

    if force_reset or ticket.sla_due_at is None:
        ticket.sla_due_at = start_dt + timedelta(minutes=target_min)


def record_first_callback_response(
    ticket: Ticket,
    *,
    callback_at: datetime | None = None,
) -> None:
    """Freeze first callback response timestamp, response duration, and overdue delay if late."""
    if ticket.first_callback_at is not None:
        return

    cb_dt = _as_utc(callback_at) or _utcnow()
    ticket.first_callback_at = cb_dt

    anchor_start = _as_utc(ticket.sla_started_at) or _as_utc(ticket.created_at) or cb_dt
    ticket.response_time_seconds = max(0, int((cb_dt - anchor_start).total_seconds()))

    if ticket.sla_target_minutes is None:
        ticket.sla_target_minutes = resolve_sla_target_minutes(
            ticket.priority_score, ticket.complaint_urgency
        )
    due_dt = _as_utc(ticket.sla_due_at)
    if due_dt is None:
        due_dt = anchor_start + timedelta(minutes=ticket.sla_target_minutes)
        ticket.sla_due_at = due_dt
        if ticket.sla_started_at is None:
            ticket.sla_started_at = anchor_start

    ticket.sla_delay_seconds = max(0, int((cb_dt - due_dt).total_seconds()))


def compute_live_sla_snapshot(
    ticket: Ticket,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute live SLA countdown (`remaining_seconds`, negative once overdue) for API/UI."""
    now_dt = _as_utc(now) or _utcnow()
    due_dt = _as_utc(ticket.sla_due_at)
    started_dt = _as_utc(ticket.sla_started_at)

    if due_dt is None:
        return {
            "sla_target_minutes": ticket.sla_target_minutes,
            "sla_started_at": started_dt,
            "sla_due_at": None,
            "first_callback_at": _as_utc(ticket.first_callback_at),
            "response_time_seconds": ticket.response_time_seconds,
            "sla_delay_seconds": ticket.sla_delay_seconds,
            "sla_remaining_seconds": None,
            "sla_is_overdue": False,
            "sla_state": "unscheduled",
        }

    if ticket.first_callback_at is not None or ticket.status in ("resolved", "closed"):
        ref_dt = _as_utc(ticket.first_callback_at) or _as_utc(ticket.resolved_at) or now_dt
        remaining = int((due_dt - ref_dt).total_seconds())
        is_overdue = remaining < 0
        sla_state = "breached" if is_overdue else "met"
    else:
        remaining = int((due_dt - now_dt).total_seconds())
        is_overdue = remaining < 0
        if is_overdue:
            sla_state = "overdue"
        elif remaining <= 300:
            sla_state = "warning"
        else:
            sla_state = "on_track"

    return {
        "sla_target_minutes": ticket.sla_target_minutes,
        "sla_started_at": started_dt,
        "sla_due_at": due_dt,
        "first_callback_at": _as_utc(ticket.first_callback_at),
        "response_time_seconds": ticket.response_time_seconds,
        "sla_delay_seconds": ticket.sla_delay_seconds,
        "sla_remaining_seconds": remaining,
        "sla_is_overdue": is_overdue,
        "sla_state": sla_state,
    }
