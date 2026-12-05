"""24/7 Always-Awake Proactive Observer detecting SLA risks, follow-ups, outages, overload, and daily briefings."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (
    Agent,
    AgentSolutionMemory,
    AssistantNotification,
    CallbackCall,
    Department,
    Ticket,
    User,
)
from .copilot import SpecialistCopilotService, human_category_label
from .sla import compute_live_sla_snapshot

logger = logging.getLogger("svr_platform.observer")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class ProactiveObserverService:
    """CPU/SQL 24/7 operational observer writing alerts and daily briefings into Main Assistant + notification bell."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        interval_seconds: int = 60,
    ) -> None:
        self.enabled = bool(enabled)
        self.interval_seconds = max(10, int(interval_seconds))

    def emit_notification(
        self,
        db: Session,
        *,
        organization_id: str,
        target_user_id: str,
        target_role: str,
        target_agent_id: str | None,
        category: str,
        severity: str,
        title: str,
        body: str,
        dedup_key: str,
        cooldown_minutes: int = 120,
        ticket_id: str | None = None,
        call_id: str | None = None,
        payload: dict[str, Any] | None = None,
        copilot: SpecialistCopilotService,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> AssistantNotification | None:
        """Create a deduplicated proactive notification stored strictly in Notifications (never polluting Main Chat)."""
        now = _utcnow()
        if cooldown_minutes > 0 and dedup_key:
            cutoff = now - timedelta(minutes=cooldown_minutes)
            existing = db.scalars(
                select(AssistantNotification).where(
                    AssistantNotification.organization_id == organization_id,
                    AssistantNotification.target_user_id == target_user_id,
                    AssistantNotification.dedup_key == dedup_key,
                )
            ).all()
            for row in existing:
                created_utc = _as_utc(row.created_at)
                if created_utc is not None and created_utc >= cutoff:
                    return None

        main_sess = copilot.ensure_main_session(
            db,
            organization_id=organization_id,
            user_id=target_user_id,
            linked_agent_id=target_agent_id,
            role=target_role,
        )

        enriched_payload = dict(payload or {})
        enriched_payload.setdefault("source_type", "agent")
        if "location_type" not in enriched_payload or "location_href" not in enriched_payload:
            if ticket_id:
                enriched_payload["location_type"] = "ticket"
                enriched_payload["location_label"] = f"Case #{ticket_id[:4].upper()}"
                enriched_payload["location_href"] = f"/tickets/{ticket_id}"
            elif enriched_payload.get("agent_id"):
                emp_id = str(enriched_payload["agent_id"])
                enriched_payload["location_type"] = "employee"
                enriched_payload["location_label"] = str(enriched_payload.get("agent_name") or "Specialist Scorecard")
                enriched_payload["location_href"] = f"/employees/{emp_id}"
            elif enriched_payload.get("department_id"):
                dept = db.get(Department, str(enriched_payload["department_id"]))
                enriched_payload["location_type"] = "department"
                enriched_payload["location_label"] = dept.name_en if dept else "Department"
                enriched_payload["location_href"] = f"/departments/{dept.slug}" if dept else "/departments"
            else:
                enriched_payload["location_type"] = "overview"
                enriched_payload["location_label"] = "Operations Overview"
                enriched_payload["location_href"] = "/overview"

        notif = AssistantNotification(
            organization_id=organization_id,
            target_user_id=target_user_id,
            session_id=main_sess.id,
            ticket_id=ticket_id,
            call_id=call_id,
            category=category,
            severity=severity,
            title=title[:200],
            body=body,
            dedup_key=dedup_key[:160],
            payload_json=enriched_payload,
            is_read=False,
        )
        db.add(notif)
        db.commit()
        db.refresh(notif)

        if on_update is not None:
            on_update(
                {
                    "type": "assistant_notification",
                    "organization_id": organization_id,
                    "target_user_id": target_user_id,
                    "notification_id": notif.id,
                    "session_id": main_sess.id,
                    "category": category,
                    "severity": severity,
                    "title": notif.title,
                    "ticket_id": ticket_id,
                }
            )
        return notif

    def notify_skill_learned(
        self,
        db: Session,
        *,
        organization_id: str,
        call: CallbackCall,
        ticket: Ticket,
        learned_memory: AgentSolutionMemory,
        copilot: SpecialistCopilotService,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> list[AssistantNotification]:
        """Notify the handling specialist and supervisors when post-call learning produces a lesson."""
        users = list(
            db.scalars(
                select(User).where(
                    User.organization_id == organization_id,
                    User.active.is_(True),
                )
            ).all()
        )
        handler_agent_id = call.agent_id or ticket.assigned_agent_id
        targets = [
            u
            for u in users
            if u.role == "admin"
            or (
                u.role == "supervisor"
                and (u.department_id is None or u.department_id == ticket.department_id)
            )
            or (handler_agent_id and u.linked_agent_id == handler_agent_id)
        ]

        cat_label = human_category_label(learned_memory.complaint_category)
        is_solved = learned_memory.memory_type == "solved_playbook"
        title = (
            f"Solution Guide Saved ({cat_label}): {learned_memory.problem_signature[:75]}"
            if is_solved
            else f"Follow-Up Note Saved ({cat_label}): {learned_memory.problem_signature[:70]}"
        )
        body = (
            f"Recorded from Case #{ticket.id[:4].upper()} (Attempt #{call.attempt_number}). "
            f"{'Confirmed across ' + str(learned_memory.support_count) + ' resolved call(s).' if is_solved else 'Avoid repeating: ' + (learned_memory.what_to_avoid or learned_memory.failure_reason)}"
        )

        created: list[AssistantNotification] = []
        for target in targets:
            notif = self.emit_notification(
                db,
                organization_id=organization_id,
                target_user_id=target.id,
                target_role=target.role,
                target_agent_id=target.linked_agent_id,
                category="skill_learned",
                severity="info",
                title=title,
                body=body,
                dedup_key=f"skill:{call.id}",
                cooldown_minutes=1440,
                ticket_id=ticket.id,
                call_id=call.id,
                payload={
                    "memory_id": learned_memory.id,
                    "memory_type": learned_memory.memory_type,
                    "category": learned_memory.complaint_category,
                },
                copilot=copilot,
                on_update=on_update,
            )
            if notif is not None:
                created.append(notif)
        return created

    def generate_daily_briefing(
        self,
        db: Session,
        *,
        organization_id: str,
        user: User,
        copilot: SpecialistCopilotService,
        on_update: Callable[[dict[str, Any]], None] | None = None,
        force: bool = False,
    ) -> AssistantNotification | None:
        """Generate a role-scoped daily operational summary for a specialist or supervisor/admin."""
        now = _utcnow()
        day_str = now.strftime("%Y-%m-%d")
        agent_scope = user.linked_agent_id if user.role == "agent" else None
        dept_scope = user.department_id if user.role == "supervisor" else None
        pulse = copilot.tools.get_workload_pulse(
            db,
            organization_id=organization_id,
            agent_id=agent_scope,
            department_id=dept_scope,
        )
        by_status = pulse.get("by_status") or {}
        ready_cnt = int(by_status.get("ready", 0))
        in_prog_cnt = int(by_status.get("in_progress", 0))
        fu_cnt = int(pulse.get("follow_up_count", 0))
        res_cnt = int(pulse.get("resolved_count", 0))
        urgent_cnt = int(pulse.get("open_urgent_count", 0))
        playbooks_cnt = int(pulse.get("learned_playbooks_count", 0))
        antipatterns_cnt = int(pulse.get("learned_antipatterns_count", 0))

        if user.role == "agent":
            title = f"ملخص اليوم الشخصي ({day_str}) - {user.full_name}"
            body = (
                f"التذاكر الجاهزة لديك: {ready_cnt} | قيد المكالمة: {in_prog_cnt} | "
                f"تحت المتابعة: {fu_cnt} | المحلولة: {res_cnt} | الحرجة المفتوحة: {urgent_cnt}.\n"
                f"قاعدة المعرفة المتاحة لك: {playbooks_cnt} حل ناجح و {antipatterns_cnt} درس لتجنب الفشل."
            )
        elif user.role == "supervisor" and dept_scope is not None:
            dept = db.get(Department, dept_scope)
            dept_label = dept.name_ar if dept is not None else "القسم"
            unassigned_cnt = int(by_status.get("unassigned", 0))
            title = f"تقرير متابعة قسم {dept_label} ({day_str})"
            body = (
                f"الجاهزة: {ready_cnt} | غير المعينة: {unassigned_cnt} | قيد التنفيذ: {in_prog_cnt} | "
                f"تحت المتابعة: {fu_cnt} | المحلولة: {res_cnt} | الحرجة المفتوحة: {urgent_cnt}."
            )
        else:
            unassigned_cnt = int(by_status.get("unassigned", 0))
            title = f"التقرير التشغيلي اليومي ({day_str}) - مستوى المؤسسة"
            body = (
                f"الجاهزة: {ready_cnt} | غير المعينة: {unassigned_cnt} | قيد التنفيذ: {in_prog_cnt} | "
                f"تحت المتابعة: {fu_cnt} | المحلولة: {res_cnt} | الحرجة المفتوحة: {urgent_cnt}.\n"
                f"رصيد التعلم المستمر: {playbooks_cnt} حل ناجح و {antipatterns_cnt} درس من المكالمات المسجلة."
            )

        dedup_key = f"daily_briefing:manual:{uuid.uuid4()}" if force else f"daily_briefing:{day_str}"
        return self.emit_notification(
            db,
            organization_id=organization_id,
            target_user_id=user.id,
            target_role=user.role,
            target_agent_id=user.linked_agent_id,
            category="daily_briefing",
            severity="info",
            title=title,
            body=body,
            dedup_key=dedup_key,
            cooldown_minutes=0 if force else 1440,
            payload={"pulse": pulse, "scope": pulse.get("scope")},
            copilot=copilot,
            on_update=on_update,
        )

    def run_sweep(
        self,
        db: Session,
        *,
        organization_id: str,
        copilot: SpecialistCopilotService,
        on_update: Callable[[dict[str, Any]], None] | None = None,
        sla_urgent_minutes: int = 20,
        follow_up_reminder_minutes: int = 30,
        spike_window_minutes: int = 60,
        spike_min_count: int = 3,
    ) -> list[AssistantNotification]:
        """Run one proactive scan across SLA risks, follow-ups, category spikes, agent overload, and briefings."""
        if not self.enabled:
            return []

        now = _utcnow()
        users = list(
            db.scalars(
                select(User).where(
                    User.organization_id == organization_id,
                    User.active.is_(True),
                )
            ).all()
        )
        if not users:
            return []

        admins = [u for u in users if u.role == "admin"]
        dept_supervisors: dict[str, list[User]] = {}
        global_supervisors: list[User] = []
        for u in users:
            if u.role == "supervisor":
                if u.department_id:
                    dept_supervisors.setdefault(u.department_id, []).append(u)
                else:
                    global_supervisors.append(u)

        def _supervisors_for_dept(dept_id: str | None) -> list[User]:
            scoped = list(admins) + list(global_supervisors)
            if dept_id and dept_id in dept_supervisors:
                scoped.extend(dept_supervisors[dept_id])
            elif dept_id is None:
                for lst in dept_supervisors.values():
                    scoped.extend(lst)
            return scoped

        agent_users: dict[str, list[User]] = {}
        for u in users:
            if u.linked_agent_id:
                agent_users.setdefault(u.linked_agent_id, []).append(u)

        emitted: list[AssistantNotification] = []

        def _notify_list(
            targets: list[User],
            *,
            category: str,
            severity: str,
            title: str,
            body: str,
            dedup_key: str,
            cooldown_minutes: int = 120,
            ticket_id: str | None = None,
            payload: dict[str, Any] | None = None,
        ) -> None:
            seen_ids: set[str] = set()
            for u in targets:
                if u.id in seen_ids:
                    continue
                seen_ids.add(u.id)
                notif = self.emit_notification(
                    db,
                    organization_id=organization_id,
                    target_user_id=u.id,
                    target_role=u.role,
                    target_agent_id=u.linked_agent_id,
                    category=category,
                    severity=severity,
                    title=title,
                    body=body,
                    dedup_key=dedup_key,
                    cooldown_minutes=cooldown_minutes,
                    ticket_id=ticket_id,
                    payload=payload,
                    copilot=copilot,
                    on_update=on_update,
                )
                if notif is not None:
                    emitted.append(notif)

        # 1. SLA risk / overdue or aging urgent tickets
        sla_cutoff = now - timedelta(minutes=max(1, sla_urgent_minutes))
        open_tickets = list(
            db.scalars(
                select(Ticket).where(
                    Ticket.organization_id == organization_id,
                    Ticket.status.in_(["ready", "in_progress", "unassigned", "follow_up"]),
                )
            ).all()
        )
        for tk in open_tickets:
            snap = compute_live_sla_snapshot(tk, now=now)
            created_utc = _as_utc(tk.created_at)
            is_urgent_aging = (
                tk.complaint_urgency in ("critical", "high")
                and created_utc is not None
                and created_utc <= sla_cutoff
            )
            if not (snap["sla_is_overdue"] or is_urgent_aging):
                continue
            age_min = (
                max(1, int((now - created_utc).total_seconds() // 60))
                if created_utc is not None
                else 1
            )
            targets = _supervisors_for_dept(tk.department_id) + list(
                agent_users.get(tk.assigned_agent_id or "", [])
            )
            sla_rem = snap["sla_remaining_seconds"]
            cat_label = human_category_label(tk.complaint_category)
            overdue_note = f", overdue by {abs(int(sla_rem)) // 60}m" if snap["sla_is_overdue"] and sla_rem is not None else ""
            _notify_list(
                targets,
                category="sla_risk",
                severity="urgent" if (tk.complaint_urgency == "critical" or snap["sla_is_overdue"]) else "warning",
                title=f"Callback Due: {cat_label} Case #{tk.id[:4].upper()} ({age_min}m open{overdue_note})",
                body=(
                    f"{(tk.complaint_urgency or 'normal').capitalize()} priority customer callback needed. "
                    f"Summary: {(tk.summary or tk.transcript or '')[:140]}"
                ),
                dedup_key=f"sla:{tk.id}",
                cooldown_minutes=120,
                ticket_id=tk.id,
                payload={
                    "age_minutes": age_min,
                    "urgency": tk.complaint_urgency,
                    "department_id": tk.department_id,
                    "sla_remaining_seconds": sla_rem,
                },
            )

        # 2. Follow-up tickets waiting past reminder window
        fu_cutoff = now - timedelta(minutes=max(1, follow_up_reminder_minutes))
        fu_tickets = list(
            db.scalars(
                select(Ticket).where(
                    Ticket.organization_id == organization_id,
                    Ticket.status == "follow_up",
                )
            ).all()
        )
        for tk in fu_tickets:
            updated_utc = _as_utc(tk.updated_at or tk.created_at)
            if updated_utc is None or updated_utc > fu_cutoff:
                continue
            idle_min = max(1, int((now - updated_utc).total_seconds() // 60))
            targets = _supervisors_for_dept(tk.department_id) + list(
                agent_users.get(tk.assigned_agent_id or "", [])
            )
            cat_label = human_category_label(tk.complaint_category)
            _notify_list(
                targets,
                category="follow_up_pending",
                severity="warning",
                title=f"Follow-Up Reminder: {cat_label} Case #{tk.id[:4].upper()} waiting {idle_min}m",
                body=(
                    f"Attempt #{tk.callback_attempts_count} still needs follow-up. "
                    "Check previous call notes in Copilot before calling back."
                ),
                dedup_key=f"followup:{tk.id}",
                cooldown_minutes=180,
                ticket_id=tk.id,
                payload={"idle_minutes": idle_min, "attempts": tk.callback_attempts_count, "department_id": tk.department_id},
            )

        # 3. Category outage / anomaly spike detection
        spike_cutoff = now - timedelta(minutes=max(5, spike_window_minutes))
        recent_tickets = list(
            db.scalars(
                select(Ticket).where(
                    Ticket.organization_id == organization_id,
                    Ticket.complaint_category.is_not(None),
                )
            ).all()
        )
        cat_counts: dict[str, int] = {}
        cat_depts: dict[str, str | None] = {}
        for tk in recent_tickets:
            created_utc = _as_utc(tk.created_at)
            if created_utc is not None and created_utc >= spike_cutoff and tk.complaint_category:
                cat_counts[tk.complaint_category] = cat_counts.get(tk.complaint_category, 0) + 1
                if tk.department_id and tk.complaint_category not in cat_depts:
                    cat_depts[tk.complaint_category] = tk.department_id

        hour_bucket = now.strftime("%Y%m%d%H")
        for cat, cnt in cat_counts.items():
            if cnt < max(2, spike_min_count):
                continue
            matching_agents = [
                ag
                for ag in db.scalars(
                    select(Agent).where(Agent.organization_id == organization_id, Agent.active.is_(True))
                ).all()
                if cat in (ag.skills or []) or cat in (ag.tech_skills or [])
            ]
            dept_hint = cat_depts.get(cat) or (matching_agents[0].department_id if matching_agents else None)
            targets = _supervisors_for_dept(dept_hint)
            for ag in matching_agents:
                targets.extend(agent_users.get(ag.id, []))
            cat_label = human_category_label(cat)
            _notify_list(
                targets,
                category="anomaly_spike",
                severity="urgent" if cnt >= spike_min_count * 2 else "warning",
                title=f"Surge Detected: {cnt} {cat_label} cases in last {spike_window_minutes}m",
                body=(
                    f"Higher call volume for {cat_label}. Check successful call guides in Assistant "
                    "and alert frontline specialists."
                ),
                dedup_key=f"spike:{cat}:{hour_bucket}",
                cooldown_minutes=120,
                payload={"category": cat, "count": cnt, "window_minutes": spike_window_minutes, "department_id": dept_hint},
            )

        # 4. Agent capacity overload alerts (admin + owning department supervisor)
        overloaded = list(
            db.scalars(
                select(Agent).where(
                    Agent.organization_id == organization_id,
                    Agent.active.is_(True),
                    Agent.capacity > 0,
                    Agent.current_load >= Agent.capacity,
                )
            ).all()
        )
        for ag in overloaded:
            _notify_list(
                _supervisors_for_dept(ag.department_id),
                category="workload_overload",
                severity="warning",
                title=f"Team Capacity Alert: {ag.name} ({ag.current_load}/{ag.capacity} active)",
                body=f"{ag.name} is at full active case capacity. Consider balancing incoming callbacks.",
                dedup_key=f"overload:{ag.id}",
                cooldown_minutes=120,
                payload={"agent_id": ag.id, "agent_name": ag.name, "department_id": ag.department_id, "current_load": ag.current_load, "capacity": ag.capacity},
            )

        # 5. Once-per-day proactive briefing per active user
        for u in users:
            notif = self.generate_daily_briefing(
                db,
                organization_id=organization_id,
                user=u,
                copilot=copilot,
                on_update=on_update,
                force=False,
            )
            if notif is not None:
                emitted.append(notif)

        return emitted
