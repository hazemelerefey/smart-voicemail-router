"""Specialist AI Copilot service: pre-warmed action briefs, follow-up retry briefs, interactive tool-grounded chat, and completion farewells."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Callable

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Agent, AgentChatMessage, AgentChatSession, Department, Ticket, User
from .agent_tools import AgentReadOnlyTools
from .llm_guard import (
    LANGUAGE_RETRY_REMINDER,
    STRICT_LANGUAGE_AND_TONE_RULES,
    has_forbidden_script,
    sanitize_ar_en_text,
    sanitize_nested_strings,
    strip_thinking_tags,
)
from .memory import AgentMemoryService
from .multi_agent import (
    PERSONA_DOMAIN_SPECIALIST,
    build_persona_system_prompt,
    resolve_agent_persona,
)
from .solution_memory import SolutionMemoryService
from .transcript_gate import validate_loopback_url

logger = logging.getLogger("svr_platform.copilot")

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")

_HUMAN_CATEGORY_MAP: dict[str, str] = {
    "network_and_connectivity": "Network & Coverage",
    "billing_and_charges": "Billing & Charges",
    "balance_and_data": "Balance & Data",
    "app_and_account": "App & Account",
    "branch_and_staff": "Branch Service",
    "no_reply_or_long_wait": "Long Wait",
    "cancellation_request": "Cancellation Request",
    "thanks_or_praise": "Customer Praise",
    "offers_and_packages": "Offers & Packages",
    "sim_services": "SIM Services",
    "other": "General Inquiry",
}


def human_category_label(category: str | None) -> str:
    return _HUMAN_CATEGORY_MAP.get(category or "other", "General Inquiry")


def format_ticket_chat_title(ticket: Ticket) -> str:
    """Build a friendly, unique side-chat title from the ticket category and summary."""
    cat_label = human_category_label(ticket.complaint_category)
    raw_snippet = (ticket.customer_request or ticket.summary or ticket.transcript or "").strip()
    clean_snippet = re.sub(r"\s+", " ", raw_snippet)
    if len(clean_snippet) > 28:
        clean_snippet = clean_snippet[:25].rstrip() + "..."
    ref = ticket.id[:4].upper()
    if clean_snippet:
        return f"{cat_label} - {clean_snippet} (#{ref})"
    return f"{cat_label} (#{ref})"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _extract_json_dict(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        loaded = json.loads(text)
        if isinstance(loaded, dict):
            return loaded
    except ValueError as exc:
        logger.debug("Direct JSON parse failed in copilot brief: %s", exc)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        loaded = json.loads(text[start : end + 1])
        if isinstance(loaded, dict):
            return loaded
    raise ValueError("Copilot brief output did not contain a valid JSON object.")


class CopilotBriefOutput(BaseModel):
    """Structured pre-call or follow-up action brief generated for a specialist."""

    matched_playbook: bool = False
    intro: str = ""
    questions: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    confidence_note: str = ""
    narrative_summary: str = ""


PREWARM_SYSTEM_PROMPT = (
    """You are a senior Egyptian Telecom Customer Care AI Copilot preparing a specialist BEFORE they call back a subscriber.
You are strictly read-only. Ground EVERY step, question, and warning in:
1) The original voicemail complaint & customer emotional state
2) Previous callback attempt transcripts/failures on this ticket (if any)
3) Matched Solved Playbooks from the Vector KB (winning_intro, diagnostic_questions, resolution_steps, verification_check)
4) Failure Anti-Patterns from the Vector KB (what_to_avoid, failed_steps, recommended_next_step)

Rules:
- Respond ONLY with a valid JSON matching the requested schema.
- Write `intro`, `questions`, `steps`, `warnings`, `confidence_note`, `narrative_summary` in warm, polite, professional Egyptian telecom Arabic (or crisp English if the ticket is in English). Never use street slang or robotic translation.
- If `matched_playbooks` is non-empty with solid similarity (>= 0.45), set `matched_playbook=true`, adapt its winning opener and resolution steps directly so the specialist can solve in ONE shot.
- If this is a follow_up retry (`callback_attempts_count >= 1`), explicitly explain in `warnings` what already failed in previous callback attempts so the specialist never repeats dead-end steps!
- If no playbook matched, set `matched_playbook=false`, craft a reassuring Egyptian Arabic opener, 2-4 crisp discovery questions, and safe first-line troubleshooting steps."""
    + STRICT_LANGUAGE_AND_TONE_RULES
)

CHAT_SYSTEM_PROMPT = (
    """You are the Smart Voicemail Router AI Copilot assisting an Egyptian Telecom support specialist or supervisor.
