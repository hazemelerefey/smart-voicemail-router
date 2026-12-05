"""End-to-end system performance telemetry and per-ticket pipeline station tracking."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AIInteractionLog, Agent, AuditEvent, Department, Ticket
from .sla import compute_live_sla_snapshot

PIPELINE_SLA_TARGET_MS = 30000.0


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _stats_ms(values: list[float]) -> dict[str, float]:
    if not values:
        return {"p50": 0.0, "p95": 0.0, "mean": 0.0, "max": 0.0}
    arr = np.asarray(values, dtype=float)
    return {
        "p50": round(float(np.percentile(arr, 50)), 1),
        "p95": round(float(np.percentile(arr, 95)), 1),
        "mean": round(float(np.mean(arr)), 1),
        "max": round(float(np.max(arr)), 1),
    }


def _stage_ms(
    ticket: Ticket,
    stage_names: tuple[str, ...],
    logs_by_stage: dict[str, list[AIInteractionLog]],
) -> float | None:
    timings = dict(ticket.stage_timing_ms or {})
    total = 0.0
    found = False
    for name in stage_names:
        val = timings.get(name)
        if isinstance(val, (int, float)) and val >= 0:
            total += float(val)
            found = True
        elif logs_by_stage.get(name):
            total += sum(float(x.latency_ms or 0) for x in logs_by_stage[name])
            found = True
    return round(total, 1) if found else None


def build_ticket_pipeline_stations(
    *,
    ticket: Ticket,
    ai_logs: list[AIInteractionLog] | None = None,
    department_name: str | None = None,
    agent_name: str | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Build ordered station-by-station progression with exact time spent per station."""
    cur_now = _ensure_utc(now) or datetime.now(timezone.utc)
    created_at = _ensure_utc(ticket.created_at) or cur_now
    sla_start = _ensure_utc(getattr(ticket, "sla_started_at", None)) or created_at
    first_cb = _ensure_utc(getattr(ticket, "first_callback_at", None))
    resolved_at = _ensure_utc(getattr(ticket, "resolved_at", None))
    stage_status = dict(ticket.stage_status or {})

    logs_by_stage: dict[str, list[AIInteractionLog]] = {}
    for row in ai_logs or []:
        logs_by_stage.setdefault(row.stage, []).append(row)

    # 1. Voicemail Intake
    intake_dur_ms = 0.0
    if logs_by_stage:
        first_log_dt = min(_ensure_utc(r.created_at) or created_at for rows in logs_by_stage.values() for r in rows)
        delta_ms = max(0.0, (first_log_dt - created_at).total_seconds() * 1000.0)
        if delta_ms <= 600000:
            intake_dur_ms = round(delta_ms, 1)

    stations: list[dict[str, Any]] = [
        {
            "key": "intake",
            "label_en": "Voicemail Received",
            "label_ar": "استلام الرسالة الصوتية",
            "status": "completed",
            "duration_ms": round(intake_dur_ms, 1),
            "duration_seconds": round(intake_dur_ms / 1000.0, 2),
            "detail_en": "Encrypted audio stored & queued",
            "detail_ar": "تم حفظ الرسالة الصوتية وتجهيزها",
        }
    ]

    # 2. Speech Transcription
    tr_ms = _stage_ms(ticket, ("transcribe",), logs_by_stage)
    tr_st_raw = str(stage_status.get("transcribe") or "")
    if tr_st_raw == "failed":
        tr_status = "failed"
    elif tr_ms is not None or tr_st_raw == "completed" or bool(ticket.transcript):
        tr_status = "completed"
    elif ticket.status in ("received", "processing"):
        tr_status = "active"
    else:
        tr_status = "pending"
    stations.append(
        {
            "key": "transcription",
            "label_en": "Speech Transcription",
            "label_ar": "تفريغ الصوت للنص",
            "status": tr_status,
            "duration_ms": tr_ms,
            "duration_seconds": round(tr_ms / 1000.0, 2) if tr_ms is not None else None,
            "detail_en": "Arabic/English speech converted to text" if tr_status == "completed" else "Processing speech audio",
            "detail_ar": "تم تحويل المكالمة إلى نص واضح" if tr_status == "completed" else "جاري معالجة الصوت",
        }
    )

    # 3. AI Analysis & Understanding
    ai_ms = _stage_ms(ticket, ("verify_transcript", "classify", "adjudicate"), logs_by_stage)
    if tr_status == "failed":
        ai_status = "pending"
    elif stage_status.get("classify") == "failed":
        ai_status = "failed"
    elif ai_ms is not None or bool(ticket.complaint_category):
        ai_status = "completed"
    elif tr_status == "completed":
        ai_status = "active"
    else:
        ai_status = "pending"
    stations.append(
        {
            "key": "ai_analysis",
            "label_en": "Case Understanding",
            "label_ar": "فهم الحالة والتصنيف",
            "status": ai_status,
            "duration_ms": ai_ms,
            "duration_seconds": round(ai_ms / 1000.0, 2) if ai_ms is not None else None,
            "detail_en": (
                f"Issue understood ({ticket.queue_priority or 'normal'} priority)"
                if ai_status == "completed"
                else "Analyzing subscriber intent"
            ),
            "detail_ar": (
                f"تم تحديد نوع الشكوى والأولوية"
                if ai_status == "completed"
                else "جاري تحليل طلب العميل"
            ),
        }
    )

    # 4. Priority & Skill Routing
    route_ms = _stage_ms(ticket, ("priority", "route", "brief"), logs_by_stage)
    is_escalated = ticket.status == "unassigned" or (ticket.needs_human_review and ticket.review_reason != "weekly_quality_sample")
    if ticket.status == "failed":
        rt_status = "failed"
    elif ticket.assigned_agent_id:
        rt_status = "warning" if is_escalated else "completed"
    elif is_escalated:
        rt_status = "warning"
    elif ticket.status in ("received", "processing"):
        rt_status = "pending"
    else:
        rt_status = "active"
    dest_en = agent_name or department_name or "Review Desk"
    dest_ar = agent_name or department_name or "مكتب المراجعة"
    stations.append(
        {
            "key": "routing",
            "label_en": "Skill Routing",
            "label_ar": "التوجيه حسب المهارة",
            "status": rt_status,
            "duration_ms": route_ms,
            "duration_seconds": round(route_ms / 1000.0, 2) if route_ms is not None else None,
            "detail_en": f"Routed to {dest_en}" if ticket.assigned_agent_id else f"Held at {dest_en}",
            "detail_ar": f"تم التوجيه إلى {dest_ar}" if ticket.assigned_agent_id else f"بانتظار التعيين ({dest_ar})",
        }
    )

    # 5. Callback Response Wait
    sla_snap = compute_live_sla_snapshot(ticket, now=cur_now)
    cb_wait_s: float | None = None
    if first_cb is not None:
        cb_wait_s = max(0.0, (first_cb - sla_start).total_seconds())
        delayed = bool((ticket.sla_delay_seconds or 0) > 0 or sla_snap.get("sla_state") == "breached")
        cb_status = "warning" if delayed else "completed"
        cb_detail_en = f"First callback in {max(1, round(cb_wait_s / 60.0))}m"
        cb_detail_ar = f"تمت أول محاولة اتصال خلال {max(1, round(cb_wait_s / 60.0))} د"
    elif ticket.status in ("resolved", "closed"):
        end_dt = resolved_at or _ensure_utc(ticket.updated_at) or cur_now
        cb_wait_s = max(0.0, (end_dt - sla_start).total_seconds())
        cb_status = "completed"
        cb_detail_en = "Closed without callback log"
        cb_detail_ar = "تم إغلاق الحالة"
    elif ticket.status == "failed":
        cb_status = "pending"
        cb_detail_en = "Stopped at intake"
        cb_detail_ar = "توقفت قبل التوجيه"
    elif ticket.status in ("ready", "in_progress", "follow_up", "unassigned"):
        cb_wait_s = max(0.0, (cur_now - sla_start).total_seconds())
        sla_due = _ensure_utc(getattr(ticket, "sla_due_at", None))
        overdue = sla_due is not None and cur_now > sla_due
        cb_status = "warning" if overdue else "active"
        cb_detail_en = f"Waiting {max(0, round(cb_wait_s / 60.0))}m in queue"
        cb_detail_ar = f"في الانتظار منذ {max(0, round(cb_wait_s / 60.0))} د"
    else:
        cb_status = "pending"
        cb_detail_en = "Awaiting routing"
        cb_detail_ar = "بانتظار التوجيه"
    stations.append(
        {
            "key": "callback_wait",
            "label_en": "Callback Wait",
            "label_ar": "انتظار المكالمة",
            "status": cb_status,
            "duration_ms": round(cb_wait_s * 1000.0, 1) if cb_wait_s is not None else None,
            "duration_seconds": round(cb_wait_s, 1) if cb_wait_s is not None else None,
            "detail_en": cb_detail_en,
            "detail_ar": cb_detail_ar,
        }
    )

    # 6. Resolution & Closure
    attempts = int(getattr(ticket, "callback_attempts_count", 0) or 0)
    res_s: float | None = None
    if ticket.status in ("resolved", "closed"):
        start_res = first_cb or sla_start
        end_res = resolved_at or _ensure_utc(ticket.updated_at) or cur_now
        res_s = max(0.0, (end_res - start_res).total_seconds())
        res_status = "completed"
        res_detail_en = f"{'Closed' if ticket.status == 'closed' else 'Resolved'} ({max(1, attempts)} call{'s' if attempts > 1 else ''})"
        res_detail_ar = f"{'مغلقة' if ticket.status == 'closed' else 'تم الحل'} ({max(1, attempts)} مكالمة)"
    elif ticket.status == "failed":
        res_status = "failed"
        res_detail_en = "Pipeline error before handling"
        res_detail_ar = "خطأ أثناء المعالجة"
    elif attempts > 0 or ticket.status in ("in_progress", "follow_up"):
        start_res = first_cb or sla_start
        res_s = max(0.0, (cur_now - start_res).total_seconds())
        res_status = "active"
        res_detail_en = f"In handling ({attempts} attempt{'s' if attempts != 1 else ''})"
        res_detail_ar = f"قيد المتابعة ({attempts} محاولة)"
    else:
        res_status = "pending"
        res_detail_en = "Not started yet"
        res_detail_ar = "لم تبدأ بعد"
    stations.append(
        {
            "key": "resolution",
            "label_en": "Solved / Closed",
            "label_ar": "الحل والإغلاق",
            "status": res_status,
            "duration_ms": round(res_s * 1000.0, 1) if res_s is not None else None,
            "duration_seconds": round(res_s, 1) if res_s is not None else None,
            "detail_en": res_detail_en,
            "detail_ar": res_detail_ar,
        }
    )

    return stations


