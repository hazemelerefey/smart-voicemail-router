"""Tests for Phase 3: Logical Multi-Agent personas, clean main chat, lazy ticket chats, and workforce analytics."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from svr_platform.api.main import create_app
from svr_platform.config import Settings
from svr_platform.database import DatabaseManager
from svr_platform.models import Agent, Organization, Ticket, User, Voicemail
from svr_platform.services.classification import MARBERTv2ClassifierService
from svr_platform.services.copilot import SpecialistCopilotService
from svr_platform.services.observer import ProactiveObserverService
from svr_platform.services.sla import start_ticket_sla
from svr_platform.services.stt import WhisperSTTService
from svr_platform.services.transcript_gate import TranscriptVerificationGate
from svr_platform.services.workforce_metrics import compute_employee_performance
from svr_platform.taxonomy import TRAINED_CLASSES_BY_FIELD
from tests.conftest import make_wav_bytes


def _make_probs(field: str, winner: str, top_prob: float) -> dict[str, float]:
    classes = TRAINED_CLASSES_BY_FIELD[field]
    others = [c for c in classes if c != winner]
    rem = (1.0 - top_prob) / len(others)
    probs = {c: round(rem, 6) for c in others}
    probs[winner] = round(1.0 - sum(probs.values()), 6)
    return probs


def _pred(category: str = "network_and_connectivity") -> dict[str, dict[str, Any]]:
    return {
        "complaint_category": {
            "label": category,
            "probabilities": _make_probs("complaint_category", category, 0.92),
        },
        "complaint_urgency": {
            "label": "medium",
            "probabilities": _make_probs("complaint_urgency", "medium", 0.88),
        },
        "customer_state": {
            "label": "calm",
            "probabilities": _make_probs("customer_state", "calm", 0.90),
        },
        "churn_risk": {
            "label": "not_at_risk",
            "probabilities": _make_probs("churn_risk", "not_at_risk", 0.94),
        },
    }


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("svr_csrf")
    assert csrf
    return {"X-CSRF-Token": csrf}


def _build_copilot_app(
    test_settings: Settings,
    db_manager: DatabaseManager,
    *,
    captured: list[tuple[str, list[dict[str, str]]]],
    category: str = "network_and_connectivity",
):
    stt = WhisperSTTService(
        transcriber_override=lambda _audio, _fmt: {
            "text": "الشبكة بتفصل من الصبح والباقة شغالة ببطء",
            "min_avg_logprob": -0.15,
            "max_no_speech_prob": 0.04,
        }
    )
    gate = TranscriptVerificationGate(
        reviewer_override=lambda ctx: {
            "thinking": "Clear text.",
            "suspect_words": [],
            "corrected_text": ctx["current_text"],
            "confidence": 0.95,
            "is_coherent": True,
            "changes": [],
        }
    )
    clf = MARBERTv2ClassifierService(
        models_dir=test_settings.svr_models_dir,
        repo_root=test_settings.repo_root,
        allow_validated_artifact_fallback=False,
        predictor_override=lambda _tn: _pred(category),
    )

    def _chat_override(mode: str, messages: list[dict[str, str]], want_json: bool) -> str:
        captured.append((mode, messages))
        if want_json:
            return json.dumps(
                {
                    "matched_playbook": False,
                    "intro": "أهلا بحضرتك من خدمة العملاء، سنتابع المشكلة حالا.",
                    "questions": ["هل تظهر الإشارة 4G الآن؟"],
                    "steps": ["فحص حالة الخط", "إعادة تنشيط الخدمة"],
                    "warnings": [],
                    "confidence_note": "Initial guidance.",
                    "narrative_summary": "خطة التذكرة جاهزة.",
                },
                ensure_ascii=False,
            )
        return f"Grounded reply ({len(messages)} msgs)."

    copilot = SpecialistCopilotService(
        ollama_url=test_settings.ollama_url,
        ollama_model=test_settings.qwen_model_id,
        low_memory_mode=True,
        enabled=True,
        chat_override=_chat_override,
    )
    return create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
        copilot=copilot,
    )


def test_clean_main_chat_and_lazy_ticket_side_chats(
    test_settings: Settings,
    db_manager: DatabaseManager,
) -> None:
    captured: list[tuple[str, list[dict[str, str]]]] = []
    app = _build_copilot_app(test_settings, db_manager, captured=captured)
    pw = test_settings.svr_bootstrap_password

    with TestClient(app) as client:
        # 1. Admin, Dept Supervisor, Specialist all start with clean empty Main Chat (0 welcome msgs)
        for email, expected_persona in (
            ("admin@telecom.local", "admin_executive"),
            ("network.supervisor@telecom.local", "dept_supervisor"),
            ("ahmed.network@telecom.local", "domain_specialist"),
        ):
            _login(client, email, pw)
            s_res = client.get("/api/assistant/sessions").json()
            main_sess = s_res["main_session"]
            assert main_sess["agent_persona"] == expected_persona
            assert main_sess["is_activated"] is True
            detail = client.get(f"/api/assistant/sessions/{main_sess['id']}/messages").json()
            assert detail["messages"] == []

        # 2. Upload a Network voicemail -> prewarms silently with is_activated=False
        admin_h = _login(client, "admin@telecom.local", pw)
        up = client.post(
            "/api/voicemails",
            files={"file": ("lazy_net.wav", make_wav_bytes(1.5), "audio/wav")},
            headers={**admin_h, "Idempotency-Key": "lazy-chat-1"},
        )
        assert up.status_code == 202
        tid = up.json()["ticket_id"]
        for _ in range(40):
            det = client.get(f"/api/tickets/{tid}")
            if det.status_code == 200 and det.json()["status"] not in ("received", "processing"):
                break
            time.sleep(0.05)

        # Admin never gets ticket side chats
        assert client.get("/api/assistant/sessions").json()["ticket_sessions"] == []

        # Specialist has 0 side chats BEFORE opening the AI overlay on the ticket
        _login(client, "ahmed.network@telecom.local", pw)
        before_list = client.get("/api/assistant/sessions").json()
        assert before_list["total_ticket_sessions"] == 0
        assert before_list["ticket_sessions"] == []

        # Opening the ticket AI session activates it lazily -> now appears in side chats with prewarmed brief
        opened = client.get(f"/api/assistant/sessions/by-ticket/{tid}").json()
        assert opened["session"]["is_activated"] is True
        assert opened["session"]["prewarm_status"] == "ready"
        assert opened["session"]["brief"] is not None

        after_list = client.get("/api/assistant/sessions").json()
        assert after_list["total_ticket_sessions"] == 1
        assert after_list["ticket_sessions"][0]["ticket_id"] == tid


def test_multi_agent_personas_scoping_and_care_context(
    test_settings: Settings,
    db_manager: DatabaseManager,
) -> None:
    captured: list[tuple[str, list[dict[str, str]]]] = []
    app = _build_copilot_app(test_settings, db_manager, captured=captured)
    pw = test_settings.svr_bootstrap_password

    with TestClient(app) as client:
        # Upload 1 Network ticket as Admin
        admin_h = _login(client, "admin@telecom.local", pw)
        up = client.post(
            "/api/voicemails",
            files={"file": ("persona_net.wav", make_wav_bytes(1.7), "audio/wav")},
            headers={**admin_h, "Idempotency-Key": "persona-net-1"},
        )
        assert up.status_code == 202
        net_tid = up.json()["ticket_id"]
        for _ in range(40):
            det = client.get(f"/api/tickets/{net_tid}")
            if det.status_code == 200 and det.json()["status"] not in ("received", "processing"):
                break
            time.sleep(0.05)

        # 1. Admin Executive Assistant receives org-wide workforce KPIs (4 depts, 20 employees)
        depts_res = client.get("/api/departments")
        assert depts_res.status_code == 200
        for dept_row in depts_res.json()["departments"]:
            assert 0 <= dept_row["performance_score"] <= 100
            assert dept_row["supervisor_name"]

        admin_sessions = client.get("/api/assistant/sessions").json()
        admin_main_id = admin_sessions["main_session"]["id"]
        r_admin = client.post(
            f"/api/assistant/sessions/{admin_main_id}/messages",
            json={"content": "Give me today's report on Ahmed El-Masry and team workload."},
            headers=admin_h,
        )
        assert r_admin.status_code == 200
        _, admin_msgs = captured[-1]
        assert "NEVER troubleshoot or solve individual subscriber technical tickets" in admin_msgs[0]["content"]
        admin_ctx = json.loads(admin_msgs[1]["content"].split("READ_ONLY_CONTEXT=", 1)[1])
        assert admin_ctx["persona"] == "admin_executive"
        assert admin_ctx["workforce_overview"]["department_count"] == 4
        assert admin_ctx["workforce_overview"]["employee_count"] == 20
        assert any(e["name"] == "Ahmed El-Masry" for e in admin_ctx["matched_employees"])

        # 2. Billing Supervisor Assistant sees ONLY Billing dept (5 employees) & gets 403 on Network ticket
        bil_sup_h = _login(client, "billing.supervisor@telecom.local", pw)
        bil_main_id = client.get("/api/assistant/sessions").json()["main_session"]["id"]
        r_bil = client.post(
            f"/api/assistant/sessions/{bil_main_id}/messages",
            json={"content": "Summarize our billing team KPIs today."},
            headers=bil_sup_h,
        )
        assert r_bil.status_code == 200
        _, bil_msgs = captured[-1]
        assert "Billing, Balance & Offers" in bil_msgs[0]["content"]
        bil_ctx = json.loads(bil_msgs[1]["content"].split("READ_ONLY_CONTEXT=", 1)[1])
        assert bil_ctx["persona"] == "dept_supervisor"
        assert bil_ctx["workforce_overview"]["scope"] == "department"
        assert bil_ctx["workforce_overview"]["department_count"] == 1
        assert bil_ctx["workforce_overview"]["employee_count"] == 5
        assert client.get(f"/api/assistant/sessions/by-ticket/{net_tid}").status_code == 403
        assert client.get(f"/api/assistant/tickets/{net_tid}/trace").status_code == 403

        # 3. Care Specialist Assistant gets non-technical Care context (tech skills excluded)
        care_h = _login(client, "farah.care@telecom.local", pw)
        care_main_id = client.get("/api/assistant/sessions").json()["main_session"]["id"]
        r_care = client.post(
            f"/api/assistant/sessions/{care_main_id}/messages",
            json={"content": "How should I handle angry cancellation callers?"},
            headers=care_h,
        )
        assert r_care.status_code == 200
        _, care_msgs = captured[-1]
        assert "Customer Care & Retention" in care_msgs[0]["content"]
        assert "technical skills excluded" in care_msgs[0]["content"]

        # 4. Focused latest-ticket query ("عايز اتابع اخر تيكت وصلت") selects recent_tickets + routing snapshot (no bloated 20-emp dump)
        admin_h = _login(client, "admin@telecom.local", pw)
        r_latest = client.post(
            f"/api/assistant/sessions/{admin_main_id}/messages",
            json={"content": "عايز اتابع اخر تيكت وصلت"},
            headers=admin_h,
        )
        assert r_latest.status_code == 200
        _, latest_msgs = captured[-1]
        latest_ctx = json.loads(latest_msgs[1]["content"].split("READ_ONLY_CONTEXT=", 1)[1])
        assert latest_ctx["recent_tickets"][0]["ticket_id"] == net_tid
        assert latest_ctx["latest_ticket_routing_snapshot"]["ticket_id"] == net_tid
        assert "workforce_overview" not in latest_ctx

        # Verify offline fallback prioritizes the requested ticket instead of dumping unrelated department stats
        fb_text = SpecialistCopilotService._fallback_chat_reply(
            user_query="عايز اتابع اخر تيكت وصلت",
            context=latest_ctx,
        )
        assert net_tid[:4].upper() in fb_text
        assert "ملخص أداء الأقسام والفرق" not in fb_text


def test_employee_performance_metrics_and_department_scoped_observer(
    db_manager: DatabaseManager,
) -> None:
    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with db_manager.session_factory() as db:
        org = db.scalar(select(Organization))
        assert org is not None
        net01 = db.scalar(select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == "NET-01"))
        assert net01 is not None

        def _make_vm(tag: str) -> Voicemail:
            vm = Voicemail(
                organization_id=org.id,
                file_name=f"{tag}.wav",
                file_path=f"/tmp/{tag}.wav",
                format="wav",
                size_bytes=512,
                duration_seconds=2.0,
                idempotency_key=f"wf-{tag}",
                content_sha256=(tag.encode().hex() * 16)[:64].ljust(64, "0"),
                encrypted=False,
                created_by="test",
            )
            db.add(vm)
            db.flush()
            return vm

        # Ticket 1: resolved today within SLA on attempt #1 (FCR)
        vm1 = _make_vm("perf1")
        t1 = Ticket(
            voicemail_id=vm1.id,
            organization_id=org.id,
            department_id=net01.department_id,
            assigned_agent_id=net01.id,
            status="resolved",
            complaint_category="network_and_connectivity",
            complaint_urgency="high",
            priority_score=5,
            queue_priority="high",
            callback_attempts_count=1,
            response_time_seconds=240,
            sla_delay_seconds=0,
            resolved_at=now,
            created_at=max(day_start, now - timedelta(minutes=10)),
        )
        start_ticket_sla(t1, started_at=now - timedelta(minutes=10))
        t1.first_callback_at = now - timedelta(minutes=6)
        db.add(t1)

        # Ticket 2: overdue urgent open ticket (started 40m ago vs 15m SLA -> overdue by 25m)
        vm2 = _make_vm("perf2")
        t2 = Ticket(
            voicemail_id=vm2.id,
            organization_id=org.id,
            department_id=net01.department_id,
            assigned_agent_id=net01.id,
            status="ready",
            complaint_category="network_and_connectivity",
            complaint_urgency="high",
            priority_score=6,
            queue_priority="urgent",
            created_at=max(day_start, now - timedelta(minutes=40)),
        )
        start_ticket_sla(t2, started_at=now - timedelta(minutes=40))
        db.add(t2)

        net01.current_load = net01.capacity
        db.commit()

        perf = compute_employee_performance(db, organization_id=org.id, agent=net01, now=now)
        assert perf["assigned_today"] == 2
        assert perf["resolved_today"] == 1
        assert perf["open_unresolved"] == 1
        assert perf["avg_attempts_to_resolve"] == 1.0
        assert perf["fcr_rate"] == 1.0
        assert perf["overdue_tickets_count"] == 1
        assert perf["overdue_open_count"] == 1
        assert perf["delay_rate"] == 0.5
        assert perf["sla_compliance_rate"] == 0.5
        assert perf["performance_score"] is not None
        assert perf["rating_grade"] in ("A+", "A", "B", "C", "D")

        # Observer sweep: Network supervisor & Admin get Network SLA & overload alerts; Billing supervisor gets NEITHER
        observer = ProactiveObserverService(enabled=True)
        copilot = SpecialistCopilotService(enabled=False)
        emitted = observer.run_sweep(db, organization_id=org.id, copilot=copilot)

        net_sup = db.scalar(select(User).where(User.email == "network.supervisor@telecom.local"))
        bil_sup = db.scalar(select(User).where(User.email == "billing.supervisor@telecom.local"))
        admin_u = db.scalar(select(User).where(User.email == "admin@telecom.local"))
        assert net_sup is not None and bil_sup is not None and admin_u is not None

        net_sup_cats = {n.category for n in emitted if n.target_user_id == net_sup.id}
        bil_sup_cats = {n.category for n in emitted if n.target_user_id == bil_sup.id}
        admin_cats = {n.category for n in emitted if n.target_user_id == admin_u.id}

        assert {"sla_risk", "workload_overload", "daily_briefing"} <= net_sup_cats
        assert {"sla_risk", "workload_overload", "daily_briefing"} <= admin_cats
        assert "sla_risk" not in bil_sup_cats
        assert "workload_overload" not in bil_sup_cats
        assert "daily_briefing" in bil_sup_cats
