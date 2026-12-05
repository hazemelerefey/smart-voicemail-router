"""Strict read-only E2E tools allowing the AI Copilot to inspect tickets, callbacks, calls, and vector lessons."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (
    Agent,
    AgentSolutionMemory,
    Assignment,
    AuditEvent,
    CallbackCall,
    CallbackReport,
    Department,
    Ticket,
    Voicemail,
)
from .sla import compute_live_sla_snapshot
from .solution_memory import SolutionMemoryService
from .workforce_metrics import compute_employee_performance, compute_organization_workforce_overview


class AgentReadOnlyTools:
    """Read-only inspection toolkit linking Ticket <-> Voicemail <-> CallbackCall <-> Report <-> Learned Memory."""

    @staticmethod
    def _iso(dt: Any) -> str | None:
        return dt.isoformat() if dt is not None else None

    def trace_ticket_e2e(
        self,
        db: Session,
        *,
        organization_id: str,
        ticket_id: str,
        viewer_agent_id: str | None = None,
        viewer_department_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Trace a ticket end-to-end from voicemail intake through routing, callback attempts, and learned memory."""
        ticket = db.scalar(
            select(Ticket).where(
                Ticket.id == ticket_id,
                Ticket.organization_id == organization_id,
            )
        )
        if ticket is None:
            return None
        if viewer_agent_id is not None and ticket.assigned_agent_id != viewer_agent_id:
            return None
        if viewer_department_id is not None and ticket.department_id != viewer_department_id:
            return None

        voicemail = db.get(Voicemail, ticket.voicemail_id)
        assigned_agent = db.get(Agent, ticket.assigned_agent_id) if ticket.assigned_agent_id else None

        assignments = list(
            db.scalars(
                select(Assignment)
                .where(Assignment.ticket_id == ticket.id, Assignment.organization_id == organization_id)
                .order_by(Assignment.assigned_at.asc())
            ).all()
        )
        agent_ids = {a.agent_id for a in assignments if a.agent_id}
        agent_names: dict[str, str] = {}
        if agent_ids:
            for ag in db.scalars(select(Agent).where(Agent.id.in_(agent_ids))).all():
                agent_names[ag.id] = ag.name

        calls = list(
            db.scalars(
                select(CallbackCall)
                .where(CallbackCall.ticket_id == ticket.id, CallbackCall.organization_id == organization_id)
                .order_by(CallbackCall.attempt_number.asc(), CallbackCall.created_at.asc())
            ).all()
        )
        call_ids = [c.id for c in calls]

        reports_by_call: dict[str, CallbackReport] = {}
        for rep in db.scalars(
            select(CallbackReport).where(
                CallbackReport.ticket_id == ticket.id,
                CallbackReport.organization_id == organization_id,
            )
        ).all():
            reports_by_call[rep.call_id] = rep

        learned_rows = list(
            db.scalars(
                select(AgentSolutionMemory).where(
                    AgentSolutionMemory.organization_id == organization_id,
                    AgentSolutionMemory.source_ticket_id == ticket.id,
                )
            ).all()
        )
        learned_by_call = {row.source_call_id: row for row in learned_rows}

        audits = list(
            db.scalars(
                select(AuditEvent)
                .where(
                    AuditEvent.organization_id == organization_id,
                    AuditEvent.entity_type == "ticket",
                    AuditEvent.entity_id == ticket.id,
                )
                .order_by(AuditEvent.created_at.asc())
            ).all()
        )

        timeline: list[dict[str, Any]] = []
        if voicemail is not None:
            timeline.append(
                {
                    "stage": "voicemail_received",
                    "timestamp": self._iso(voicemail.created_at),
                    "detail": (
                        f"Voicemail {voicemail.id[:8]} ({voicemail.format}, "
                        f"{round(float(voicemail.duration_seconds or 0.0), 1)}s) encrypted={voicemail.encrypted}"
                    ),
                    "entity_id": voicemail.id,
                }
            )
        timeline.append(
            {
                "stage": "triage_and_classification",
                "timestamp": self._iso(ticket.created_at),
                "detail": (
                    f"category={ticket.complaint_category or 'other'}, urgency={ticket.complaint_urgency or 'medium'}, "
                    f"state={ticket.customer_state or 'calm'}, confidence={round(float(ticket.confidence or 0.0), 2)}"
                ),
                "entity_id": ticket.id,
            }
        )
        for assign in assignments:
            timeline.append(
                {
                    "stage": "routing_assignment",
                    "timestamp": self._iso(assign.assigned_at),
                    "detail": (
                        f"Assigned to {agent_names.get(assign.agent_id, assign.agent_id[:8])} "
                        f"({assign.status}): {assign.route_reason}"
                    ),
                    "entity_id": assign.id,
                }
            )

        serialized_calls: list[dict[str, Any]] = []
        for c in calls:
            rep = reports_by_call.get(c.id)
            mem_row = learned_by_call.get(c.id)
            turns = list(c.diarized_segments_json or [])
            serialized_calls.append(
                {
                    "call_id": c.id,
                    "attempt_number": c.attempt_number,
                    "outcome": c.outcome,
                    "processing_status": c.processing_status,
                    "duration_seconds": round(float(c.duration_seconds or 0.0), 2),
                    "speaker_turns_count": len(turns),
                    "specialist_note": c.specialist_note,
                    "full_transcript": c.full_transcript,
                    "report_summary": rep.call_summary if rep else "",
                    "resolution_summary": rep.resolution_summary if rep else "",
                    "next_action": rep.next_action if rep else "",
                    "learned_memory_id": rep.learned_memory_id if rep else (mem_row.id if mem_row else None),
                    "learned_memory_type": mem_row.memory_type if mem_row else None,
                    "started_at": self._iso(c.started_at),
                    "ended_at": self._iso(c.ended_at),
                }
            )
            timeline.append(
                {
                    "stage": f"callback_attempt_{c.attempt_number}",
                    "timestamp": self._iso(c.ended_at or c.created_at),
                    "detail": (
                        f"Call {c.id[:8]} outcome={c.outcome}, processing={c.processing_status}, "
                        f"turns={len(turns)}, learned={mem_row.memory_type if mem_row else 'none'}"
                    ),
                    "entity_id": c.id,
                }
            )

        if ticket.resolved_at is not None:
            timeline.append(
                {
                    "stage": "ticket_resolved",
                    "timestamp": self._iso(ticket.resolved_at),
                    "detail": f"Resolved after {ticket.callback_attempts_count} callback(s).",
                    "entity_id": ticket.last_call_id or ticket.id,
                }
            )

        return {
            "ticket_id": ticket.id,
            "voicemail_id": ticket.voicemail_id,
            "status": ticket.status,
            "complaint_category": ticket.complaint_category,
            "complaint_urgency": ticket.complaint_urgency,
            "customer_state": ticket.customer_state,
            "churn_risk": ticket.churn_risk,
            "confidence": round(float(ticket.confidence or 0.0), 4),
            "summary": ticket.summary,
            "customer_request": ticket.customer_request,
            "transcript": ticket.transcript,
            "route_reason": ticket.route_reason,
            "assigned_agent_id": ticket.assigned_agent_id,
            "assigned_agent_name": assigned_agent.name if assigned_agent else None,
            "department_id": ticket.department_id,
            **{
                k: (self._iso(v) if hasattr(v, "isoformat") else v)
                for k, v in compute_live_sla_snapshot(ticket).items()
            },
            "callback_attempts_count": ticket.callback_attempts_count,
            "last_call_id": ticket.last_call_id,
            "resolved_at": self._iso(ticket.resolved_at),
            "created_at": self._iso(ticket.created_at),
            "updated_at": self._iso(ticket.updated_at),
            "voicemail": (
                {
                    "id": voicemail.id,
                    "file_name": voicemail.file_name,
                    "format": voicemail.format,
                    "duration_seconds": round(float(voicemail.duration_seconds or 0.0), 2),
                    "encrypted": voicemail.encrypted,
                    "created_at": self._iso(voicemail.created_at),
                }
                if voicemail is not None
                else None
            ),
            "callback_calls": serialized_calls,
            "learned_memories": [
                {
                    "id": m.id,
                    "source_call_id": m.source_call_id,
                    "memory_type": m.memory_type,
                    "complaint_category": m.complaint_category,
                    "problem_signature": m.problem_signature,
                    "root_cause": m.root_cause,
                    "winning_intro": m.winning_intro,
                    "diagnostic_questions": list(m.diagnostic_questions_json or []),
                    "resolution_steps": list(m.resolution_steps_json or []),
                    "failed_steps": list(m.failed_steps_json or []),
                    "failure_reason": m.failure_reason,
                    "what_to_avoid": m.what_to_avoid,
                    "recommended_next_step": m.recommended_next_step,
                    "support_count": m.support_count,
                    "success_count": m.success_count,
                }
                for m in learned_rows
            ],
            "audit_events": [
                {
                    "id": ev.id,
                    "action": ev.action,
                    "actor": ev.actor,
                    "old_value": ev.old_value,
                    "new_value": ev.new_value,
                    "created_at": self._iso(ev.created_at),
                }
                for ev in audits[-15:]
            ],
            "timeline": timeline,
            "linked_call_ids": call_ids,
        }

    def get_callback_call_details(
        self,
        db: Session,
        *,
        organization_id: str,
        call_id: str,
        viewer_agent_id: str | None = None,
        viewer_department_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Inspect a specific recorded callback call, its report, speaker turns, and learned memory."""
        call = db.scalar(
            select(CallbackCall).where(
                CallbackCall.id == call_id,
                CallbackCall.organization_id == organization_id,
            )
        )
        if call is None:
            return None
        ticket = db.get(Ticket, call.ticket_id)
        if ticket is None:
            return None
        if viewer_agent_id is not None and ticket.assigned_agent_id != viewer_agent_id:
            return None
        if viewer_department_id is not None and ticket.department_id != viewer_department_id:
            return None

        report = db.scalar(
            select(CallbackReport).where(
                CallbackReport.call_id == call.id,
                CallbackReport.organization_id == organization_id,
            )
        )
        learned = db.scalars(
            select(AgentSolutionMemory).where(
                AgentSolutionMemory.organization_id == organization_id,
                AgentSolutionMemory.source_call_id == call.id,
            )
        ).all()

        return {
            "call_id": call.id,
            "ticket_id": call.ticket_id,
            "attempt_number": call.attempt_number,
            "outcome": call.outcome,
            "processing_status": call.processing_status,
            "duration_seconds": round(float(call.duration_seconds or 0.0), 2),
            "specialist_note": call.specialist_note,
            "full_transcript": call.full_transcript,
            "diarized_segments": list(call.diarized_segments_json or []),
            "ticket_summary": ticket.summary,
            "ticket_status": ticket.status,
            "complaint_category": ticket.complaint_category,
            "report": (
                {
                    "id": report.id,
                    "call_summary": report.call_summary,
                    "resolution_summary": report.resolution_summary,
                    "next_action": report.next_action,
                    "learned_memory_id": report.learned_memory_id,
                }
                if report is not None
                else None
            ),
            "learned_memories": [
                {
                    "id": m.id,
                    "memory_type": m.memory_type,
                    "problem_signature": m.problem_signature,
                    "resolution_steps": list(m.resolution_steps_json or []),
                    "what_to_avoid": m.what_to_avoid,
                }
                for m in learned
            ],
        }

    def search_solution_knowledge(
        self,
        db: Session,
        *,
        organization_id: str,
        solution_memory: SolutionMemoryService,
        query_text: str,
        category: str | None = None,
        top_playbooks: int = 3,
        top_antipatterns: int = 2,
    ) -> dict[str, Any]:
        """Search org-wide learned solved playbooks and failure anti-patterns (read-only)."""
        res = solution_memory.search(
            db,
            organization_id,
            query_text,
            category=category,
            top_playbooks=top_playbooks,
            top_antipatterns=top_antipatterns,
        )
        return {
            "playbooks": [hit.to_brief_dict() for hit in res.playbooks],
            "antipatterns": [hit.to_brief_dict() for hit in res.antipatterns],
        }

    def get_workload_pulse(
        self,
        db: Session,
        *,
        organization_id: str,
        agent_id: str | None = None,
        department_id: str | None = None,
    ) -> dict[str, Any]:
        """Return live operational workload counts (scoped to agent_id or department_id when provided)."""
        ticket_filter = [Ticket.organization_id == organization_id]
        if agent_id is not None:
            ticket_filter.append(Ticket.assigned_agent_id == agent_id)
        elif department_id is not None:
            ticket_filter.append(Ticket.department_id == department_id)

        status_rows = db.execute(
            select(Ticket.status, func.count(Ticket.id)).where(*ticket_filter).group_by(Ticket.status)
        ).all()
        by_status = {str(status): int(cnt) for status, cnt in status_rows}

        urgent_open = int(
            db.scalar(
                select(func.count(Ticket.id)).where(
                    *ticket_filter,
                    Ticket.complaint_urgency.in_(["critical", "high"]),
                    Ticket.status.in_(["ready", "in_progress", "follow_up", "unassigned"]),
                )
            )
            or 0
        )
        needs_review = int(
            db.scalar(
                select(func.count(Ticket.id)).where(
                    *ticket_filter,
                    Ticket.needs_human_review.is_(True),
                    Ticket.status.notin_(["resolved", "closed"]),
                )
            )
            or 0
        )
        playbooks_count = int(
            db.scalar(
                select(func.count(AgentSolutionMemory.id)).where(
                    AgentSolutionMemory.organization_id == organization_id,
                    AgentSolutionMemory.memory_type == "solved_playbook",
                    AgentSolutionMemory.active.is_(True),
                )
            )
            or 0
        )
        antipatterns_count = int(
            db.scalar(
                select(func.count(AgentSolutionMemory.id)).where(
                    AgentSolutionMemory.organization_id == organization_id,
                    AgentSolutionMemory.memory_type == "failure_antipattern",
                    AgentSolutionMemory.active.is_(True),
                )
            )
            or 0
        )

        top_agents: list[dict[str, Any]] = []
        assigned_open_tickets: list[dict[str, Any]] = []
        if agent_id is not None:
            open_rows = db.scalars(
                select(Ticket)
                .where(
                    *ticket_filter,
                    Ticket.status.in_(["ready", "in_progress", "follow_up"]),
                )
                .order_by(Ticket.priority_score.desc(), Ticket.created_at.asc())
                .limit(6)
            ).all()
            for tk in open_rows:
                snap = compute_live_sla_snapshot(tk)
                assigned_open_tickets.append(
                    {
                        "ticket_ref": f"#{tk.id[:4].upper()}",
                        "ticket_id": tk.id,
                        "status": tk.status,
                        "category": tk.complaint_category,
                        "priority_score": tk.priority_score,
                        "queue_priority": tk.queue_priority,
                        "sla_is_overdue": snap.get("sla_is_overdue"),
                        "sla_remaining_seconds": snap.get("sla_remaining_seconds"),
                        "summary": (tk.summary or tk.customer_request or "")[:140],
                    }
                )
        elif agent_id is None:
            ag_stmt = select(Agent).where(Agent.organization_id == organization_id, Agent.active.is_(True))
            if department_id is not None:
                ag_stmt = ag_stmt.where(Agent.department_id == department_id)
            for ag in db.scalars(ag_stmt.order_by(Agent.current_load.desc())).all():
                top_agents.append(
                    {
                        "id": ag.id,
                        "employee_code": ag.employee_code,
                        "name": ag.name,
                        "department_id": ag.department_id,
                        "current_load": ag.current_load,
                        "capacity": ag.capacity,
                        "available": ag.available,
                    }
                )

        scope_val = "agent" if agent_id is not None else ("department" if department_id is not None else "organization")
        return {
            "scope": scope_val,
            "by_status": by_status,
            "open_urgent_count": urgent_open,
            "needs_human_review_count": needs_review,
            "follow_up_count": int(by_status.get("follow_up", 0)),
            "resolved_count": int(by_status.get("resolved", 0)),
            "learned_playbooks_count": playbooks_count,
            "learned_antipatterns_count": antipatterns_count,
            "agents": top_agents,
            "assigned_open_tickets": assigned_open_tickets,
        }

    def get_workforce_overview(
        self,
        db: Session,
        *,
        organization_id: str,
        department_id: str | None = None,
    ) -> dict[str, Any]:
        """Return department & employee performance analytics (read-only)."""
        return compute_organization_workforce_overview(
            db,
            organization_id=organization_id,
            department_id=department_id,
        )

    def find_employee_metrics(
        self,
        db: Session,
        *,
        organization_id: str,
        query_text: str,
        department_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Find employees mentioned in a user query and return their live daily KPIs & rating."""
        q_low = (query_text or "").strip().lower()
        if not q_low:
            return []
        stmt = select(Agent).where(Agent.organization_id == organization_id, Agent.active.is_(True))
        if department_id is not None:
            stmt = stmt.where(Agent.department_id == department_id)
        agents = list(db.scalars(stmt.order_by(Agent.seed_order.asc())).all())
        matched: list[Agent] = []
        for ag in agents:
            code_low = (ag.employee_code or "").lower()
            email_low = (ag.email or "").lower()
            name_tokens = [tok.lower() for tok in ag.name.replace("-", " ").split() if len(tok) >= 3]
            if (
                (code_low and code_low in q_low)
                or (email_low and email_low in q_low)
                or ag.name.lower() in q_low
                or any(tok in q_low for tok in name_tokens)
            ):
                matched.append(ag)
        return [
            compute_employee_performance(db, organization_id=organization_id, agent=ag)
            for ag in matched[:3]
        ]

    def list_recent_tickets(
        self,
        db: Session,
        *,
        organization_id: str,
        limit: int = 5,
        status_filter: str | None = None,
        urgent_only: bool = False,
        overdue_only: bool = False,
        short_ref: str | None = None,
        viewer_agent_id: str | None = None,
        viewer_department_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """List recent tickets within the caller's RBAC scope (newest first)."""
        stmt = select(Ticket).where(Ticket.organization_id == organization_id)
        if viewer_agent_id is not None:
            stmt = stmt.where(Ticket.assigned_agent_id == viewer_agent_id)
        elif viewer_department_id is not None:
            stmt = stmt.where(Ticket.department_id == viewer_department_id)
        if status_filter:
            stmt = stmt.where(Ticket.status == status_filter)
        if urgent_only:
            stmt = stmt.where(Ticket.complaint_urgency.in_(["critical", "high"]))
        if short_ref:
            clean_ref = short_ref.strip().lstrip("#").lower()
            if clean_ref:
                stmt = stmt.where(Ticket.id.ilike(f"{clean_ref}%"))

        fetch_cap = max(1, min(limit * 4 if overdue_only else limit, 40))
        rows = list(db.scalars(stmt.order_by(Ticket.created_at.desc()).limit(fetch_cap)).all())
        if not rows:
            return []

        dept_ids = {t.department_id for t in rows if t.department_id}
        agent_ids = {t.assigned_agent_id for t in rows if t.assigned_agent_id}
        dept_map: dict[str, str] = {}
        if dept_ids:
            for d in db.scalars(select(Department).where(Department.id.in_(dept_ids))).all():
                dept_map[d.id] = d.name_en
        agent_map: dict[str, str] = {}
        if agent_ids:
            for a in db.scalars(select(Agent).where(Agent.id.in_(agent_ids))).all():
                agent_map[a.id] = a.name

        out: list[dict[str, Any]] = []
        for t in rows:
            snap = compute_live_sla_snapshot(t)
            if overdue_only and not snap.get("sla_is_overdue"):
                continue
            out.append(
                {
                    "ticket_ref": f"#{t.id[:4].upper()}",
                    "ticket_id": t.id,
                    "created_at": self._iso(t.created_at),
                    "status": t.status,
                    "complaint_category": t.complaint_category,
                    "complaint_urgency": t.complaint_urgency,
                    "queue_priority": t.queue_priority,
                    "customer_state": t.customer_state,
                    "department": dept_map.get(t.department_id or "") if t.department_id else None,
                    "assigned_agent_name": agent_map.get(t.assigned_agent_id or "") if t.assigned_agent_id else None,
                    "callback_attempts_count": t.callback_attempts_count,
                    "sla_is_overdue": snap.get("sla_is_overdue"),
                    "sla_remaining_seconds": snap.get("sla_remaining_seconds"),
                    "summary": (t.summary or t.customer_request or t.transcript or "")[:160],
                }
            )
            if len(out) >= limit:
                break
        return out