def compute_system_performance(
    db: Session,
    *,
    organization_id: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute organization-wide pipeline KPIs, Gold E2E routing success rate, and trace rows."""
    cur_now = _ensure_utc(now) or datetime.now(timezone.utc)
    day_start = cur_now.replace(hour=0, minute=0, second=0, microsecond=0)
    cutoff_24h = cur_now.timestamp() - 86400.0

    tickets = db.scalars(
        select(Ticket)
        .where(Ticket.organization_id == organization_id)
        .order_by(Ticket.created_at.desc())
    ).all()
    ai_logs = db.scalars(
        select(AIInteractionLog).where(AIInteractionLog.organization_id == organization_id)
    ).all()
    audit_events = db.scalars(
        select(AuditEvent).where(
            AuditEvent.organization_id == organization_id,
            AuditEvent.entity_type == "ticket",
            AuditEvent.action.in_(("corrected", "reassigned")),
        )
    ).all()
    depts = {d.id: d for d in db.scalars(select(Department).where(Department.organization_id == organization_id)).all()}
    agents = {a.id: a for a in db.scalars(select(Agent).where(Agent.organization_id == organization_id)).all()}

    logs_by_ticket: dict[str, list[AIInteractionLog]] = {}
    for log in ai_logs:
        logs_by_ticket.setdefault(log.ticket_id, []).append(log)

    corrected_ticket_ids: set[str] = {ev.entity_id for ev in audit_events if ev.entity_id}

    e2e_latencies: list[float] = []
    urgent_e2e_latencies: list[float] = []
    urgent_response_secs: list[float] = []
    station_ms_buckets: dict[str, list[float]] = {
        "intake": [],
        "transcription": [],
        "ai_analysis": [],
        "routing": [],
        "callback_wait": [],
        "resolution": [],
    }

    total_tickets = len(tickets)
    tickets_today = 0
    tickets_24h = 0
    active_in_pipeline = 0
    resolved_total = 0

    straight_through_count = 0
    human_corrected_count = 0
    escalated_review_count = 0
    failed_count = 0
    completed_count = 0

    urgent_total = 0
    urgent_open = 0
    urgent_resolved = 0
    urgent_sla_eval = 0
    urgent_sla_ok = 0

    recent_tickets: list[dict[str, Any]] = []

    for idx, t in enumerate(tickets):
        created_at = _ensure_utc(t.created_at) or cur_now
        if created_at >= day_start:
            tickets_today += 1
        if created_at.timestamp() >= cutoff_24h:
            tickets_24h += 1

        if t.status in ("resolved", "closed"):
            resolved_total += 1
        if t.status in ("received", "processing"):
            active_in_pipeline += 1

        was_corrected = (
            t.id in corrected_ticket_ids
            or "human" in (t.label_sources or {}).values()
        )
        is_failed = t.status == "failed" or t.review_reason == "processing_error"
        is_escalated = bool(
            not is_failed
            and (
                (t.needs_human_review and t.review_reason != "weekly_quality_sample")
                or t.status == "unassigned"
            )
        )

        if t.status in ("received", "processing"):
            outcome = "in_pipeline"
        elif is_failed:
            outcome = "failed"
            failed_count += 1
            completed_count += 1
        elif was_corrected:
            outcome = "corrected"
            human_corrected_count += 1
            completed_count += 1
        elif is_escalated:
            outcome = "needs_review"
            escalated_review_count += 1
            completed_count += 1
        else:
            outcome = "straight_through"
            straight_through_count += 1
            completed_count += 1

        if t.processing_ms and t.processing_ms > 0:
            e2e_latencies.append(float(t.processing_ms))
            if t.queue_priority == "urgent":
                urgent_e2e_latencies.append(float(t.processing_ms))

        if t.queue_priority == "urgent":
            urgent_total += 1
            if t.status in ("resolved", "closed"):
                urgent_resolved += 1
            elif t.status != "failed":
                urgent_open += 1
            if t.response_time_seconds is not None:
                urgent_response_secs.append(float(t.response_time_seconds))
            t_sla_state = str(compute_live_sla_snapshot(t, now=cur_now).get("sla_state") or "")
            if t_sla_state in ("on_time", "completed_on_time", "breached"):
                urgent_sla_eval += 1
                if t_sla_state in ("on_time", "completed_on_time"):
                    urgent_sla_ok += 1

        dept_name = depts[t.department_id].name_en if t.department_id and t.department_id in depts else None
        ag_name = agents[t.assigned_agent_id].name if t.assigned_agent_id and t.assigned_agent_id in agents else None
        stations = build_ticket_pipeline_stations(
            ticket=t,
            ai_logs=logs_by_ticket.get(t.id, []),
            department_name=dept_name,
            agent_name=ag_name,
            now=cur_now,
        )
        for st in stations:
            if st["duration_ms"] is not None and st["status"] in ("completed", "warning"):
                station_ms_buckets[st["key"]].append(float(st["duration_ms"]))

        if idx < 25:
            end_life = _ensure_utc(t.resolved_at) or _ensure_utc(t.updated_at) or cur_now
            lifecycle_s = round(max(0.0, (end_life - created_at).total_seconds()), 1)
            recent_tickets.append(
                {
                    "ticket_id": t.id,
                    "created_at": t.created_at,
                    "category": t.complaint_category,
                    "queue_priority": t.queue_priority,
                    "status": t.status,
                    "routing_outcome": outcome,
                    "e2e_ms": round(float(t.processing_ms or 0.0), 1),
                    "lifecycle_seconds": lifecycle_s,
                    "department_name": dept_name,
                    "assigned_agent_name": ag_name,
                    "stations": stations,
                }
            )

    end_to_end_success_rate = round(straight_through_count / completed_count, 4) if completed_count else 1.0
    pipeline_completion_rate = round((completed_count - failed_count) / completed_count, 4) if completed_count else 1.0
    error_rate = round(failed_count / completed_count, 4) if completed_count else 0.0
    rework_rate = (
        round((human_corrected_count + escalated_review_count) / completed_count, 4) if completed_count else 0.0
    )

    e2e_stats = _stats_ms(e2e_latencies)
    within_sla = sum(1 for v in e2e_latencies if v <= PIPELINE_SLA_TARGET_MS)
    within_sla_rate = round(within_sla / len(e2e_latencies), 4) if e2e_latencies else 1.0

    urgent_e2e_stats = _stats_ms(urgent_e2e_latencies)
    urgent_sla_rate = round(urgent_sla_ok / urgent_sla_eval, 4) if urgent_sla_eval else 1.0
    urgent_avg_resp = (
        round(sum(urgent_response_secs) / len(urgent_response_secs), 1) if urgent_response_secs else None
    )

    station_meta = [
        ("intake", "Voicemail Received", "استلام الرسالة الصوتية"),
        ("transcription", "Speech Transcription", "تفريغ الصوت للنص"),
        ("ai_analysis", "Case Understanding", "فهم الحالة والتصنيف"),
        ("routing", "Skill Routing", "التوجيه حسب المهارة"),
        ("callback_wait", "Callback Wait", "انتظار المكالمة"),
        ("resolution", "Solved / Closed", "الحل والإغلاق"),
    ]
    station_rows: list[dict[str, Any]] = []
    for key, en_lbl, ar_lbl in station_meta:
        vals = station_ms_buckets.get(key, [])
        stats = _stats_ms(vals)
        station_rows.append(
            {
                "key": key,
                "label_en": en_lbl,
                "label_ar": ar_lbl,
                "p50_ms": stats["p50"],
                "p95_ms": stats["p95"],
                "mean_ms": stats["mean"],
                "p50_seconds": round(stats["p50"] / 1000.0, 2),
                "mean_seconds": round(stats["mean"] / 1000.0, 2),
                "sample_count": len(vals),
            }
        )

    return {
        "generated_at": cur_now,
        "end_to_end_success_rate": end_to_end_success_rate,
        "pipeline_completion_rate": pipeline_completion_rate,
        "error_rate": error_rate,
        "rework_rate": rework_rate,
        "total_tickets": total_tickets,
        "completed_tickets": completed_count,
        "tickets_today": tickets_today,
        "tickets_last_24h": tickets_24h,
        "active_in_pipeline": active_in_pipeline,
        "resolved_total": resolved_total,
        "straight_through_count": straight_through_count,
        "human_corrected_count": human_corrected_count,
        "escalated_review_count": escalated_review_count,
        "failed_count": failed_count,
        "e2e_latency_ms": {
            **e2e_stats,
            "sla_target_ms": PIPELINE_SLA_TARGET_MS,
            "within_sla_rate": within_sla_rate,
        },
        "urgent_metrics": {
            "total": urgent_total,
            "open_count": urgent_open,
            "resolved_count": urgent_resolved,
            "e2e_p95_ms": urgent_e2e_stats["p95"],
            "avg_response_seconds": urgent_avg_resp,
            "sla_compliance_rate": urgent_sla_rate,
        },
        "stations": station_rows,
        "recent_tickets": recent_tickets,
    }
