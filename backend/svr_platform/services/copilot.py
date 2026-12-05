"""Specialist AI Copilot service: pre-warmed action briefs, follow-up retry briefs, interactive tool-grounded chat, and completion farewells."""

from __future__ import annotations

import csv
import io
import json
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Iterator, Literal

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
from .system_performance import compute_system_performance
from .transcript_gate import validate_loopback_url

logger = logging.getLogger("svr_platform.copilot")

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_SHORT_REF_RE = re.compile(r"#([0-9a-fA-F]{4,8})\b")
_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
_ARTIFACT_TRIGGER_RE = re.compile(
    r"\b(export|csv|download|report|file|excel|json|markdown|xlsx|sheet)\b|(?:تقرير|ملف|تصدير|شيت|اكسل|تحميل)",
    re.IGNORECASE,
)
_SYS_PERF_TRIGGER_RE = re.compile(
    r"\b(system|pipeline|e2e|latency|p95|p50|throughput|error|station|gold|benchmark)\b"
    r"|(?:النظام|المسار|زمن|السرعة|معدل الأخطاء|خطأ|أداء النظام|محطات)",
    re.IGNORECASE,
)
_EMP_TRIGGER_RE = re.compile(
    r"\b(employee|employees|specialist|specialists|agent|agents|team|rank|ranking|top|scorecard|scorecards|delay|overdue|workload|emp|net|bil|app|care)\b"
    r"|(?:موظف|موظفين|فريق|ترتيب|تأخير|أفضل|متأخر|ضغط العمل|أداء الموظفين)",
    re.IGNORECASE,
)
_DEPT_QUERY_RE = re.compile(
    r"\b(department|departments|workforce|overview|kpi|kpis|sla|compliance|compare|comparison|bottleneck|bottlenecks|daily brief|workload|summary|queue|all depts|network|billing|digital app|customer care)\b"
    r"|(?:اقسام|أقسام|قسم|الأقسام|مقارنة|ملخص اليوم|نظرة عامة|الوضع العام|الالتزام|المهلة|الشبكة|الفواتير|خدمة العملاء|أداء)",
    re.IGNORECASE,
)
_TICKET_QUERY_RE = re.compile(
    r"\b(ticket|tickets|case|cases|latest|newest|recent|arrived|follow.?up|voicemail|callback|caller|customer|subscriber)\b"
    r"|(?:تيكت|تكت|تذكرة|تذاكر|حالة|حالات|اخر|أخر|احدث|أحدث|وصلت|متابعة|بريد صوتي|مكالمة|عميل|مشترك)",
    re.IGNORECASE,
)
_LATEST_TICKET_RE = re.compile(
    r"\b(latest|newest|last|most recent|just arrived)\b|(?:اخر|أخر|احدث|أحدث|وصلت|جديدة)",
    re.IGNORECASE,
)

_PLANNER_TOOLS = (
    "get_recent_tickets",
    "trace_ticket_e2e",
    "get_workload_pulse",
    "get_workforce_overview",
    "get_employee_scorecards",
    "find_employee_metrics",
    "get_system_performance",
    "search_solution_knowledge",
    "generate_report_file",
)


def _detect_user_lang(text: str | None) -> Literal["ar", "en"]:
    return "ar" if _ARABIC_CHAR_RE.search(text or "") else "en"


def _should_generate_artifact(query: str | None) -> bool:
    return bool(_ARTIFACT_TRIGGER_RE.search(query or ""))


