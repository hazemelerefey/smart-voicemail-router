"""Workforce analytics, department KPI aggregation, and employee performance rating engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Agent, Department, Ticket, User
from .sla import compute_live_sla_snapshot


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _score_to_grade(score: float | None) -> str:
    if score is None:
        return "N/A"
    if score >= 90.0:
        return "A+"
    if score >= 80.0:
        return "A"
    if score >= 70.0:
        return "B"
    if score >= 60.0:
        return "C"
    return "D"


def compute_employee_performance(
    db: Session,
    *,
    organization_id: str,
    agent: Agent,
    now: datetime | None = None,
    prefetched_tickets: list[Ticket] | None = None,
) -> dict[str, Any]:
    """Compute live daily KPIs, SLA adherence, FCR, and composite 0-100 rating for one employee."""
    now_dt = _as_utc(now) or _utcnow()
    day_start = now_dt.replace(hour=0, minute=0, second=0, microsecond=0)

    if prefetched_tickets is not None:
        tickets = [t for t in prefetched_tickets if t.assigned_agent_id == agent.id]
    else:
        tickets = list(
            db.scalars(
                select(Ticket)
                .where(
                    Ticket.organization_id == organization_id,
                    Ticket.assigned_agent_id == agent.id,
                )
                .order_by(Ticket.created_at.desc())
            ).all()
        )

    assigned_total = len(tickets)
    assigned_today = 0
    resolved_today = 0
    resolved_tickets: list[Ticket] = []
    open_tickets: list[Ticket] = []
    follow_up_count = 0
    response_times: list[int] = []
    positive_delays: list[int] = []
    sla_tracked_count = 0
    overdue_count = 0
    overdue_open_count = 0
    sla_breakdown: list[dict[str, Any]] = []

    for tk in tickets:
        created_dt = _as_utc(tk.created_at)
        if created_dt is not None and created_dt >= day_start:
            assigned_today += 1

        is_resolved = tk.status in ("resolved", "closed")
        if is_resolved:
            resolved_tickets.append(tk)
            res_dt = _as_utc(tk.resolved_at or tk.updated_at)
            if res_dt is not None and res_dt >= day_start:
                resolved_today += 1
        elif tk.status in ("ready", "in_progress", "follow_up", "unassigned"):
            open_tickets.append(tk)
            if tk.status == "follow_up":
                follow_up_count += 1

        if tk.response_time_seconds is not None:
            response_times.append(int(tk.response_time_seconds))

        snap = compute_live_sla_snapshot(tk, now=now_dt)
        if snap["sla_state"] != "unscheduled":
            sla_tracked_count += 1
            if snap["sla_is_overdue"]:
                overdue_count += 1
                if not is_resolved:
                    overdue_open_count += 1
                rem = snap["sla_remaining_seconds"]
                if rem is not None and rem < 0:
                    positive_delays.append(abs(int(rem)))
                elif tk.sla_delay_seconds is not None and tk.sla_delay_seconds > 0:
                    positive_delays.append(int(tk.sla_delay_seconds))
            elif tk.sla_delay_seconds is not None and tk.sla_delay_seconds > 0:
                positive_delays.append(int(tk.sla_delay_seconds))

        if not is_resolved or snap["sla_is_overdue"]:
            sla_breakdown.append(
                {
                    "ticket_id": tk.id,
                    "status": tk.status,
                    "complaint_category": tk.complaint_category,
                    "queue_priority": tk.queue_priority,
                    "priority_score": tk.priority_score,
                    "callback_attempts_count": int(tk.callback_attempts_count or 0),
                    "sla_target_minutes": snap["sla_target_minutes"],
                    "sla_remaining_seconds": snap["sla_remaining_seconds"],
                    "sla_is_overdue": snap["sla_is_overdue"],
                    "sla_state": snap["sla_state"],
                    "response_time_seconds": tk.response_time_seconds,
                    "created_at": created_dt.isoformat() if created_dt else None,
                }
            )

    sla_breakdown.sort(
        key=lambda item: (
            0 if item["sla_is_overdue"] else 1,
            item["sla_remaining_seconds"] if item["sla_remaining_seconds"] is not None else 999999,
        )
    )

    resolved_total = len(resolved_tickets)
    open_unresolved = len(open_tickets)

    attempts_list = [max(1, int(t.callback_attempts_count or 1)) for t in resolved_tickets]
    avg_attempts_to_resolve = (
        round(sum(attempts_list) / len(attempts_list), 2) if attempts_list else None
    )
    fcr_hits = sum(1 for a in attempts_list if a == 1)
    fcr_rate = round(fcr_hits / len(attempts_list), 4) if attempts_list else None

    avg_response_seconds = (
        round(sum(response_times) / len(response_times)) if response_times else None
    )
    avg_delay_seconds = (
        round(sum(positive_delays) / len(positive_delays)) if positive_delays else 0
    )

    delay_rate = (
        round(overdue_count / sla_tracked_count, 4) if sla_tracked_count > 0 else 0.0
    )
    sla_compliance_rate = (
        round(max(0.0, 1.0 - delay_rate), 4) if sla_tracked_count > 0 else 1.0
    )

    performance_score: float | None = None
    if assigned_total > 0:
        resolution_ratio = resolved_total / assigned_total
        fcr_component = fcr_rate if fcr_rate is not None else 0.70
        raw_score = (
            sla_compliance_rate * 45.0
            + resolution_ratio * 25.0
            + fcr_component * 20.0
            + max(0.0, 1.0 - delay_rate) * 10.0
        )
        performance_score = round(min(100.0, max(0.0, raw_score)), 1)

    return {
        "agent_id": agent.id,
        "employee_code": agent.employee_code,
        "name": agent.name,
        "email": agent.email,
        "job_title": agent.job_title,
        "department_id": agent.department_id,
        "shift": agent.shift,
        "experience_level": agent.experience_level,
        "tech_skills": list(agent.tech_skills or []),
        "soft_skills": list(agent.soft_skills or []),
        "languages": list(agent.languages or ["ar"]),
        "available": bool(agent.available),
        "active": bool(agent.active),
        "current_load": int(agent.current_load),
        "capacity": int(agent.capacity),
        "assigned_today": assigned_today,
        "assigned_total": assigned_total,
        "resolved_today": resolved_today,
        "resolved_total": resolved_total,
        "open_unresolved": open_unresolved,
        "follow_up_count": follow_up_count,
        "avg_attempts_to_resolve": avg_attempts_to_resolve,
        "fcr_rate": fcr_rate,
        "avg_response_seconds": avg_response_seconds,
        "overdue_tickets_count": overdue_count,
        "overdue_open_count": overdue_open_count,
        "avg_delay_seconds": avg_delay_seconds,
        "sla_compliance_rate": sla_compliance_rate,
        "delay_rate": delay_rate,
        "performance_score": performance_score,
        "rating_grade": _score_to_grade(performance_score),
        "ticket_sla_breakdown": sla_breakdown[:10],
    }


def compute_department_summary(
    db: Session,
    *,
    organization_id: str,
    department: Department,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Aggregate department-level KPIs and per-employee performance scorecards."""
    now_dt = _as_utc(now) or _utcnow()
    day_start = now_dt.replace(hour=0, minute=0, second=0, microsecond=0)

    employees = list(
        db.scalars(
            select(Agent)
            .where(
                Agent.organization_id == organization_id,
                Agent.department_id == department.id,
            )
            .order_by(Agent.seed_order.asc(), Agent.created_at.asc())
        ).all()
    )
    dept_tickets = list(
        db.scalars(
            select(Ticket).where(
                Ticket.organization_id == organization_id,
                Ticket.department_id == department.id,
            )
        ).all()
    )

    emp_scorecards = [
        compute_employee_performance(
            db,
            organization_id=organization_id,
            agent=emp,
            now=now_dt,
            prefetched_tickets=dept_tickets,
        )
        for emp in employees
    ]

    open_tickets = 0
    urgent_open = 0
    overdue_count = 0
    assigned_today = 0
    resolved_today = 0
    follow_up_count = 0
    response_times: list[int] = []
    sla_tracked = 0
    sla_overdue_total = 0

    for tk in dept_tickets:
        created_dt = _as_utc(tk.created_at)
        if created_dt is not None and created_dt >= day_start:
            assigned_today += 1

        is_resolved = tk.status in ("resolved", "closed")
        if is_resolved:
            res_dt = _as_utc(tk.resolved_at or tk.updated_at)
            if res_dt is not None and res_dt >= day_start:
                resolved_today += 1
        elif tk.status in ("ready", "in_progress", "follow_up", "unassigned"):
            open_tickets += 1
            if tk.priority_score is not None and tk.priority_score >= 5:
                urgent_open += 1
            if tk.status == "follow_up":
                follow_up_count += 1

        if tk.response_time_seconds is not None:
            response_times.append(int(tk.response_time_seconds))

        snap = compute_live_sla_snapshot(tk, now=now_dt)
        if snap["sla_state"] != "unscheduled":
            sla_tracked += 1
            if snap["sla_is_overdue"]:
                sla_overdue_total += 1
                if not is_resolved:
                    overdue_count += 1

    scored_emps = [e["performance_score"] for e in emp_scorecards if e["performance_score"] is not None]
    avg_perf = round(sum(scored_emps) / len(scored_emps), 1) if scored_emps else None
    delay_rate = round(sla_overdue_total / sla_tracked, 4) if sla_tracked > 0 else 0.0
    sla_compliance_rate = round(max(0.0, 1.0 - delay_rate), 4) if sla_tracked > 0 else 1.0

    supervisor_row = db.scalar(
        select(User).where(
            User.organization_id == organization_id,
            User.role == "supervisor",
            User.department_id == department.id,
            User.active.is_(True),
        )
    )
    dept_perf_int = int(round(avg_perf)) if avg_perf is not None else int(round(sla_compliance_rate * 100))

    return {
        "department_id": department.id,
        "slug": department.slug,
        "name_en": department.name_en,
        "name_ar": department.name_ar,
        "description": department.description,
        "is_technical": bool(department.is_technical),
        "categories": list(department.categories_json or []),
        "supervisor_name": supervisor_row.full_name if supervisor_row else None,
        "supervisor_email": supervisor_row.email if supervisor_row else None,
        "employee_count": len(emp_scorecards),
        "active_employee_count": sum(1 for e in emp_scorecards if e["active"]),
        "total_tickets": len(dept_tickets),
        "open_tickets": open_tickets,
        "urgent_open": urgent_open,
        "overdue_count": overdue_count,
        "assigned_today": assigned_today,
        "resolved_today": resolved_today,
        "follow_up_count": follow_up_count,
        "avg_response_seconds": round(sum(response_times) / len(response_times)) if response_times else None,
        "sla_compliance_rate": sla_compliance_rate,
        "delay_rate": delay_rate,
        "avg_performance_score": avg_perf,
        "performance_score": max(0, min(100, dept_perf_int)),
        "employees": emp_scorecards,
    }