You have strict READ-ONLY visibility into the ticket end-to-end trace (voicemail, intake triage, routing, recorded callback calls, diarized transcripts, learned playbooks, anti-patterns, and live queue pulse).
Rules:
- Answer concisely like a helpful human telecom colleague in the user's language (Arabic or English).
- Base every claim strictly on the supplied READ_ONLY_CONTEXT (or attached screenshot image if provided). If a detail is absent, say so honestly instead of guessing.
- Cite ticket IDs, call attempt numbers, and playbook patterns when referencing past cases.
- Never claim to mutate database records, ticket status, or assignments directly."""
    + STRICT_LANGUAGE_AND_TONE_RULES
)


class SpecialistCopilotService:
    """Manages persistent Main & Ticket copilot sessions, pre-warming, retries, interactive chat, and farewells."""

    def __init__(
        self,
        *,
        ollama_url: str = "http://127.0.0.1:11434",
        ollama_model: str = "gemma3:4b",
        timeout_s: float = 90.0,
        low_memory_mode: bool = True,
        enabled: bool = True,
        tools: AgentReadOnlyTools | None = None,
        chat_override: Callable[[str, list[dict[str, Any]], bool], str] | None = None,
    ) -> None:
        self.ollama_url = validate_loopback_url(ollama_url)
        self.ollama_model = ollama_model
        self.timeout_s = float(timeout_s)
        self.low_memory_mode = bool(low_memory_mode)
        self.enabled = bool(enabled)
        self.tools = tools or AgentReadOnlyTools()
        self.chat_override = chat_override

    def _call_ollama_chat(
        self,
        messages: list[dict[str, Any]],
        *,
        json_schema: dict[str, Any] | None = None,
        num_predict: int = 520,
    ) -> str:
        if self.chat_override is not None:
            mode = "brief" if json_schema is not None else "chat"
            raw = self.chat_override(mode, messages, json_schema is not None)
            return sanitize_ar_en_text(strip_thinking_tags(str(raw or "")))
        if not self.enabled:
            raise RuntimeError("Ollama copilot is disabled in this environment.")

        attempt_msgs = [dict(m) for m in messages]
        last_clean = ""
        for attempt in range(2):
            req_body: dict[str, Any] = {
                "model": self.ollama_model,
                "messages": attempt_msgs,
                "stream": False,
                "think": False,
                "keep_alive": 0 if self.low_memory_mode else "2m",
                "options": {
                    "temperature": 0.15 if json_schema is not None else 0.25,
                    "top_p": 0.9,
                    "num_predict": num_predict,
                    "num_ctx": 2048,
                    "repeat_penalty": 1.08,
                },
            }
            if json_schema is not None:
                req_body["format"] = json_schema
            with httpx.Client(timeout=self.timeout_s) as client:
                resp = client.post(f"{self.ollama_url}/api/chat", json=req_body)
                resp.raise_for_status()
                raw_content = str((resp.json().get("message") or {}).get("content") or "").strip()
            no_think = strip_thinking_tags(raw_content)
            last_clean = sanitize_ar_en_text(no_think)
            if not has_forbidden_script(no_think):
                return last_clean
            if attempt == 0:
                attempt_msgs.append({"role": "assistant", "content": no_think[:300]})
                attempt_msgs.append({"role": "user", "content": LANGUAGE_RETRY_REMINDER})
        return last_clean

    @staticmethod
    def _unload_embedder(solution_memory: SolutionMemoryService | None, memory_service: AgentMemoryService | None) -> None:
        if solution_memory is not None and getattr(solution_memory, "embed_client", None) is not None:
            solution_memory.embed_client.unload()
        if memory_service is not None and getattr(memory_service, "embed_client", None) is not None:
            memory_service.embed_client.unload()

    @staticmethod
    def _resolve_ticket_owner_user(db: Session, ticket: Ticket) -> str:
        if ticket.assigned_agent_id:
            agent_user = db.scalar(
                select(User).where(
                    User.organization_id == ticket.organization_id,
                    User.linked_agent_id == ticket.assigned_agent_id,
                    User.active.is_(True),
                )
            )
            if agent_user is not None:
                return agent_user.id
        fallback_user = db.scalar(
            select(User)
            .where(
                User.organization_id == ticket.organization_id,
                User.active.is_(True),
            )
            .order_by(User.created_at.asc())
        )
        if fallback_user is None:
            raise RuntimeError(f"No active user exists in organization {ticket.organization_id}")
        return fallback_user.id

    def ensure_main_session(
        self,
        db: Session,
        *,
        organization_id: str,
        user_id: str,
        linked_agent_id: str | None = None,
        role: str = "agent",
        department_id: str | None = None,
    ) -> AgentChatSession:
        """Return or create the clean, empty Main Assistant session scoped to the user's persona."""
        resolved_dept_id = department_id
        if resolved_dept_id is None:
            user_row = db.get(User, user_id)
            if user_row is not None:
                resolved_dept_id = user_row.department_id
        dept = db.get(Department, resolved_dept_id) if resolved_dept_id else None
        persona = resolve_agent_persona(role=role, department_slug=dept.slug if dept else None)

        scope_label = "Main"

        sess = db.scalar(
            select(AgentChatSession).where(
                AgentChatSession.organization_id == organization_id,
                AgentChatSession.owner_user_id == user_id,
                AgentChatSession.session_type == "main",
            )
        )
        if sess is not None:
            changed = False
            if sess.agent_persona != persona:
                sess.agent_persona = persona
                changed = True
            if sess.title != scope_label:
                sess.title = scope_label
                changed = True
            if changed:
                db.commit()
                db.refresh(sess)
            return sess

        # Main chat starts clean & empty: reserved solely for real AI observations and user queries.
        sess = AgentChatSession(
            organization_id=organization_id,
            owner_user_id=user_id,
            owner_agent_id=linked_agent_id,
            ticket_id=None,
            session_type="main",
            title=scope_label,
            status="active",
            prewarm_status="ready",
            unread_count=0,
            is_activated=True,
            agent_persona=persona,
            last_message_at=None,
        )
        db.add(sess)
        db.commit()
        db.refresh(sess)
        return sess

    def ensure_ticket_session(
        self,
        db: Session,
        *,
        ticket: Ticket,
        owner_user_id: str | None = None,
        activate: bool = False,
    ) -> AgentChatSession:
        """Return or create the unique lazy chat session tied 1:1 to a ticket."""
        resolved_user_id = owner_user_id or self._resolve_ticket_owner_user(db, ticket)
        sess = db.scalar(
            select(AgentChatSession).where(
                AgentChatSession.organization_id == ticket.organization_id,
                AgentChatSession.ticket_id == ticket.id,
            )
        )
        title = format_ticket_chat_title(ticket)
        if sess is not None:
            changed = False
            if sess.owner_agent_id != ticket.assigned_agent_id:
                sess.owner_agent_id = ticket.assigned_agent_id
                sess.owner_user_id = resolved_user_id
                changed = True
            if sess.title != title:
                sess.title = title
                changed = True
            if activate and not sess.is_activated:
                sess.is_activated = True
                changed = True
            if ticket.status in ("resolved", "closed") and sess.status != "completed":
                sess.status = "completed"
                sess.completed_at = sess.completed_at or _utcnow()
                changed = True
            if changed:
                db.flush()
            return sess

        sess = AgentChatSession(
            organization_id=ticket.organization_id,
            owner_user_id=resolved_user_id,
            owner_agent_id=ticket.assigned_agent_id,
            ticket_id=ticket.id,
            session_type="ticket",
            title=title,
            status="completed" if ticket.status in ("resolved", "closed") else "active",
            prewarm_status="pending",
            unread_count=0,
            is_activated=bool(activate),
            agent_persona=PERSONA_DOMAIN_SPECIALIST,
            completed_at=_utcnow() if ticket.status in ("resolved", "closed") else None,
        )
        try:
            with db.begin_nested():
                db.add(sess)
                db.flush()
            return sess
        except IntegrityError:
            existing = db.scalar(
                select(AgentChatSession).where(
                    AgentChatSession.organization_id == ticket.organization_id,
                    AgentChatSession.ticket_id == ticket.id,
                )
            )
            if existing is None:
                raise
            return existing

    @staticmethod
    def _fallback_brief(
        *,
        ticket: Ticket,
        trace: dict[str, Any],
        playbooks: list[dict[str, Any]],
        antipatterns: list[dict[str, Any]],
        is_retry: bool,
    ) -> CopilotBriefOutput:
        category = ticket.complaint_category or "other"
        customer_state = ticket.customer_state or "calm"
        top_pb = playbooks[0] if playbooks and float(playbooks[0].get("similarity", 0.0)) >= 0.35 else None

        if top_pb is not None:
            intro = (
                str(top_pb.get("winning_intro") or "").strip()
                or f"أهلا بحضرتك من خدمة العملاء، بنعتذر لحضرتك على أي إزعاج بخصوص {category} ونتابع لحل المشكلة معاك فورا."
            )
            questions = list(top_pb.get("diagnostic_questions") or [])[:4] or [
                "هل المشكلة ما زالت مستمرة الآن بنفس الشكل؟",
                "هل ظهرت أي رسالة خطأ أو تغيير منذ تسجيل الرسالة الصوتية؟",
            ]
            steps = list(top_pb.get("resolution_steps") or [])[:5] or [
                f"Check subscriber profile under {category} and apply verified fix from solved case.",
                "Verify service restoration live on the call before marking resolved.",
            ]
            conf_note = (
                f"Matched solved playbook (similarity {round(float(top_pb.get('similarity', 0.0)) * 100)}%, "
                f"proven across {int(top_pb.get('support_count', 1))} case(s))."
            )
            matched = True
        else:
            if customer_state in ("angry", "frustrated"):
                intro = "أهلا بحضرتك، أنا معاك من فريق الدعم المختص وبعتذر جدا عن التأخير أو الإزعاج. هنراجع التفاصيل سوا حالا ونوصل لحل نهائي."
            else:
                intro = "أهلا بحضرتك من فريق الدعم المختص، بنتابع معاك بخصوص الشكوى الصوتية اللي وصلتنا عشان نحلها معاك في أسرع وقت."
            questions = [
                "ممكن توضح لي متى بدأت المشكلة بالضبط وهل هي مستمرة طول اليوم أم في أوقات معينة؟",
                "هل جربت أي خطوات من جانبك زي إعادة تشغيل الجهاز أو فحص التطبيق قبل المكالمة؟",
                "هل المشكلة بتظهر في مكان معين فقط أم في كل الأماكن؟",
            ]
            steps = [
                f"Inspect account diagnostics & recent tickets for category '{category}'.",
                "Walk customer through targeted verification based on their answers.",
                "If backend engineering escalation is needed, capture diagnostic details and mark Needs Follow-Up.",
            ]
            conf_note = "No close historical playbook matched yet; discovery-guided checklist prepared."
            matched = False

        warnings: list[str] = []
        prior_calls = list(trace.get("callback_calls") or [])
        if is_retry and prior_calls:
            last_call = prior_calls[-1]
            warnings.append(
                f"Previous callback #{last_call.get('attempt_number')} ended in follow-up: "
                f"{last_call.get('report_summary') or last_call.get('specialist_note') or 'Unresolved in earlier call.'}"
            )
        for ap in antipatterns[:2]:
            avoid = str(ap.get("what_to_avoid") or "").strip()
            nxt = str(ap.get("recommended_next_step") or "").strip()
            if avoid:
                warnings.append(f"Avoid: {avoid}" + (f" -> Next: {nxt}" if nxt else ""))

        narrative = (
            f"{'متابعة محاولة سابقة' if is_retry else 'تحضير ما قبل المكالمة'} للتذكرة #{ticket.id[:8]} ({category}).\n"
            f"الافتتاحية المقترحة: {intro}\n"
            f"أهم الأسئلة ({len(questions)}) وخطوات الحل ({len(steps)}) جاهزة بالأسفل."
        )
        return CopilotBriefOutput(
            matched_playbook=matched,
            intro=intro,
            questions=questions,
            steps=steps,
            warnings=warnings,
            confidence_note=conf_note,
            narrative_summary=narrative,
        )

    def prewarm_ticket_session(
        self,
        db: Session,
        *,
        ticket_id: str,
        memory_service: AgentMemoryService | None = None,
        solution_memory: SolutionMemoryService | None = None,
        reason: str = "ticket_ready",
        activate: bool = False,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> AgentChatSession | None:
        """Analyze a routed or follow-up ticket before the agent opens it and store its action brief."""
        ticket = db.get(Ticket, ticket_id)
        if ticket is None:
            return None

        session = self.ensure_ticket_session(db, ticket=ticket, activate=activate)
        session.prewarm_status = "refreshing"
        db.flush()
        dept = db.get(Department, ticket.department_id) if ticket.department_id else None

        trace = self.tools.trace_ticket_e2e(
            db,
            organization_id=ticket.organization_id,
            ticket_id=ticket.id,
            viewer_agent_id=None,
        ) or {}

        query_text = " ".join(
            part
            for part in [
                ticket.complaint_category or "",
                ticket.summary or "",
                ticket.customer_request or "",
                (ticket.transcript or "")[:500],
            ]
            if part
        )
        kb_hits: dict[str, Any] = {"playbooks": [], "antipatterns": []}
        if solution_memory is not None:
            try:
                kb_hits = self.tools.search_solution_knowledge(
                    db,
                    organization_id=ticket.organization_id,
                    solution_memory=solution_memory,
                    query_text=query_text,
                    category=ticket.complaint_category,
                    top_playbooks=3,
                    top_antipatterns=2,
                )
            except Exception as exc:
                logger.warning("Solution KB search failed during prewarm for %s: %s", ticket.id, exc)
            finally:
                if self.low_memory_mode:
                    self._unload_embedder(solution_memory, memory_service)

        playbooks = list(kb_hits.get("playbooks") or [])
        antipatterns = list(kb_hits.get("antipatterns") or [])
        is_retry = bool(
            reason == "follow_up_retry"
            or ticket.status == "follow_up"
            or (int(ticket.callback_attempts_count or 0) > 0 and ticket.status not in ("resolved", "closed"))
        )

        brief_out: CopilotBriefOutput
        llm_payload = {
            "mode": "follow_up_retry" if is_retry else "initial_prewarm",
            "department": (
                {
                    "slug": dept.slug,
                    "name_en": dept.name_en,
                    "is_technical": dept.is_technical,
                    "context": dept.agent_context_prompt,
                }
                if dept is not None
                else None
            ),
            "ticket": {
                "ticket_id": ticket.id,
                "status": ticket.status,
                "category": ticket.complaint_category,
                "urgency": ticket.complaint_urgency,
                "customer_state": ticket.customer_state,
                "churn_risk": ticket.churn_risk,
                "summary": ticket.summary,
                "customer_request": ticket.customer_request,
                "transcript": (ticket.transcript or "")[:1200],
                "callback_attempts_count": ticket.callback_attempts_count,
            },
            "previous_callback_calls": trace.get("callback_calls", [])[-3:],
            "matched_playbooks": playbooks,
            "failure_antipatterns": antipatterns,
        }

        if self.enabled or self.chat_override is not None:
            try:
                raw_json = self._call_ollama_chat(
                    [
                        {"role": "system", "content": PREWARM_SYSTEM_PROMPT},
                        {"role": "user", "content": json.dumps(llm_payload, ensure_ascii=False)},
                    ],
                    json_schema=CopilotBriefOutput.model_json_schema(),
                    num_predict=600,
                )
                parsed_dict = sanitize_nested_strings(_extract_json_dict(raw_json))
                brief_out = CopilotBriefOutput.model_validate(parsed_dict)
                if not brief_out.intro or (not brief_out.questions and not brief_out.steps):
                    raise ValueError("Copilot brief output missing intro/questions/steps")
            except Exception as exc:
                logger.warning("Copilot brief LLM fallback for ticket %s: %s", ticket.id, exc)
                brief_out = self._fallback_brief(
                    ticket=ticket,
                    trace=trace,
                    playbooks=playbooks,
                    antipatterns=antipatterns,
                    is_retry=is_retry,
                )
        else:
            brief_out = self._fallback_brief(
                ticket=ticket,
                trace=trace,
                playbooks=playbooks,
                antipatterns=antipatterns,
                is_retry=is_retry,
            )

        citations: list[dict[str, Any]] = [
            {
                "type": p.get("memory_type", "solved_playbook"),
                "memory_id": p.get("memory_id"),
                "source_ticket_id": p.get("source_ticket_id"),
                "source_call_id": p.get("source_call_id"),
                "similarity": p.get("similarity"),
                "label": p.get("problem_signature"),
            }
            for p in (playbooks[:3] + antipatterns[:2])
        ]

        brief_dict = {
            **brief_out.model_dump(),
            "mode": "retry_brief" if is_retry else "prewarm_brief",
            "matched_playbooks": playbooks,
            "antipatterns": antipatterns,
            "ticket_snapshot": {
                "ticket_id": ticket.id,
                "status": ticket.status,
                "category": ticket.complaint_category,
                "urgency": ticket.complaint_urgency,
                "customer_state": ticket.customer_state,
                "callback_attempts_count": ticket.callback_attempts_count,
            },
        }
        session.brief_json = brief_dict
        session.prewarm_status = "ready"
        now = _utcnow()
        session.last_message_at = now

        msg_kind = "retry_brief" if is_retry else "prewarm_brief"
        message_text = brief_out.narrative_summary or (
            f"{brief_out.intro}\n\n"
            + ("الأسئلة المقترحة:\n- " + "\n- ".join(brief_out.questions) if brief_out.questions else "")
        )

        # Avoid duplicate initial prewarm messages if retried idempotently; always append retry_brief
        existing_initial = None
        if msg_kind == "prewarm_brief":
            existing_initial = db.scalar(
                select(AgentChatMessage).where(
                    AgentChatMessage.session_id == session.id,
                    AgentChatMessage.message_kind == "prewarm_brief",
                )
            )
        if existing_initial is not None:
            existing_initial.content = message_text
            existing_initial.structured_json = brief_dict
            existing_initial.citations_json = citations
        else:
            db.add(
                AgentChatMessage(
                    session_id=session.id,
                    organization_id=ticket.organization_id,
                    role="assistant",
                    message_kind=msg_kind,
                    content=message_text,
                    structured_json=brief_dict,
                    citations_json=citations,
                )
            )
            session.unread_count = int(session.unread_count or 0) + 1

        db.commit()
        db.refresh(session)

        if on_update is not None:
            on_update(
                {
                    "type": "agent_session_ready",
                    "organization_id": ticket.organization_id,
                    "session_id": session.id,
                    "ticket_id": ticket.id,
                    "assigned_agent_id": ticket.assigned_agent_id,
                    "owner_user_id": session.owner_user_id,
                    "prewarm_status": session.prewarm_status,
                    "reason": reason,
                    "unread_count": session.unread_count,
                }
            )
        return session

    def _build_read_only_chat_context(
        self,
        db: Session,
        *,
        session: AgentChatSession,
        viewer_agent_id: str | None,
        viewer_role: str = "agent",
        viewer_department_id: str | None = None,
        user_query: str,
        solution_memory: SolutionMemoryService | None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        persona = resolve_agent_persona(role=viewer_role)
        dept_filter = viewer_department_id if viewer_role == "supervisor" else None
        context: dict[str, Any] = {
            "session_type": session.session_type,
            "session_status": session.status,
            "persona": persona,
            "workload_pulse": self.tools.get_workload_pulse(
                db,
                organization_id=session.organization_id,
                agent_id=viewer_agent_id,
                department_id=dept_filter,
            ),
        }
        citations: list[dict[str, Any]] = []

        if viewer_role in ("admin", "supervisor"):
            if isinstance(context.get("workload_pulse"), dict):
                context["workload_pulse"] = {
                    k: v for k, v in context["workload_pulse"].items() if k != "agents"
                }
            full_wf = self.tools.get_workforce_overview(
                db,
                organization_id=session.organization_id,
                department_id=dept_filter,
            )
            context["workforce_overview"] = {
                "scope": full_wf["scope"],
                "department_count": full_wf["department_count"],
                "employee_count": full_wf["employee_count"],
                "total_open_tickets": full_wf["total_open_tickets"],
                "total_overdue_open": full_wf["total_overdue_open"],
                "total_assigned_today": full_wf["total_assigned_today"],
                "total_resolved_today": full_wf["total_resolved_today"],
                "departments": [
                    {
                        "slug": d["slug"],
                        "name_en": d["name_en"],
                        "open_tickets": d["open_tickets"],
                        "overdue_count": d["overdue_count"],
                        "assigned_today": d["assigned_today"],
                        "resolved_today": d["resolved_today"],
                        "sla_compliance_rate": d["sla_compliance_rate"],
                        "avg_performance_score": d["avg_performance_score"],
                    }
                    for d in full_wf["departments"]
                ],
                "employees": [
                    {
                        "employee_code": e["employee_code"],
                        "name": e["name"],
                        "department": e["department_slug"],
                        "assigned_today": e["assigned_today"],
                        "resolved_today": e["resolved_today"],
                        "open_unresolved": e["open_unresolved"],
                        "avg_attempts_to_resolve": e["avg_attempts_to_resolve"],
                        "avg_response_seconds": e["avg_response_seconds"],
                        "overdue_open_count": e["overdue_open_count"],
                        "delay_rate": e["delay_rate"],
                        "performance_score": e["performance_score"],
                        "rating_grade": e["rating_grade"],
                    }
                    for e in full_wf["employees"]
                ],
            }
            matched_emps = self.tools.find_employee_metrics(
                db,
                organization_id=session.organization_id,
                query_text=user_query,
                department_id=dept_filter,
            )
            if matched_emps:
                context["matched_employees"] = [
                    {
                        "employee_code": e["employee_code"],
                        "name": e["name"],
                        "job_title": e["job_title"],
                        "shift": e["shift"],
                        "assigned_today": e["assigned_today"],
                        "resolved_today": e["resolved_today"],
                        "open_unresolved": e["open_unresolved"],
                        "avg_attempts_to_resolve": e["avg_attempts_to_resolve"],
                        "fcr_rate": e["fcr_rate"],
                        "avg_response_seconds": e["avg_response_seconds"],
                        "overdue_tickets_count": e["overdue_tickets_count"],
                        "sla_compliance_rate": e["sla_compliance_rate"],
                        "delay_rate": e["delay_rate"],
                        "performance_score": e["performance_score"],
                        "rating_grade": e["rating_grade"],
                        "ticket_sla_breakdown": e["ticket_sla_breakdown"][:3],
                    }
                    for e in matched_emps
                ]

        target_ticket_id = session.ticket_id
        if target_ticket_id is None and viewer_role != "admin":
            match = _UUID_RE.search(user_query or "")
            if match:
                cand_id = match.group(0)
                call_hit = self.tools.get_callback_call_details(
                    db,
                    organization_id=session.organization_id,
                    call_id=cand_id,
                    viewer_agent_id=viewer_agent_id,
                    viewer_department_id=dept_filter,
                )
                if call_hit is not None:
                    context["inspected_callback_call"] = call_hit
                    target_ticket_id = str(call_hit["ticket_id"])
                else:
                    target_ticket_id = cand_id

        category_hint: str | None = None
        if target_ticket_id is not None and viewer_role != "admin":
            trace = self.tools.trace_ticket_e2e(
                db,
                organization_id=session.organization_id,
                ticket_id=target_ticket_id,
                viewer_agent_id=viewer_agent_id,
                viewer_department_id=dept_filter,
            )
            if trace is not None:
                context["ticket_e2e_trace"] = trace
                category_hint = trace.get("complaint_category")
                citations.append(
                    {
                        "type": "ticket_trace",
                        "source_ticket_id": target_ticket_id,
                        "label": f"Ticket #{target_ticket_id[:8]} ({trace.get('status')})",
                    }
                )

        if session.brief_json:
            context["prewarmed_brief"] = session.brief_json

        if solution_memory is not None and viewer_role != "admin":
            try:
                kb_query = user_query
                if context.get("ticket_e2e_trace"):
                    tr = context["ticket_e2e_trace"]
                    kb_query = f"{user_query} {tr.get('complaint_category') or ''} {tr.get('summary') or ''}".strip()
                kb_res = self.tools.search_solution_knowledge(
                    db,
                    organization_id=session.organization_id,
                    solution_memory=solution_memory,
                    query_text=kb_query,
                    category=category_hint,
                    top_playbooks=3,
                    top_antipatterns=2,
                )
                context["solution_knowledge"] = kb_res
                for hit in (kb_res.get("playbooks") or [])[:2] + (kb_res.get("antipatterns") or [])[:1]:
                    citations.append(
                        {
                            "type": hit.get("memory_type", "solved_playbook"),
                            "memory_id": hit.get("memory_id"),
                            "source_ticket_id": hit.get("source_ticket_id"),
                            "source_call_id": hit.get("source_call_id"),
                            "similarity": hit.get("similarity"),
                            "label": hit.get("problem_signature"),
                        }
                    )
            except Exception as exc:
                logger.warning("Solution KB search failed in interactive chat: %s", exc)
            finally:
                if self.low_memory_mode:
                    self._unload_embedder(solution_memory, None)

        return context, citations

    @staticmethod
    def _fallback_chat_reply(
        *,
        user_query: str,
        context: dict[str, Any],
    ) -> str:
        pulse = context.get("workload_pulse") or {}
        trace = context.get("ticket_e2e_trace")
        wf = context.get("workforce_overview")
        matched_emps = context.get("matched_employees") or []
        kb = context.get("solution_knowledge") or {}
        playbooks = list(kb.get("playbooks") or [])
        antipatterns = list(kb.get("antipatterns") or [])

        parts: list[str] = []
        if matched_emps:
            for emp in matched_emps[:2]:
                parts.append(
                    f"الموظف {emp.get('name')} ({emp.get('employee_code') or '-'}): "
                    f"تذاكر اليوم {emp.get('assigned_today', 0)}, المحلولة اليوم {emp.get('resolved_today', 0)}, "
                    f"المفتوحة {emp.get('open_unresolved', 0)}, متوسط المحاولات {emp.get('avg_attempts_to_resolve') or '-'}, "
                    f"التأخير {emp.get('overdue_tickets_count', 0)}, التقييم {emp.get('performance_score') or '-'} ({emp.get('rating_grade')})."
                )
        elif wf is not None and trace is None:
            parts.append(
                f"ملخص الأداء ({wf.get('scope')}): {wf.get('employee_count', 0)} موظفين | "
                f"تذاكر اليوم {wf.get('total_assigned_today', 0)} | المحلولة اليوم {wf.get('total_resolved_today', 0)} | "
                f"المفتوحة {wf.get('total_open_tickets', 0)} | المتأخرة عن SLA {wf.get('total_overdue_open', 0)}."
            )
        if trace is not None:
            calls = trace.get("callback_calls") or []
            parts.append(
                f"ملخص التذكرة #{str(trace.get('ticket_id', ''))[:8]}: الحالة `{trace.get('status')}`, "
                f"التصنيف `{trace.get('complaint_category')}`, عدد مكالمات المتابعة: {len(calls)}."
            )
            if trace.get("summary"):
                parts.append(f"الشكوى: {trace['summary']}")
            if calls:
                last_call = calls[-1]
                parts.append(
                    f"آخر مكالمة (#{last_call.get('attempt_number')}, النتيجة: {last_call.get('outcome')}): "
                    f"{last_call.get('report_summary') or last_call.get('specialist_note') or 'تم التسجيل.'}"
                )
        if playbooks:
            top = playbooks[0]
            steps = "; ".join(list(top.get("resolution_steps") or [])[:3])
            parts.append(
                f"أقرب حل مجرب ({round(float(top.get('similarity', 0.0)) * 100)}%): "
                f"{top.get('problem_signature')}. الخطوات: {steps}"
            )
        if antipatterns:
            parts.append(f"تنبيه مهم: تجنب {antipatterns[0].get('what_to_avoid')}")
        if not parts:
            parts.append(
                f"نبض العمل الحالي ({pulse.get('scope', 'organization')}): "
                f"الحالات الحرجة المفتوحة {pulse.get('open_urgent_count', 0)}, "
                f"تحت المتابعة {pulse.get('follow_up_count', 0)}, "
                f"المحلولة {pulse.get('resolved_count', 0)}, "
                f"والدروس المتعلمة {pulse.get('learned_playbooks_count', 0)}."
            )
            if user_query:
                parts.append("اكتب رقم التذكرة أو اسألني عن أي موظف أو قسم وسأعرض لك التفاصيل الكاملة.")
        return "\n".join(parts)

    def send_user_message(
        self,
        db: Session,
        *,
        session: AgentChatSession,
        viewer_agent_id: str | None,
        viewer_role: str = "agent",
        viewer_department_id: str | None = None,
        content: str,
        images: list[str] | None = None,
        solution_memory: SolutionMemoryService | None = None,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[AgentChatMessage, AgentChatMessage]:
        """Persist a specialist/supervisor/admin chat prompt and produce a persona-grounded reply."""
        clean_content = (content or "").strip()
        if not clean_content:
            raise ValueError("Message content cannot be empty.")

        if session.session_type == "ticket" and not session.is_activated:
            session.is_activated = True

        user_msg = AgentChatMessage(
            session_id=session.id,
            organization_id=session.organization_id,
            role="user",
            message_kind="chat",
            content=clean_content,
            structured_json=None,
            citations_json=[],
        )
        db.add(user_msg)
        db.flush()

        history_rows = list(
            db.scalars(
                select(AgentChatMessage)
                .where(AgentChatMessage.session_id == session.id)
                .order_by(AgentChatMessage.created_at.desc())
                .limit(8)
            ).all()
        )
        history_rows.reverse()

        context, citations = self._build_read_only_chat_context(
            db,
            session=session,
            viewer_agent_id=viewer_agent_id,
            viewer_role=viewer_role,
            viewer_department_id=viewer_department_id,
            user_query=clean_content,
            solution_memory=solution_memory,
        )

        employee = db.get(Agent, viewer_agent_id) if viewer_agent_id else None
        resolved_dept_id = viewer_department_id or (employee.department_id if employee else None)
        dept = db.get(Department, resolved_dept_id) if resolved_dept_id else None
        persona = resolve_agent_persona(role=viewer_role, department_slug=dept.slug if dept else None)
        system_prompt = build_persona_system_prompt(persona=persona, department=dept, employee=employee)

        ctx_json = json.dumps(context, ensure_ascii=False, separators=(",", ":"))
        llm_messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {
                "role": "system",
                "content": "READ_ONLY_CONTEXT=" + ctx_json,
            },
        ]
        for msg in history_rows[:-1]:
            role = "assistant" if msg.role != "user" else "user"
            llm_messages.append({"role": role, "content": (msg.content or "")[:1000]})
        user_turn: dict[str, Any] = {"role": "user", "content": clean_content}
        clean_images = [img.split(",", 1)[-1].strip() for img in (images or []) if isinstance(img, str) and img.strip()][:2]
        if clean_images:
            user_turn["images"] = clean_images
        llm_messages.append(user_turn)

        reply_text: str
        if self.enabled or self.chat_override is not None:
            try:
                reply_text = self._call_ollama_chat(llm_messages, json_schema=None, num_predict=450)
                reply_text = sanitize_ar_en_text(reply_text)
                if not reply_text:
                    raise ValueError("Empty chat response from Ollama")
            except Exception as exc:
                logger.warning("Copilot interactive chat fallback for session %s: %s", session.id, exc)
                reply_text = self._fallback_chat_reply(user_query=clean_content, context=context)
        else:
            reply_text = self._fallback_chat_reply(user_query=clean_content, context=context)
        reply_text = sanitize_ar_en_text(reply_text)

        assistant_msg = AgentChatMessage(
            session_id=session.id,
            organization_id=session.organization_id,
            role="assistant",
            message_kind="chat",
            content=reply_text,
            structured_json=None,
            citations_json=citations,
        )
        db.add(assistant_msg)
        now = _utcnow()
        session.last_message_at = now
        session.unread_count = 0
        db.commit()
        db.refresh(user_msg)
        db.refresh(assistant_msg)

        if on_update is not None:
            on_update(
                {
                    "type": "agent_message_created",
                    "organization_id": session.organization_id,
                    "session_id": session.id,
                    "ticket_id": session.ticket_id,
                    "assigned_agent_id": session.owner_agent_id,
                    "owner_user_id": session.owner_user_id,
                    "message_id": assistant_msg.id,
                    "message_kind": assistant_msg.message_kind,
                }
            )
        return user_msg, assistant_msg

    def complete_ticket_session_with_farewell(
        self,
        db: Session,
        *,
        ticket_id: str,
        call_id: str | None = None,
        attempt_number: int = 1,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> AgentChatSession | None:
        """Close the ticket-specific copilot session with a warm farewell note once resolved."""
        ticket = db.get(Ticket, ticket_id)
        if ticket is None:
            return None

        session = self.ensure_ticket_session(db, ticket=ticket)
        already_completed = session.status == "completed" and any(
            m.message_kind == "farewell"
            for m in db.scalars(
                select(AgentChatMessage).where(AgentChatMessage.session_id == session.id)
            ).all()
        )
        now = _utcnow()
        session.status = "completed"
        session.prewarm_status = "ready"
        session.completed_at = session.completed_at or now
        if already_completed:
            db.commit()
            return session

        call_note = (
            f" وتم جدولة تفريغ وتحليل المكالمة رقم {attempt_number} لاستخلاص خطوات الحل في قاعدة المعرفة."
            if call_id
            else ""
        )
        farewell_text = (
            f"عمل رائع! تم حل التذكرة #{ticket.id[:8]} بنجاح بعد {max(1, attempt_number)} محاولة تواصل.{call_note}\n"
            "تم إغلاق هذه الجلسة الآن مع الاحتفاظ بسجل المحادثة بالكامل للمراجعة في أي وقت. بالتوفيق في التذاكر القادمة!"
        )
        farewell_msg = AgentChatMessage(
            session_id=session.id,
            organization_id=ticket.organization_id,
            role="assistant",
            message_kind="farewell",
            content=farewell_text,
            structured_json={"ticket_id": ticket.id, "call_id": call_id, "attempts": attempt_number},
            citations_json=[
                {"type": "ticket_trace", "source_ticket_id": ticket.id, "source_call_id": call_id}
            ]
            if call_id
            else [{"type": "ticket_trace", "source_ticket_id": ticket.id}],
        )
        db.add(farewell_msg)
        session.last_message_at = now
        session.unread_count = int(session.unread_count or 0) + 1
        db.commit()
        db.refresh(session)

        if on_update is not None:
            on_update(
                {
                    "type": "agent_session_ready",
                    "organization_id": ticket.organization_id,
                    "session_id": session.id,
                    "ticket_id": ticket.id,
                    "assigned_agent_id": ticket.assigned_agent_id,
                    "owner_user_id": session.owner_user_id,
                    "status": session.status,
                    "prewarm_status": session.prewarm_status,
                    "reason": "ticket_resolved",
                    "unread_count": session.unread_count,
                }
            )
            on_update(
                {
                    "type": "agent_message_created",
                    "organization_id": ticket.organization_id,
                    "session_id": session.id,
                    "ticket_id": ticket.id,
                    "assigned_agent_id": session.owner_agent_id,
                    "owner_user_id": session.owner_user_id,
                    "message_id": farewell_msg.id,
                    "message_kind": "farewell",
                }
            )
        return session