class _AgentToolPlan(BaseModel):
    """Structured tool-selection plan emitted by the local agent planner."""

    plan_summary: str = ""
    tools: list[str] = Field(default_factory=list)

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
    """You are Sada, the SadaOps AI assistant supporting an Egyptian Telecom support specialist, supervisor, or operations admin.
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
        keep_alive: str | int | None = None,
    ) -> str:
        if self.chat_override is not None:
            mode = "brief" if json_schema is not None else "chat"
            raw = self.chat_override(mode, messages, json_schema is not None)
            return sanitize_ar_en_text(strip_thinking_tags(str(raw or "")))
        if not self.enabled:
            raise RuntimeError("Ollama copilot is disabled in this environment.")

        effective_keep_alive: str | int = (
            keep_alive if keep_alive is not None else (0 if self.low_memory_mode else "2m")
        )
        attempt_msgs = [dict(m) for m in messages]
        last_clean = ""
        for attempt in range(2):
            req_body: dict[str, Any] = {
                "model": self.ollama_model,
                "messages": attempt_msgs,
                "stream": False,
                "think": False,
                "keep_alive": effective_keep_alive,
                "options": {
                    "temperature": 0.15 if json_schema is not None else 0.28,
                    "top_p": 0.9,
                    "num_predict": num_predict,
                    "num_ctx": 8192,
                    "repeat_penalty": 1.08,
                },
            }
            if json_schema is not None:
                req_body["format"] = json_schema
            with httpx.Client(
                timeout=httpx.Timeout(connect=10.0, read=max(240.0, self.timeout_s), write=30.0, pool=10.0)
            ) as client:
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

    def _release_ollama_vram(self) -> None:
        """Best-effort unload of the Ollama model when low-memory sequential mode is active."""
        if not self.low_memory_mode or not self.enabled or self.chat_override is not None:
            return
        try:
            with httpx.Client(timeout=3.0) as client:
                client.post(
                    f"{self.ollama_url}/api/chat",
                    json={"model": self.ollama_model, "messages": [], "keep_alive": 0},
                )
        except Exception as exc:
            logger.debug("Ollama VRAM unload skipped: %s", exc)

    @staticmethod
    def _collapse_for_strict_template(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Merge system blocks cleanly, trim context/history on overflow retry, keep alternating turns."""
        sys_parts: list[str] = []
        convo: list[dict[str, Any]] = []
        for m in messages:
            role = m.get("role")
            content = str(m.get("content") or "").strip()
            if role == "system":
                if content.startswith("READ_ONLY_CONTEXT=") and len(content) > 6000:
                    content = content[:6000] + "}"
                if content:
                    sys_parts.append(content)
            elif role in ("user", "assistant") and (content or m.get("images")):
                trimmed = content[:450]
                if convo and convo[-1]["role"] == role:
                    convo[-1] = {**convo[-1], "content": f"{convo[-1]['content']}\n{trimmed}".strip()}
                else:
                    item: dict[str, Any] = {"role": role, "content": trimmed}
                    if m.get("images"):
                        item["images"] = m["images"]
                    convo.append(item)
        # Keep only the latest user turn (plus at most 2 preceding turns) to stay well inside ctx window
        if len(convo) > 3:
            convo = convo[-3:]
        while convo and convo[0]["role"] == "assistant":
            convo.pop(0)
        collapsed: list[dict[str, Any]] = []
        if sys_parts:
            collapsed.append({"role": "system", "content": "\n\n".join(sys_parts)})
        collapsed.extend(convo)
        return collapsed

    def _stream_ollama_chat(
        self,
        messages: list[dict[str, Any]],
        *,
        num_predict: int = 850,
    ) -> Iterator[str]:
        """Yield clean text deltas from local Ollama chat stream (with retry on template errors)."""
        if self.chat_override is not None:
            raw = self.chat_override("chat", messages, False)
            clean = sanitize_ar_en_text(strip_thinking_tags(str(raw or "")))
            words = clean.split(" ")
            for i in range(0, len(words), 4):
                chunk = " ".join(words[i : i + 4])
                if i + 4 < len(words):
                    chunk += " "
                if chunk:
                    yield chunk
            return
        if not self.enabled:
            raise RuntimeError("Ollama copilot is disabled in this environment.")

        candidate_payloads = [
            [dict(m) for m in messages],
            self._collapse_for_strict_template(messages),
        ]
        stream_timeout = httpx.Timeout(connect=10.0, read=max(240.0, self.timeout_s), write=30.0, pool=10.0)
        last_exc: Exception | None = None

        for attempt_idx, attempt_messages in enumerate(candidate_payloads):
            req_body: dict[str, Any] = {
                "model": self.ollama_model,
                "messages": attempt_messages,
                "stream": True,
                "think": False,
                "keep_alive": 0 if self.low_memory_mode else "2m",
                "options": {
                    "temperature": 0.3,
                    "top_p": 0.9,
                    "num_predict": num_predict,
                    "num_ctx": 8192,
                    "repeat_penalty": 1.08,
                },
            }
            in_think = False
            pending = ""
            emitted_any = False
            try:
                with httpx.Client(timeout=stream_timeout) as client:
                    with client.stream("POST", f"{self.ollama_url}/api/chat", json=req_body) as resp:
                        if resp.status_code >= 400:
                            err_body = resp.read().decode("utf-8", "ignore")[:300]
                            logger.warning(
                                "Ollama stream attempt %d returned HTTP %s: %s",
                                attempt_idx + 1,
                                resp.status_code,
                                err_body,
                            )
                            resp.raise_for_status()
                        for line in resp.iter_lines():
                            if not line:
                                continue
                            try:
                                chunk_obj = json.loads(line)
                            except ValueError:
                                continue
                            delta = str((chunk_obj.get("message") or {}).get("content") or "")
                            if delta:
                                pending += delta
                                if not in_think and "<think" in pending.lower():
                                    in_think = True
                                if in_think:
                                    lower = pending.lower()
                                    end_idx = max(
                                        lower.find("</think>"),
                                        lower.find("</thinking>"),
                                        lower.find("</thought>"),
                                    )
                                    if end_idx != -1:
                                        gt = pending.find(">", end_idx)
                                        pending = pending[gt + 1 :] if gt != -1 else ""
                                        in_think = False
                                    else:
                                        continue
                                if "<" in pending:
                                    safe_prefix, pending = pending.split("<", 1)
                                    pending = "<" + pending
                                else:
                                    safe_prefix, pending = pending, ""
                                cleaned = (
                                    sanitize_ar_en_text(safe_prefix)
                                    if has_forbidden_script(safe_prefix)
                                    else safe_prefix
                                )
                                if cleaned:
                                    emitted_any = True
                                    yield cleaned
                            if chunk_obj.get("done"):
                                break
                if pending and not in_think:
                    cleaned = strip_thinking_tags(pending)
                    if has_forbidden_script(cleaned):
                        cleaned = sanitize_ar_en_text(cleaned)
                    if cleaned:
                        yield cleaned
                return
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if emitted_any or attempt_idx >= len(candidate_payloads) - 1:
                    raise
            except Exception as exc:
                last_exc = exc
                raise
        if last_exc is not None:
            raise last_exc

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
                intro = "أهلاً بحضرتك، أنا معاك من فريق الدعم المختص وبعتذر جداً لحضرتك على الإزعاج. خلينا نراجع المشكلة سوا دلوقتي ونوصل لحل نهائي."
            else:
                intro = "أهلاً بحضرتك من فريق الدعم المختص، بنتابع معاك بخصوص الرسالة الصوتية اللي بعتها عشان نحل الموضوع في أسرع وقت."
            questions = [
                "ممكن توضح لي المشكلة بدأت إمتى بالظبط وهل مستمرة طول اليوم ولا في أوقات معينة؟",
                "هل جربت أي خطوات من جانبك زي قفل وفتح الجهاز أو مراجعة التطبيق قبل المكالمة؟",
                "هل المشكلة بتظهر في مكان معين بس ولا في كل الأماكن؟",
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
            f"{'متابعة محاولة سابقة' if is_retry else 'تجهيز ما قبل المكالمة'} للتذكرة #{ticket.id[:8]} ({category}).\n"
            f"- **الافتتاحية المقترحة:** {intro}\n"
            f"- جاهز معاك **{len(questions)}** أسئلة تشخيص و**{len(steps)}** خطوات حل بالأسفل."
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

    @staticmethod
    def _generate_report_artifacts(
        *,
        user_query: str,
        viewer_role: str,
        context: dict[str, Any],
        lang: Literal["ar", "en"],
    ) -> list[dict[str, Any]]:
        """Generate real downloadable CSV / Markdown / JSON files grounded in live context."""
        if not _should_generate_artifact(user_query):
            return []

        q_low = (user_query or "").lower()
        explicit_csv = any(k in q_low for k in ("csv", "excel", "sheet", "شيت", "اكسل"))
        wants_json = "json" in q_low and not explicit_csv
        wants_md = ("markdown" in q_low or "brief" in q_low or "summary" in q_low or "trace" in q_low) and not explicit_csv
        wants_csv = explicit_csv or not (wants_json or wants_md)

        wf = context.get("workforce_overview")
        sys_perf = context.get("system_performance")
        trace = context.get("ticket_e2e_trace")
        pulse = context.get("workload_pulse") or {}

        artifacts: list[dict[str, Any]] = []

        if trace is not None and (wants_md or viewer_role == "agent"):
            tid_short = str(trace.get("ticket_id", ""))[:8].upper()
            lines = [
                f"# Ticket Trace Report #{tid_short}",
                "",
                f"- **Status:** {trace.get('status')}",
                f"- **Category:** {trace.get('complaint_category')}",
                f"- **Urgency:** {trace.get('complaint_urgency')}",
                f"- **Customer State:** {trace.get('customer_state')}",
                f"- **SLA Remaining (s):** {trace.get('sla_remaining_seconds')}",
                f"- **Summary:** {trace.get('summary') or '-'}",
                "",
                "## Pipeline Timeline",
            ]
            for st in trace.get("timeline") or []:
                lines.append(f"- **{st.get('stage')}** ({st.get('timestamp') or '-'}): {st.get('detail')}")
            content = "\n".join(lines) + "\n"
            artifacts.append(
                {
                    "id": str(uuid.uuid4()),
                    "filename": f"ticket_{tid_short.lower()}_trace.md",
                    "mime_type": "text/markdown",
                    "title": (f"تقرير مسار التذكرة #{tid_short}" if lang == "ar" else f"Ticket Trace #{tid_short}"),
                    "size_bytes": len(content.encode("utf-8")),
                    "content": content,
                }
            )
            return artifacts

        if wants_json:
            payload = {
                "generated_at": _utcnow().isoformat(),
                "role": viewer_role,
                "system_performance": sys_perf,
                "workforce_overview": wf,
                "workload_pulse": pulse,
            }
            content = json.dumps(payload, ensure_ascii=False, indent=2)
            artifacts.append(
                {
                    "id": str(uuid.uuid4()),
                    "filename": "svr_operations_export.json",
                    "mime_type": "application/json",
                    "title": ("بيانات التشغيل JSON" if lang == "ar" else "SVR Operations Export (JSON)"),
                    "size_bytes": len(content.encode("utf-8")),
                    "content": content,
                }
            )
            return artifacts

        if wants_md and sys_perf is not None and viewer_role == "admin":
            lat = sys_perf.get("e2e_latency_ms") or {}
            e2e_pct = round(float(sys_perf.get("end_to_end_success_rate", 1.0)) * 100.0, 1)
            lines = [
                "# SadaOps System Performance & E2E Report",
                "",
                f"- **End-to-End Direct Success Rate:** {e2e_pct}%",
                f"- **Total Tickets Processed:** {sys_perf.get('total_tickets', 0)}",
                f"- **E2E Latency p95 / p50:** {lat.get('p95', 0)} ms / {lat.get('p50', 0)} ms",
                f"- **Pipeline Error Rate:** {round(float(sys_perf.get('error_rate', 0.0)) * 100.0, 2)}%",
                "",
                "## Pipeline Stations",
                "| Station | Mean (ms) | p95 (ms) | Samples |",
                "|---|---:|---:|---:|",
            ]
            for st in sys_perf.get("stations") or []:
                lines.append(
                    f"| {st.get('label_en')} | {st.get('mean_ms', 0)} | {st.get('p95_ms', 0)} | {st.get('sample_count', 0)} |"
                )
            content = "\n".join(lines) + "\n"
            artifacts.append(
                {
                    "id": str(uuid.uuid4()),
                    "filename": "svr_system_performance_brief.md",
                    "mime_type": "text/markdown",
                    "title": ("ملخص أداء النظام" if lang == "ar" else "System Performance Brief"),
                    "size_bytes": len(content.encode("utf-8")),
                    "content": content,
                }
            )
            return artifacts

        if wants_csv and wf is not None:
            buf = io.StringIO()
            writer = csv.writer(buf)
            if viewer_role == "admin" and not any(k in q_low for k in ("employee", "specialist", "موظف", "فريق")):
                writer.writerow(["Department", "Slug", "Open Tickets", "Overdue", "Assigned Today", "Resolved Today", "On-Time SLA %", "Score %"])
                for d in wf.get("departments") or []:
                    sla_pct = round(float(d.get("sla_compliance_rate") or 0.0) * 100.0, 1)
                    score = d.get("performance_score") or d.get("avg_performance_score") or ""
                    writer.writerow(
                        [
                            d.get("name_en"),
                            d.get("slug"),
                            d.get("open_tickets", 0),
                            d.get("overdue_count", 0),
                            d.get("assigned_today", 0),
                            d.get("resolved_today", 0),
                            sla_pct,
                            score,
                        ]
                    )
                fname = "departments_performance_report.csv"
                title = "تقرير أداء الأقسام الأربعة" if lang == "ar" else "Departments Performance Report"
            else:
                writer.writerow(["Code", "Name", "Department", "Assigned Today", "Resolved Today", "Open", "Overdue", "Score %", "Grade"])
                for e in wf.get("employees") or []:
                    writer.writerow(
                        [
                            e.get("employee_code") or "",
                            e.get("name") or "",
                            e.get("department") or "",
                            e.get("assigned_today", 0),
                            e.get("resolved_today", 0),
                            e.get("open_unresolved", 0),
                            e.get("overdue_open_count", 0),
                            e.get("performance_score") or "",
                            e.get("rating_grade") or "",
                        ]
                    )
                fname = "team_scorecards_report.csv"
                title = "تقرير تقييم الموظفين" if lang == "ar" else "Team Scorecards Report"
            content = buf.getvalue()
            artifacts.append(
                {
                    "id": str(uuid.uuid4()),
                    "filename": fname,
                    "mime_type": "text/csv",
                    "title": title,
                    "size_bytes": len(content.encode("utf-8")),
                    "content": content,
                }
            )
            return artifacts

        # Specialist queue summary CSV fallback
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Open Urgent", pulse.get("open_urgent_count", 0)])
        writer.writerow(["Needs Follow-Up", pulse.get("follow_up_count", 0)])
        writer.writerow(["Resolved", pulse.get("resolved_count", 0)])
        writer.writerow(["Learned Playbooks", pulse.get("learned_playbooks_count", 0)])
        content = buf.getvalue()
        artifacts.append(
            {
                "id": str(uuid.uuid4()),
                "filename": "my_queue_summary.csv",
                "mime_type": "text/csv",
                "title": ("ملخص قائمة العمل" if lang == "ar" else "Queue Summary Export"),
                "size_bytes": len(content.encode("utf-8")),
                "content": content,
            }
        )
        return artifacts

    @staticmethod
    def _select_tools_heuristic(
        *,
        user_query: str,
        viewer_role: str,
        session_ticket_id: str | None,
    ) -> set[str]:
        """Fast deterministic tool baseline merged with the LLM planner."""
        q = (user_query or "").strip()
        selected: set[str] = {"get_workload_pulse"}

        wants_artifact = _should_generate_artifact(q)
        if wants_artifact:
            selected.add("generate_report_file")

        has_uuid = bool(_UUID_RE.search(q))
        has_short_ref = bool(_SHORT_REF_RE.search(q))
        wants_ticket = bool(session_ticket_id) or has_uuid or has_short_ref or bool(_TICKET_QUERY_RE.search(q))
        if wants_ticket:
            selected.add("get_recent_tickets")
            if session_ticket_id or has_uuid or has_short_ref or _LATEST_TICKET_RE.search(q):
                selected.add("trace_ticket_e2e")
            if viewer_role != "admin":
                selected.add("search_solution_knowledge")

        if viewer_role == "admin" and (bool(_SYS_PERF_TRIGGER_RE.search(q)) or wants_artifact):
            selected.add("get_system_performance")

        if viewer_role in ("admin", "supervisor"):
            wants_emp = bool(_EMP_TRIGGER_RE.search(q))
            wants_dept = bool(_DEPT_QUERY_RE.search(q)) or wants_artifact
            if wants_emp:
                selected.update({"get_workforce_overview", "get_employee_scorecards", "find_employee_metrics"})
            elif wants_dept or not wants_ticket:
                selected.add("get_workforce_overview")
                if viewer_role == "supervisor":
                    selected.add("get_employee_scorecards")
        elif session_ticket_id or wants_ticket:
            selected.add("search_solution_knowledge")

        return selected

    def _plan_agent_tools(
        self,
        *,
        user_query: str,
        viewer_role: str,
        session_ticket_id: str | None,
        has_images: bool,
    ) -> tuple[set[str], str]:
        """Use the local LLM to plan which tools fit the user prompt, merged with safety anchors."""
        baseline = self._select_tools_heuristic(
            user_query=user_query,
            viewer_role=viewer_role,
            session_ticket_id=session_ticket_id,
        )
        if not self.enabled or self.chat_override is not None:
            return baseline, ""

        role_tools = (
            "get_recent_tickets, trace_ticket_e2e, get_workload_pulse, get_workforce_overview, "
            "get_employee_scorecards, find_employee_metrics, get_system_performance, generate_report_file"
            if viewer_role == "admin"
            else "get_recent_tickets, trace_ticket_e2e, get_workload_pulse, get_workforce_overview, "
            "get_employee_scorecards, find_employee_metrics, search_solution_knowledge, generate_report_file"
            if viewer_role == "supervisor"
            else "get_recent_tickets, trace_ticket_e2e, get_workload_pulse, search_solution_knowledge, generate_report_file"
        )
        planner_msgs = [
            {
                "role": "system",
                "content": (
                    "Pick ONLY the tools needed to answer the user's message cleanly. "
                    f"Available tools: {role_tools}. "
                    "Use get_recent_tickets + trace_ticket_e2e when asking about latest/recent/follow-up/specific tickets. "
                    "Use get_workforce_overview only when asking about departments/team/SLA performance. "
                    "Respond strictly with JSON matching the schema: "
                    '{"plan_summary":"short 4-8 word phrase in the SAME language as the user query (Egyptian Arabic if Arabic, English if English)","tools":["..."]}.'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"role={viewer_role}; ticket_chat={bool(session_ticket_id)}; "
                    f"has_images={has_images}; query={user_query}"
                ),
            },
        ]
        try:
            raw = self._call_ollama_chat(
                planner_msgs,
                json_schema=_AgentToolPlan.model_json_schema(),
                num_predict=110,
                keep_alive="90s",
            )
            plan = _AgentToolPlan.model_validate(_extract_json_dict(raw))
            llm_tools = {t for t in plan.tools if t in _PLANNER_TOOLS}
            if viewer_role != "admin":
                llm_tools.discard("get_system_performance")
            if viewer_role == "agent":
                llm_tools -= {"get_workforce_overview", "get_employee_scorecards", "find_employee_metrics"}
            combined = baseline | llm_tools
            return combined, sanitize_ar_en_text(plan.plan_summary)[:120]
        except Exception as exc:
            logger.debug("Agent planner fallback to deterministic tool router: %s", exc)
            return baseline, ""

    @staticmethod
    def _fallback_chat_reply(
        *,
        user_query: str,
        context: dict[str, Any],
        artifacts: list[dict[str, Any]] | None = None,
    ) -> str:
        lang = _detect_user_lang(user_query)
        pulse = context.get("workload_pulse") or {}
        trace = context.get("ticket_e2e_trace")
        routing_snap = context.get("latest_ticket_routing_snapshot")
        recent_tickets = context.get("recent_tickets") or []
        wf = context.get("workforce_overview")
        sys_perf = context.get("system_performance")
        matched_emps = context.get("matched_employees") or []
        kb = context.get("solution_knowledge") or {}
        playbooks = list(kb.get("playbooks") or [])
        antipatterns = list(kb.get("antipatterns") or [])

        lines: list[str] = []

        if trace is not None:
            calls = trace.get("callback_calls") or []
            short_id = str(trace.get("ticket_id", ""))[:8].upper()
            if lang == "ar":
                lines.append(f"**تفاصيل التذكرة #{short_id}:**")
                lines.append(
                    f"- **الحالة:** {trace.get('status')} | **التصنيف:** {trace.get('complaint_category')} | **المكالمات:** {len(calls)}"
                )
                if trace.get("assigned_agent_name"):
                    lines.append(f"- **الموظف المسؤول:** {trace['assigned_agent_name']}")
                if trace.get("summary"):
                    lines.append(f"- **الملخص:** {trace['summary']}")
                if calls:
                    last_call = calls[-1]
                    lines.append(
                        f"- **آخر مكالمة (#{last_call.get('attempt_number')} - {last_call.get('outcome')}):** "
                        f"{last_call.get('report_summary') or last_call.get('specialist_note') or 'متسجلة وجاهزة.'}"
                    )
            else:
                lines.append(f"**Ticket Details #{short_id}:**")
                lines.append(
                    f"- **Status:** {trace.get('status')} | **Category:** {trace.get('complaint_category')} | **Callbacks:** {len(calls)}"
                )
                if trace.get("assigned_agent_name"):
                    lines.append(f"- **Assigned Specialist:** {trace['assigned_agent_name']}")
                if trace.get("summary"):
                    lines.append(f"- **Summary:** {trace['summary']}")
                if calls:
                    last_call = calls[-1]
                    lines.append(
                        f"- **Latest Call (#{last_call.get('attempt_number')} - {last_call.get('outcome')}):** "
                        f"{last_call.get('report_summary') or last_call.get('specialist_note') or 'Recorded.'}"
                    )
        elif routing_snap is not None:
            if lang == "ar":
                lines.append(f"**متابعة التذكرة {routing_snap.get('ticket_ref')}:**")
                lines.append(
                    f"- **القسم:** {routing_snap.get('department') or '-'} | **المسؤول:** {routing_snap.get('assigned_agent_name') or 'لم يتم التعيين'}"
                )
                lines.append(
                    f"- **الحالة:** {routing_snap.get('status')} | **الأولوية:** {routing_snap.get('queue_priority')} | **SLA متأخرة:** {'نعم' if routing_snap.get('sla_is_overdue') else 'لا'}"
                )
                if routing_snap.get("summary"):
                    lines.append(f"- **ملخص الشكوى:** {routing_snap['summary']}")
            else:
                lines.append(f"**Ticket Follow-Up {routing_snap.get('ticket_ref')}:**")
                lines.append(
                    f"- **Department:** {routing_snap.get('department') or '-'} | **Owner:** {routing_snap.get('assigned_agent_name') or 'Unassigned'}"
                )
                lines.append(
                    f"- **Status:** {routing_snap.get('status')} | **Priority:** {routing_snap.get('queue_priority')} | **Overdue SLA:** {'Yes' if routing_snap.get('sla_is_overdue') else 'No'}"
                )
                if routing_snap.get("summary"):
                    lines.append(f"- **Summary:** {routing_snap['summary']}")
        elif recent_tickets:
            lines.append("**أحدث التذاكر الواصلة:**" if lang == "ar" else "**Latest Arrived Tickets:**")
            for tk in recent_tickets[:5]:
                owner = tk.get("assigned_agent_name") or ("غير معين" if lang == "ar" else "Unassigned")
                lines.append(
                    f"- **{tk.get('ticket_ref')}** ({tk.get('department') or tk.get('complaint_category')}) "
                    f"- {tk.get('status')} - {owner}: {tk.get('summary') or '-'}"
                )

        if sys_perf is not None and not matched_emps:
            e2e = round(float(sys_perf.get("end_to_end_success_rate", 1.0)) * 100.0, 1)
            lat = sys_perf.get("e2e_latency_ms") or {}
            err_pct = round(float(sys_perf.get("error_rate", 0.0)) * 100.0, 1)
            if lang == "ar":
                lines.append("**حالة مسار النظام دلوقتي:**")
                lines.append(f"- **نسبة التوجيه المباشر الناجح (E2E):** {e2e}%")
                lines.append(f"- **إجمالي التذاكر المعالجة:** {sys_perf.get('total_tickets', 0)}")
                lines.append(f"- **زمن الاستجابة p95:** {round(float(lat.get('p95', 0)) / 1000.0, 2)} ثانية | **نسبة الأخطاء:** {err_pct}%")
            else:
                lines.append("**System Pipeline Health:**")
                lines.append(f"- **Straight-Through E2E Success Rate:** {e2e}%")
                lines.append(f"- **Total Tickets Processed:** {sys_perf.get('total_tickets', 0)}")
                lines.append(f"- **E2E Latency (p95):** {round(float(lat.get('p95', 0)) / 1000.0, 2)}s | **Error Rate:** {err_pct}%")

        if matched_emps:
            for emp in matched_emps[:3]:
                if lang == "ar":
                    lines.append(f"**{emp.get('name')} ({emp.get('employee_code') or '-'}):**")
                    lines.append(
                        f"- **تذاكر اليوم:** {emp.get('assigned_today', 0)} | **المحلولة اليوم:** {emp.get('resolved_today', 0)} | **المفتوحة:** {emp.get('open_unresolved', 0)}"
                    )
                    lines.append(
                        f"- **المتأخرات:** {emp.get('overdue_tickets_count', 0)} | **التقييم:** {emp.get('performance_score') or '-'}% ({emp.get('rating_grade')})"
                    )
                else:
                    lines.append(f"**{emp.get('name')} ({emp.get('employee_code') or '-'}):**")
                    lines.append(
                        f"- **Today:** {emp.get('assigned_today', 0)} assigned, {emp.get('resolved_today', 0)} solved, {emp.get('open_unresolved', 0)} open"
                    )
                    lines.append(
                        f"- **Overdue:** {emp.get('overdue_tickets_count', 0)} | **Score:** {emp.get('performance_score') or '-'}% ({emp.get('rating_grade')})"
                    )
        elif wf is not None and not lines:
            if lang == "ar":
                lines.append("**ملخص أداء الأقسام والفرق:**")
                lines.append(
                    f"- **حالات اليوم:** {wf.get('total_assigned_today', 0)} | **المحلولة اليوم:** {wf.get('total_resolved_today', 0)}"
                )
                lines.append(
                    f"- **التذاكر المفتوحة:** {wf.get('total_open_tickets', 0)} | **المتأخرة عن المهلة:** {wf.get('total_overdue_open', 0)}"
                )
                for d in (wf.get("departments") or [])[:4]:
                    sla_pct = round(float(d.get("sla_compliance_rate") or 0.0) * 100.0, 1)
                    lines.append(
                        f"- **{d.get('name_en')}:** {d.get('open_tickets', 0)} مفتوحة، {d.get('overdue_count', 0)} متأخرة، الالتزام {sla_pct}%"
                    )
            else:
                lines.append("**Workforce & Department Summary:**")
                lines.append(
                    f"- **Today:** {wf.get('total_assigned_today', 0)} assigned, {wf.get('total_resolved_today', 0)} solved"
                )
                lines.append(
                    f"- **Open Queue:** {wf.get('total_open_tickets', 0)} open, {wf.get('total_overdue_open', 0)} overdue SLA"
                )
                for d in (wf.get("departments") or [])[:4]:
                    sla_pct = round(float(d.get("sla_compliance_rate") or 0.0) * 100.0, 1)
                    lines.append(
                        f"- **{d.get('name_en')}:** {d.get('open_tickets', 0)} open, {d.get('overdue_count', 0)} overdue, SLA {sla_pct}%"
                    )

        if playbooks:
            top = playbooks[0]
            steps = "; ".join(list(top.get("resolution_steps") or [])[:3])
            if lang == "ar":
                lines.append(f"- **أنسب حل مجرب ({round(float(top.get('similarity', 0.0)) * 100)}%):** {top.get('problem_signature')}")
                if steps:
                    lines.append(f"- **الخطوات المقترحة:** {steps}")
            else:
                lines.append(f"- **Matched Playbook ({round(float(top.get('similarity', 0.0)) * 100)}%):** {top.get('problem_signature')}")
                if steps:
                    lines.append(f"- **Steps:** {steps}")
        if antipatterns:
            avoid = antipatterns[0].get("what_to_avoid")
            if avoid:
                lines.append(
                    f"- **تنبيه مهم:** تجنب {avoid}" if lang == "ar" else f"- **Warning:** Avoid {avoid}"
                )

        if not lines:
            if lang == "ar":
                lines.append("**الوضع الحالي في قائمة العمل:**")
                lines.append(f"- **حالات حرجة مفتوحة:** {pulse.get('open_urgent_count', 0)}")
                lines.append(f"- **تحت المتابعة:** {pulse.get('follow_up_count', 0)}")
                lines.append(f"- **الحالات المحلولة:** {pulse.get('resolved_count', 0)}")
                lines.append(f"- **دليل الحلول المتاح:** {pulse.get('learned_playbooks_count', 0)}")
                lines.append("\nلو حابب تراجع حالة معينة أو أداء موظف أو قسم، اكتب اسمه أو رقمه وهجيبلك التفاصيل فوراً.")
            else:
                lines.append("**Current Queue Snapshot:**")
                lines.append(f"- **Open Urgent:** {pulse.get('open_urgent_count', 0)}")
                lines.append(f"- **Needs Follow-Up:** {pulse.get('follow_up_count', 0)}")
                lines.append(f"- **Resolved:** {pulse.get('resolved_count', 0)}")
                lines.append(f"- **Saved Playbooks:** {pulse.get('learned_playbooks_count', 0)}")
                lines.append("\nAsk about a department, specialist name, case ID, or request a report file anytime.")

        if artifacts:
            names = ", ".join(a.get("filename", "report") for a in artifacts)
            lines.append("")
            lines.append(
                f"جهزتلك الملف للتحميل تحت الرد: `{names}`." if lang == "ar" else f"Prepared your downloadable file below: `{names}`."
            )
        return "\n".join(lines)

    def _run_agent_workflow(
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
    ) -> Iterator[dict[str, Any]]:
        """Execute multi-step reasoning + selective read-only tools + streamed synthesis."""
        clean_content = (content or "").strip()
        if not clean_content:
            raise ValueError("Message content cannot be empty.")

        started_t = time.perf_counter()
        user_lang = _detect_user_lang(clean_content)
        is_ar_q = user_lang == "ar"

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
        db.refresh(user_msg)

        yield {
            "type": "user_message",
            "message": {
                "id": user_msg.id,
                "session_id": user_msg.session_id,
                "role": user_msg.role,
                "message_kind": user_msg.message_kind,
                "content": user_msg.content,
                "structured_json": None,
                "citations": [],
                "created_at": user_msg.created_at.isoformat(),
            },
        }

        steps_trace: list[dict[str, Any]] = []
        citations: list[dict[str, Any]] = []
        dept_filter = viewer_department_id if viewer_role == "supervisor" else None
        persona = resolve_agent_persona(role=viewer_role)

        # Step 1: Agentic planning & dynamic tool selection
        s1_t = time.perf_counter()
        s1 = {
            "id": "plan",
            "kind": "thinking",
            "title": ("تحليل الطلب وتحديد الأدوات المناسبة" if is_ar_q else "Analyzing request and choosing tools"),
            "detail": "",
            "status": "running",
            "duration_ms": 0,
        }
        yield {"type": "step_start", "step": s1}

        selected_tools, plan_note = self._plan_agent_tools(
            user_query=clean_content,
            viewer_role=viewer_role,
            session_ticket_id=session.ticket_id,
            has_images=bool(images),
        )
        wants_artifact = "generate_report_file" in selected_tools or _should_generate_artifact(clean_content)
        wants_sys_perf = viewer_role == "admin" and ("get_system_performance" in selected_tools)
        wants_emp = viewer_role in ("admin", "supervisor") and (
            "find_employee_metrics" in selected_tools or bool(_EMP_TRIGGER_RE.search(clean_content))
        )
        wants_workforce = viewer_role in ("admin", "supervisor") and (
            "get_workforce_overview" in selected_tools or wants_emp or wants_artifact
        )
        wants_employee_rows = "get_employee_scorecards" in selected_tools or wants_emp or wants_artifact

        s1_done = {
            **s1,
            "status": "done",
            "detail": plan_note or ", ".join(sorted(selected_tools)[:4]),
            "duration_ms": max(1, round((time.perf_counter() - s1_t) * 1000)),
        }
        steps_trace.append(s1_done)
        yield {"type": "step_done", "step": s1_done}

        context: dict[str, Any] = {
            "session_type": session.session_type,
            "session_status": session.status,
            "persona": persona,
            "requested_language": "egyptian_arabic" if is_ar_q else "english",
        }

        # Step 2: Live queue pulse
        s2_t = time.perf_counter()
        s2 = {
            "id": "pulse",
            "kind": "tool",
            "title": ("فحص حالة قائمة العمل الحالية" if is_ar_q else "Checking live workload pulse"),
            "detail": "get_workload_pulse",
            "status": "running",
            "duration_ms": 0,
        }
        yield {"type": "step_start", "step": s2}
        pulse_data = self.tools.get_workload_pulse(
            db,
            organization_id=session.organization_id,
            agent_id=viewer_agent_id,
            department_id=dept_filter,
        )
        if viewer_role in ("admin", "supervisor") and isinstance(pulse_data, dict):
            pulse_data = {k: v for k, v in pulse_data.items() if k != "agents"}
        context["workload_pulse"] = pulse_data
        s2_done = {
            **s2,
            "status": "done",
            "detail": (
                f"عاجل: {pulse_data.get('open_urgent_count', 0)} · متابعة: {pulse_data.get('follow_up_count', 0)}"
                if is_ar_q
                else f"urgent={pulse_data.get('open_urgent_count', 0)}, follow_up={pulse_data.get('follow_up_count', 0)}"
            ),
            "duration_ms": max(1, round((time.perf_counter() - s2_t) * 1000)),
        }
        steps_trace.append(s2_done)
        yield {"type": "step_done", "step": s2_done}

        # Step 2b: Recent arrived tickets lookup when asked about latest/recent/numbered tickets
        recent_tickets: list[dict[str, Any]] = []
        short_ref_match = _SHORT_REF_RE.search(clean_content)
        short_ref_arg = short_ref_match.group(1) if short_ref_match else None
        if "get_recent_tickets" in selected_tools or short_ref_arg is not None:
            rt_t = time.perf_counter()
            rt_step = {
                "id": "recent_tickets",
                "kind": "tool",
                "title": ("جلب أحدث التذاكر الواصلة" if is_ar_q else "Fetching latest arrived tickets"),
                "detail": "list_recent_tickets",
                "status": "running",
                "duration_ms": 0,
            }
            yield {"type": "step_start", "step": rt_step}
            wants_all_tickets = any(
                k in clean_content.lower()
                for k in ("all", "repeat", "pattern", "common", "today", "كل", "متكرر", "أكتر مشكلة", "تكرر")
            )
            rt_limit = 15 if wants_all_tickets else 5
            recent_tickets = self.tools.list_recent_tickets(
                db,
                organization_id=session.organization_id,
                limit=rt_limit,
                urgent_only=("urgent" in clean_content.lower() or "عاجل" in clean_content or "حرجة" in clean_content),
                overdue_only=("overdue" in clean_content.lower() or "متأخر" in clean_content),
                short_ref=short_ref_arg,
                viewer_agent_id=viewer_agent_id if viewer_role == "agent" else None,
                viewer_department_id=dept_filter,
            )
            if short_ref_arg and not recent_tickets:
                recent_tickets = self.tools.list_recent_tickets(
                    db,
                    organization_id=session.organization_id,
                    limit=rt_limit,
                    viewer_agent_id=viewer_agent_id if viewer_role == "agent" else None,
                    viewer_department_id=dept_filter,
                )
            context["recent_tickets"] = recent_tickets
            if wants_all_tickets and recent_tickets:
                cat_counts: dict[str, int] = {}
                compact_recent: list[dict[str, Any]] = []
                for tk in recent_tickets:
                    cat = str(tk.get("complaint_category") or "other")
                    cat_counts[cat] = cat_counts.get(cat, 0) + 1
                    compact_recent.append(
                        {
                            "ticket_ref": tk.get("ticket_ref"),
                            "status": tk.get("status"),
                            "complaint_category": cat,
                            "queue_priority": tk.get("queue_priority"),
                            "sla_is_overdue": tk.get("sla_is_overdue"),
                            "summary": str(tk.get("summary") or "")[:90],
                        }
                    )
                context["recent_tickets"] = compact_recent
                context["ticket_category_counts"] = cat_counts
            if viewer_role == "agent" and isinstance(context.get("workload_pulse"), dict):
                # Avoid duplicating open ticket lists when recent_tickets already provides focused ticket rows
                context["workload_pulse"] = {
                    k: v for k, v in context["workload_pulse"].items() if k != "assigned_open_tickets"
                }
            rt_done = {
                **rt_step,
                "status": "done",
                "detail": (
                    f"{len(recent_tickets)} تذاكر (الأحدث {recent_tickets[0]['ticket_ref']})"
                    if recent_tickets and is_ar_q
                    else (
                        f"{len(recent_tickets)} ticket(s), newest {recent_tickets[0]['ticket_ref']}"
                        if recent_tickets
                        else ("لا توجد تذاكر مطابقة" if is_ar_q else "0 matching tickets")
                    )
                ),
                "duration_ms": max(1, round((time.perf_counter() - rt_t) * 1000)),
            }
            steps_trace.append(rt_done)
            yield {"type": "step_done", "step": rt_done}

        # Step 3 (Admin / Supervisor): Selective department & employee KPIs
        if wants_workforce:
            s3_t = time.perf_counter()
            s3 = {
                "id": "workforce",
                "kind": "tool",
                "title": ("مراجعة مؤشرات الأقسام والموظفين" if is_ar_q else "Loading department and specialist KPIs"),
                "detail": "get_workforce_overview",
                "status": "running",
                "duration_ms": 0,
            }
            yield {"type": "step_start", "step": s3}
            full_wf = self.tools.get_workforce_overview(
                db,
                organization_id=session.organization_id,
                department_id=dept_filter,
            )
            wf_payload: dict[str, Any] = {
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
                        "performance_score": d.get("performance_score"),
                    }
                    for d in full_wf["departments"]
                ],
            }
            if wants_employee_rows:
                wf_payload["employees"] = [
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
                ]
            context["workforce_overview"] = wf_payload
            s3_done = {
                **s3,
                "status": "done",
                "detail": (
                    f"{full_wf['department_count']} أقسام · {full_wf['employee_count']} موظف"
                    if is_ar_q
                    else f"{full_wf['department_count']} depts, {full_wf['employee_count']} specialists"
                ),
                "duration_ms": max(1, round((time.perf_counter() - s3_t) * 1000)),
            }
            steps_trace.append(s3_done)
            yield {"type": "step_done", "step": s3_done}

            if wants_emp:
                matched_emps = self.tools.find_employee_metrics(
                    db,
                    organization_id=session.organization_id,
                    query_text=clean_content,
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

        # Step 4 (Admin): System E2E Performance telemetry when relevant
        if wants_sys_perf:
            s4_t = time.perf_counter()
            s4 = {
                "id": "sys_perf",
                "kind": "tool",
                "title": ("قياس مؤشرات كفاءة المسار وزمن الاستجابة" if is_ar_q else "Inspecting end-to-end pipeline health"),
                "detail": "compute_system_performance",
                "status": "running",
                "duration_ms": 0,
            }
            yield {"type": "step_start", "step": s4}
            sp = compute_system_performance(db, organization_id=session.organization_id)
            context["system_performance"] = {
                "end_to_end_success_rate": sp.get("end_to_end_success_rate"),
                "pipeline_completion_rate": sp.get("pipeline_completion_rate"),
                "error_rate": sp.get("error_rate"),
                "total_tickets": sp.get("total_tickets"),
                "completed_tickets": sp.get("completed_tickets"),
                "tickets_last_24h": sp.get("tickets_last_24h"),
                "e2e_latency_ms": sp.get("e2e_latency_ms"),
                "urgent_metrics": sp.get("urgent_metrics"),
                "stations": [
                    {
                        "key": st.get("key"),
                        "label_en": st.get("label_en"),
                        "mean_ms": st.get("mean_ms"),
                        "p95_ms": st.get("p95_ms"),
                        "sample_count": st.get("sample_count"),
                    }
                    for st in (sp.get("stations") or [])
                ],
            }
            s4_done = {
                **s4,
                "status": "done",
                "detail": f"E2E={round(float(sp.get('end_to_end_success_rate', 1.0)) * 100, 1)}%, total={sp.get('total_tickets', 0)}",
                "duration_ms": max(1, round((time.perf_counter() - s4_t) * 1000)),
            }
            steps_trace.append(s4_done)
            yield {"type": "step_done", "step": s4_done}

        # Step 5: Ticket E2E trace / routing snapshot + Vector Solution Memory (when relevant)
        target_ticket_id = session.ticket_id
        if target_ticket_id is None:
            match = _UUID_RE.search(clean_content)
            if match:
                cand_id = match.group(0)
                if viewer_role != "admin":
                    call_hit = self.tools.get_callback_call_details(
                        db,
                        organization_id=session.organization_id,
                        call_id=cand_id,
                        viewer_agent_id=viewer_agent_id if viewer_role == "agent" else None,
                        viewer_department_id=dept_filter,
                    )
                    if call_hit is not None:
                        context["inspected_callback_call"] = call_hit
                        target_ticket_id = str(call_hit["ticket_id"])
                    else:
                        target_ticket_id = cand_id
                else:
                    target_ticket_id = cand_id
            elif recent_tickets and ("trace_ticket_e2e" in selected_tools or short_ref_arg is not None):
                target_ticket_id = str(recent_tickets[0]["ticket_id"])

        category_hint: str | None = None
        if target_ticket_id is not None:
            st_t = time.perf_counter()
            st_step = {
                "id": "ticket_trace",
                "kind": "tool",
                "title": (
                    ("فحص حالة توجيه التذكرة والموعد" if viewer_role == "admin" else "مراجعة مسار التذكرة وسجل المكالمات")
                    if is_ar_q
                    else (
                        "Inspecting ticket routing and SLA status"
                        if viewer_role == "admin"
                        else "Tracing ticket timeline and callback logs"
                    )
                ),
                "detail": f"trace_ticket_e2e #{target_ticket_id[:4].upper()}",
                "status": "running",
                "duration_ms": 0,
            }
            yield {"type": "step_start", "step": st_step}
            if viewer_role == "admin":
                matched_recent = next((r for r in recent_tickets if r["ticket_id"] == target_ticket_id), None)
                if matched_recent is None:
                    exact_hits = self.tools.list_recent_tickets(
                        db,
                        organization_id=session.organization_id,
                        limit=1,
                        short_ref=target_ticket_id[:8],
                    )
                    matched_recent = exact_hits[0] if exact_hits else None
                if matched_recent is not None:
                    context["latest_ticket_routing_snapshot"] = matched_recent
                    citations.append(
                        {
                            "type": "ticket_trace",
                            "source_ticket_id": target_ticket_id,
                            "label": f"Ticket {matched_recent['ticket_ref']} ({matched_recent['status']})",
                        }
                    )
                st_done = {
                    **st_step,
                    "status": "done",
                    "detail": matched_recent.get("status", "checked") if matched_recent else "no matching ticket",
                    "duration_ms": max(1, round((time.perf_counter() - st_t) * 1000)),
                }
            else:
                trace = self.tools.trace_ticket_e2e(
                    db,
                    organization_id=session.organization_id,
                    ticket_id=target_ticket_id,
                    viewer_agent_id=viewer_agent_id if viewer_role == "agent" else None,
                    viewer_department_id=dept_filter,
                )
                if trace is not None:
                    context["ticket_e2e_trace"] = trace
                    category_hint = trace.get("complaint_category")
                    citations.append(
                        {
                            "type": "ticket_trace",
                            "source_ticket_id": target_ticket_id,
                            "label": f"Ticket #{target_ticket_id[:4].upper()} ({trace.get('status')})",
                        }
                    )
                st_done = {
                    **st_step,
                    "status": "done",
                    "detail": trace.get("status", "checked") if trace else "no matching ticket",
                    "duration_ms": max(1, round((time.perf_counter() - st_t) * 1000)),
                }
            steps_trace.append(st_done)
            yield {"type": "step_done", "step": st_done}

        if session.brief_json:
            context["prewarmed_brief"] = session.brief_json

        if solution_memory is not None and viewer_role != "admin" and "search_solution_knowledge" in selected_tools:
            sk_t = time.perf_counter()
            sk_step = {
                "id": "solution_kb",
                "kind": "tool",
                "title": ("البحث في دليل الحلول والتجارب السابقة" if is_ar_q else "Recalling solved playbooks from memory"),
                "detail": "search_solution_knowledge",
                "status": "running",
                "duration_ms": 0,
            }
            yield {"type": "step_start", "step": sk_step}
            hits_found = 0
            try:
                kb_query = clean_content
                if context.get("ticket_e2e_trace"):
                    tr = context["ticket_e2e_trace"]
                    kb_query = f"{clean_content} {tr.get('complaint_category') or ''} {tr.get('summary') or ''}".strip()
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
                hits_found = len(kb_res.get("playbooks") or []) + len(kb_res.get("antipatterns") or [])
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
            sk_done = {
                **sk_step,
                "status": "done",
                "detail": (f"{hits_found} دروس مطابقة" if is_ar_q else f"{hits_found} memory match(es)"),
                "duration_ms": max(1, round((time.perf_counter() - sk_t) * 1000)),
            }
            steps_trace.append(sk_done)
            yield {"type": "step_done", "step": sk_done}

        # Step 6: Generate downloadable report artifact if requested
        artifacts: list[dict[str, Any]] = []
        if wants_artifact:
            ar_t = time.perf_counter()
            ar_step = {
                "id": "artifact",
                "kind": "artifact",
                "title": ("تجهيز ملف التقرير للتحميل" if is_ar_q else "Generating downloadable report file"),
                "detail": "",
                "status": "running",
                "duration_ms": 0,
            }
            yield {"type": "step_start", "step": ar_step}
            artifacts = self._generate_report_artifacts(
                user_query=clean_content,
                viewer_role=viewer_role,
                context=context,
                lang=user_lang,
            )
            if artifacts:
                context["generated_artifacts"] = [
                    {"filename": a["filename"], "mime_type": a["mime_type"], "title": a["title"]}
                    for a in artifacts
                ]
            for art in artifacts:
                yield {"type": "artifact", "artifact": art}
            ar_done = {
                **ar_step,
                "status": "done",
                "detail": ", ".join(a["filename"] for a in artifacts) if artifacts else "none",
                "duration_ms": max(1, round((time.perf_counter() - ar_t) * 1000)),
            }
            steps_trace.append(ar_done)
            yield {"type": "step_done", "step": ar_done}

        # Step 7: Synthesize structured human response
        syn_t = time.perf_counter()
        syn_step = {
            "id": "synthesis",
            "kind": "thinking",
            "title": ("صياغة الرد النهائي" if is_ar_q else "Drafting structured response"),
            "detail": "",
            "status": "running",
            "duration_ms": 0,
        }
        yield {"type": "step_start", "step": syn_step}

        history_rows = list(
            db.scalars(
                select(AgentChatMessage)
                .where(AgentChatMessage.session_id == session.id)
                .order_by(AgentChatMessage.created_at.desc())
                .limit(8)
            ).all()
        )
        history_rows.reverse()

        employee = db.get(Agent, viewer_agent_id) if viewer_agent_id else None
        resolved_dept_id = viewer_department_id or (employee.department_id if employee else None)
        dept = db.get(Department, resolved_dept_id) if resolved_dept_id else None
        persona = resolve_agent_persona(role=viewer_role, department_slug=dept.slug if dept else None)
        system_prompt = build_persona_system_prompt(persona=persona, department=dept, employee=employee)

        lang_directive = (
            "Reply directly in polite Egyptian Arabic (العامية المصرية مش الفصحى، زي: أهلاً بحضرتك / وصلت الساعة... / متوجهة لقسم... / المهلة فاتت بـ...). Keep exact department & specialist names and #IDs as returned in context."
            if is_ar_q
            else "Reply 100% in natural, clear executive English ONLY (do NOT include any Arabic greeting or Arabic words). Answer the exact question directly using verified #IDs, names, and metrics."
        )
        ctx_json = json.dumps(context, ensure_ascii=False, separators=(",", ":"))
        llm_messages: list[dict[str, Any]] = [
            {"role": "system", "content": f"{system_prompt}\n\nTURN_FOCUS: {lang_directive}"},
            {"role": "system", "content": "READ_ONLY_CONTEXT=" + ctx_json},
        ]
        for msg in history_rows[:-1]:
            role = "assistant" if msg.role != "user" else "user"
            llm_messages.append({"role": role, "content": (msg.content or "")[:800]})
        user_turn: dict[str, Any] = {"role": "user", "content": clean_content}
        clean_images = [img.split(",", 1)[-1].strip() for img in (images or []) if isinstance(img, str) and img.strip()][:2]
        if clean_images:
            user_turn["images"] = clean_images
        llm_messages.append(user_turn)

        assembled_parts: list[str] = []
        if self.enabled or self.chat_override is not None:
            try:
                for delta in self._stream_ollama_chat(llm_messages, num_predict=850):
                    assembled_parts.append(delta)
                    yield {"type": "token", "delta": delta}
                reply_text = sanitize_ar_en_text("".join(assembled_parts))
                if not reply_text:
                    raise ValueError("Empty chat response from Ollama")
            except Exception as exc:
                logger.warning("Copilot interactive chat fallback for session %s: %s", session.id, exc)
                self._release_ollama_vram()
                reply_text = self._fallback_chat_reply(
                    user_query=clean_content,
                    context=context,
                    artifacts=artifacts,
                )
                if not assembled_parts:
                    yield {"type": "token", "delta": reply_text}
        else:
            reply_text = self._fallback_chat_reply(
                user_query=clean_content,
                context=context,
                artifacts=artifacts,
            )
            yield {"type": "token", "delta": reply_text}

        reply_text = sanitize_ar_en_text(reply_text)
        syn_ms = max(1, round((time.perf_counter() - syn_t) * 1000))
        syn_done = {**syn_step, "status": "done", "duration_ms": syn_ms}
        steps_trace.append(syn_done)
        yield {"type": "step_done", "step": syn_done}

        total_ms = max(1, round((time.perf_counter() - started_t) * 1000))
        structured_payload = {
            "agent_trace": {
                "total_ms": total_ms,
                "thinking_ms": total_ms,
                "steps": steps_trace,
            },
            "artifacts": artifacts,
        }

        assistant_msg = AgentChatMessage(
            session_id=session.id,
            organization_id=session.organization_id,
            role="assistant",
            message_kind="chat",
            content=reply_text,
            structured_json=structured_payload,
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

        yield {
            "type": "done",
            "session": session,
            "user_message": user_msg,
            "assistant_message": assistant_msg,
        }

    def stream_user_message(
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
    ) -> Iterator[dict[str, Any]]:
        """Stream multi-step agent progress, tool recalls, artifacts, and reply deltas."""
        return self._run_agent_workflow(
            db,
            session=session,
            viewer_agent_id=viewer_agent_id,
            viewer_role=viewer_role,
            viewer_department_id=viewer_department_id,
            content=content,
            images=images,
            solution_memory=solution_memory,
            on_update=on_update,
        )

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
        """Execute the multi-step agent workflow synchronously and return persisted messages."""
        user_msg: AgentChatMessage | None = None
        assistant_msg: AgentChatMessage | None = None
        for evt in self._run_agent_workflow(
            db,
            session=session,
            viewer_agent_id=viewer_agent_id,
            viewer_role=viewer_role,
            viewer_department_id=viewer_department_id,
            content=content,
            images=images,
            solution_memory=solution_memory,
            on_update=on_update,
        ):
            if evt.get("type") == "done":
                user_msg = evt["user_message"]
                assistant_msg = evt["assistant_message"]
        if user_msg is None or assistant_msg is None:
            raise RuntimeError("Agent workflow completed without persisted messages.")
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
            f" وتم حفظ تفريغ المكالمة رقم {attempt_number} عشان نضيف خطوات الحل لدليل الفريق."
            if call_id
            else ""
        )
        farewell_text = (
            f"تسلم إيدك! التذكرة #{ticket.id[:8]} اتقفلت بنجاح بعد {max(1, attempt_number)} محاولة تواصل.{call_note}\n"
            "المحادثة اتقفلت دلوقتي وسجلها هيفضل موجود لو حبيت ترجع له في أي وقت."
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