def compute_organization_workforce_overview(
    db: Session,
    *,
    organization_id: str,
    department_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute organization-wide or department-scoped workforce KPIs, ratings, and risk rankings."""
    now_dt = _as_utc(now) or _utcnow()
    stmt = (
        select(Department)
        .where(
            Department.organization_id == organization_id,
            Department.active.is_(True),
        )
        .order_by(Department.slug.asc())
    )
    if department_id is not None:
        stmt = stmt.where(Department.id == department_id)
    depts = list(db.scalars(stmt).all())

    dept_summaries = [
        compute_department_summary(
            db,
            organization_id=organization_id,
            department=d,
            now=now_dt,
        )
        for d in depts
    ]

    all_employees: list[dict[str, Any]] = []
    for ds in dept_summaries:
        for emp in ds["employees"]:
            all_employees.append(
                {
                    **emp,
                    "department_slug": ds["slug"],
                    "department_name_en": ds["name_en"],
                }
            )

    scored = [e for e in all_employees if e["performance_score"] is not None]
    top_performers = sorted(
        scored,
        key=lambda e: (-float(e["performance_score"]), -int(e["resolved_total"])),
    )[:5]
    needs_attention = [
        e
        for e in all_employees
        if e["overdue_open_count"] > 0 or (e["delay_rate"] > 0.25 and e["assigned_total"] > 0)
    ]
    needs_attention.sort(
        key=lambda e: (-int(e["overdue_open_count"]), -float(e["delay_rate"]))
    )

    return {
        "scope": "department" if department_id is not None else "organization",
        "generated_at": now_dt.isoformat(),
        "department_count": len(dept_summaries),
        "employee_count": len(all_employees),
        "total_open_tickets": sum(d["open_tickets"] for d in dept_summaries),
        "total_overdue_open": sum(d["overdue_count"] for d in dept_summaries),
        "total_assigned_today": sum(d["assigned_today"] for d in dept_summaries),
        "total_resolved_today": sum(d["resolved_today"] for d in dept_summaries),
        "departments": dept_summaries,
        "employees": all_employees,
        "top_performers": top_performers,
        "needs_attention": needs_attention,
    }
