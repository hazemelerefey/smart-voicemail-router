"""Tests for Phase 1 & 2: 4x5 enterprise seed, legacy migration, pure skill routing, SLA countdowns, and dept RBAC."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from svr_platform.api.main import create_app
from svr_platform.auth import create_user_session, hash_password
from svr_platform.config import Settings
from svr_platform.database import DatabaseManager
from svr_platform.models import (
    Agent,
    AgentChatMessage,
    AgentChatSession,
    Assignment,
    AssistantNotification,
    CallbackCall,
    CallbackReport,
    Department,
    Organization,
    Ticket,
    User,
    Voicemail,
)
from svr_platform.seed import seed_initial_data
from svr_platform.services.classification import MARBERTv2ClassifierService
from svr_platform.services.routing import recommend_route
from svr_platform.services.sla import (
    compute_live_sla_snapshot,
    record_first_callback_response,
    resolve_sla_target_minutes,
    start_ticket_sla,
)
from svr_platform.services.stt import WhisperSTTService
from svr_platform.services.transcript_gate import TranscriptVerificationGate
from svr_platform.taxonomy import TRAINED_CLASSES_BY_FIELD
from tests.conftest import make_wav_bytes


def _make_probs(field: str, winner: str, top_prob: float) -> dict[str, dict[str, float] | str] | dict[str, float]:
    classes = TRAINED_CLASSES_BY_FIELD[field]
    others = [c for c in classes if c != winner]
    rem = (1.0 - top_prob) / len(others)
    probs = {c: round(rem, 6) for c in others}
    probs[winner] = round(1.0 - sum(probs.values()), 6)
    return probs


def _build_pred_payload(pred: dict[str, str]) -> dict[str, dict[str, object]]:
    return {
        field: {"label": pred[field], "probabilities": _make_probs(field, pred[field], 0.94)}
        for field in (
            "complaint_category",
            "complaint_urgency",
            "customer_state",
            "churn_risk",
        )
    }


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("svr_csrf")
    assert csrf
    return {"X-CSRF-Token": csrf}


def test_enterprise_seed_idempotent_4_depts_20_employees_and_no_legacy_accounts(
    db_manager: DatabaseManager,
    test_settings: Settings,
) -> None:
    with db_manager.session_factory() as db:
        org = db.scalar(select(Organization))
        assert org is not None
        seed_initial_data(db, test_settings)

        depts = db.scalars(select(Department).where(Department.organization_id == org.id)).all()
        assert {d.slug for d in depts} == {"network", "billing", "app", "care"}
        dept_by_slug = {d.slug: d for d in depts}
        assert dept_by_slug["care"].is_technical is False
        assert dept_by_slug["network"].is_technical is True

        employees = db.scalars(select(Agent).where(Agent.organization_id == org.id)).all()
        assert len(employees) == 20
        for slug in ("network", "billing", "app", "care"):
            dept_emps = [e for e in employees if e.department_id == dept_by_slug[slug].id]
            assert len(dept_emps) == 5

        care_emps = [e for e in employees if e.department_id == dept_by_slug["care"].id]
        assert all(len(e.tech_skills or []) == 0 and len(e.soft_skills or []) > 0 for e in care_emps)

        users = db.scalars(select(User).where(User.organization_id == org.id)).all()
        assert len(users) == 25
        emails = {u.email for u in users}
        assert "admin@telecom.local" in emails
        assert {
            "network.supervisor@telecom.local",
            "billing.supervisor@telecom.local",
            "app.supervisor@telecom.local",
            "care.supervisor@telecom.local",
        } <= emails
        for legacy in (
            "supervisor@telecom.local",
            "network.agent@telecom.local",
            "billing.agent@telecom.local",
            "general.agent@telecom.local",
        ):
            assert legacy not in emails


def test_legacy_migration_preserves_tickets_calls_reports_and_ticket_chats(
    test_settings: Settings,
) -> None:
    dm = DatabaseManager("sqlite:///:memory:")
    dm.create_all()
    with dm.session_factory() as db:
        org = Organization(name="Egypt Telecom Care", slug="egypt-telecom-care")
        db.add(org)
        db.flush()

        pw_hash = hash_password(test_settings.svr_bootstrap_password)
        legacy_sup = User(
            organization_id=org.id,
            email="supervisor@telecom.local",
            full_name="Queue Care Supervisor",
            password_hash=pw_hash,
            role="supervisor",
            active=True,
        )
        legacy_net_agent = Agent(
            organization_id=org.id,
            name="Network Care Specialist",
            skills=["Network"],
            capacity=5,
            current_load=1,
            available=True,
            active=True,
            seed_order=1,
        )
        db.add_all([legacy_sup, legacy_net_agent])
        db.flush()

        legacy_net_user = User(
            organization_id=org.id,
            email="network.agent@telecom.local",
            full_name="Network Care Specialist",
            password_hash=pw_hash,
            role="agent",
            active=True,
            linked_agent_id=legacy_net_agent.id,
        )
        db.add(legacy_net_user)
        db.flush()

        create_user_session(db, legacy_sup, test_settings)
        vm = Voicemail(
            organization_id=org.id,
            file_name="legacy_1.wav",
            file_path="storage/voicemails/legacy_1.wav.enc",
            format="wav",
            size_bytes=512,
            duration_seconds=3.0,
            status="in_progress",
            idempotency_key="legacy-mig-1",
            content_sha256="b" * 64,
            encrypted=True,
            created_by="test",
        )
        db.add(vm)
        db.flush()

        old_created = datetime.now(timezone.utc) - timedelta(minutes=25)
        ticket = Ticket(
            voicemail_id=vm.id,
            organization_id=org.id,
            status="in_progress",
            complaint_category="network_and_connectivity",
            complaint_urgency="high",
            customer_state="mad",
            churn_risk="at_risk",
            priority_score=6,
            queue_priority="urgent",
            assigned_agent_id=legacy_net_agent.id,
            callback_attempts_count=1,
            created_at=old_created,
            updated_at=old_created,
        )
        db.add(ticket)
        db.flush()

        db.add(
            Assignment(
                organization_id=org.id,
                ticket_id=ticket.id,
                agent_id=legacy_net_agent.id,
                assigned_by="system",
                route_reason="Legacy",
                status="active",
            )
        )
        call_start = old_created + timedelta(minutes=8)
        call = CallbackCall(
            organization_id=org.id,
            ticket_id=ticket.id,
            agent_id=legacy_net_agent.id,
            recorded_by_user_id=legacy_net_user.id,
            attempt_number=1,
            outcome="follow_up",
            processing_status="completed",
            started_at=call_start,
            ended_at=call_start + timedelta(minutes=2),
        )
        db.add(call)
        db.flush()

        report = CallbackReport(
            organization_id=org.id,
            ticket_id=ticket.id,
            call_id=call.id,
            outcome="follow_up",
            problem_category="network_and_connectivity",
            attempt_number=1,
            call_summary="Attempt #1 follow-up",
        )
        db.add(report)

        t_sess = AgentChatSession(
            organization_id=org.id,
            owner_user_id=legacy_net_user.id,
            owner_agent_id=legacy_net_agent.id,
            ticket_id=ticket.id,
            session_type="ticket",
            title="Legacy ticket chat",
        )
        m_sess = AgentChatSession(
            organization_id=org.id,
            owner_user_id=legacy_net_user.id,
            owner_agent_id=legacy_net_agent.id,
            ticket_id=None,
            session_type="main",
            title="Legacy main chat",
        )
        db.add_all([t_sess, m_sess])
        db.flush()
        db.add(
            AgentChatMessage(
                session_id=t_sess.id,
                organization_id=org.id,
                role="assistant",
                message_kind="prewarm_brief",
                content="Keep this history",
            )
        )
        db.add(
            AssistantNotification(
                organization_id=org.id,
                target_user_id=legacy_sup.id,
                category="daily_briefing",
                severity="info",
                title="Old sup notif",
                body="Disappear cleanly",
            )
        )
        db.commit()

        seed_initial_data(db, test_settings)

        # Legacy accounts & agent removed
        assert db.scalar(select(User).where(User.email == "supervisor@telecom.local")) is None
        assert db.scalar(select(User).where(User.email == "network.agent@telecom.local")) is None
        assert db.scalar(select(Agent).where(Agent.name == "Network Care Specialist")) is None

        # Existing ticket, call, report, and ticket chat survived & migrated to NET-01
        net01 = db.scalar(select(Agent).where(Agent.employee_code == "NET-01"))
        net01_user = db.scalar(select(User).where(User.email == "ahmed.network@telecom.local"))
        assert net01 is not None and net01_user is not None

        db.refresh(ticket)
        assert ticket.assigned_agent_id == net01.id
        assert ticket.department_id == net01.department_id
        assert ticket.sla_target_minutes == 15
        assert ticket.first_callback_at is not None
        assert ticket.response_time_seconds == 8 * 60
        assert net01.current_load == 1

        db.refresh(call)
        assert call.agent_id == net01.id
        assert call.recorded_by_user_id == net01_user.id
        assert db.get(CallbackReport, report.id) is not None
        db.refresh(t_sess)
        assert t_sess.owner_user_id == net01_user.id
        assert t_sess.owner_agent_id == net01.id


def test_pure_tech_and_soft_skill_routing_and_care_tech_exclusion(db_manager: DatabaseManager) -> None:
    with db_manager.session_factory() as db:
        org = db.scalar(select(Organization))
        assert org is not None

        # 1. Mad Network caller: even when NET-02 has lower load (0 vs 2), NET-05 wins on angry_customer_handling
        for code, load in (("NET-01", 5), ("NET-02", 0), ("NET-03", 0), ("NET-04", 0), ("NET-05", 2)):
            emp = db.scalar(select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == code))
            assert emp is not None
            emp.current_load = load
        db.flush()

        dec_mad = recommend_route(
            db,
            organization_id=org.id,
            complaint_category="sim_services",
            customer_state="mad",
            churn_risk="at_risk",
        )
        assert dec_mad.assigned_agent_name == "Tarek Mansour"
        assert "angry_customer_handling" in dec_mad.matched_soft_skills
        assert "churn_retention" in dec_mad.matched_soft_skills

        # 2. At-risk Billing caller: BIL-02 has 0 load & no churn_retention; BIL-01 has load 1 & churn_retention -> BIL-01 wins
        bil01 = db.scalar(select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == "BIL-01"))
        assert bil01 is not None
        bil01.current_load = 1
        db.flush()
        dec_bill = recommend_route(
            db,
            organization_id=org.id,
            complaint_category="billing_and_charges",
            customer_state="calm",
            churn_risk="at_risk",
        )
        assert dec_bill.assigned_agent_name == "Sara Ibrahim"
        assert "churn_retention" in dec_bill.matched_soft_skills

        # 3. Non-technical Care complaint excludes tech_skills completely, routing on soft skills only
        car03 = db.scalar(select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == "CAR-03"))
        assert car03 is not None
        # Give CAR-03 fake tech skills matching the category to prove tech_skills are excluded on non-technical Care
        car03.tech_skills = ["cancellation_request"]
        car03.current_load = 0
        db.flush()

        dec_care = recommend_route(
            db,
            organization_id=org.id,
            complaint_category="cancellation_request",
            customer_state="mad",
            churn_risk="at_risk",
        )
        assert dec_care.assigned_agent_name == "Farah Yasser"
        assert "non-technical excluded" in dec_care.route_reason


def test_priority_sla_countdown_overdue_negative_and_callback_freeze() -> None:
    assert resolve_sla_target_minutes(6) == 15
    assert resolve_sla_target_minutes(5) == 30
    assert resolve_sla_target_minutes(4) == 60
    assert resolve_sla_target_minutes(3) == 60
    assert resolve_sla_target_minutes(2) == 120
    assert resolve_sla_target_minutes(1) == 120

    t0 = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
    ticket = Ticket(
        voicemail_id="vm-1",
        organization_id="org-1",
        status="ready",
        priority_score=6,
        complaint_urgency="high",
    )
    start_ticket_sla(ticket, started_at=t0)
    assert ticket.sla_target_minutes == 15
    assert ticket.sla_due_at == t0 + timedelta(minutes=15)

    # 10 min elapsed -> 300s left, warning state
    snap_warn = compute_live_sla_snapshot(ticket, now=t0 + timedelta(minutes=10))
    assert snap_warn["sla_remaining_seconds"] == 300
    assert snap_warn["sla_is_overdue"] is False
    assert snap_warn["sla_state"] == "warning"

    # 20 min elapsed -> -300s overdue!
    snap_late = compute_live_sla_snapshot(ticket, now=t0 + timedelta(minutes=20))
    assert snap_late["sla_remaining_seconds"] == -300
    assert snap_late["sla_is_overdue"] is True
    assert snap_late["sla_state"] == "overdue"

    # First callback at +18m freezes response_time=1080s and delay=180s
    record_first_callback_response(ticket, callback_at=t0 + timedelta(minutes=18))
    assert ticket.response_time_seconds == 18 * 60
    assert ticket.sla_delay_seconds == 3 * 60

    # Later snapshots remain frozen at first_callback_at ("breached" at -180s)
    snap_frozen = compute_live_sla_snapshot(ticket, now=t0 + timedelta(hours=3))
    assert snap_frozen["sla_remaining_seconds"] == -180
    assert snap_frozen["sla_state"] == "breached"


def test_department_supervisor_rbac_isolation_and_sla_api_fields(
    test_settings: Settings,
    db_manager: DatabaseManager,
) -> None:
    state = {
        "pred": {
            "complaint_category": "network_and_connectivity",
            "complaint_urgency": "high",
            "customer_state": "mad",
            "churn_risk": "at_risk",
        }
    }
    stt = WhisperSTTService(
        transcriber_override=lambda _audio, _fmt: {
            "text": "الشبكة واقعة في المنطقة وعندي مشكلة في الخدمة",
            "min_avg_logprob": -0.15,
            "max_no_speech_prob": 0.04,
        }
    )
    gate = TranscriptVerificationGate(
        reviewer_override=lambda ctx: {
            "thinking": "Clear Arabic complaint.",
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
        predictor_override=lambda _text_norm: _build_pred_payload(state["pred"]),
    )
    app = create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
    )

    with TestClient(app) as client:
        admin_h = _login(client, "admin@telecom.local", test_settings.svr_bootstrap_password)

        # 1. Create a Network urgent ticket (SLA = 15m)
        up_net = client.post(
            "/api/voicemails",
            files={"file": ("net_q.wav", make_wav_bytes(1.2), "audio/wav")},
            headers={**admin_h, "Idempotency-Key": "rbac-net-1"},
        )
        assert up_net.status_code == 202
        net_tid = up_net.json()["ticket_id"]

        # 2. Create a Billing normal ticket (SLA = 60m) with distinct duration/hash
        state["pred"] = {
            "complaint_category": "billing_and_charges",
            "complaint_urgency": "medium",
            "customer_state": "frustrated",
            "churn_risk": "not_at_risk",
        }
        up_bil = client.post(
            "/api/voicemails",
            files={"file": ("bil_q.wav", make_wav_bytes(1.6), "audio/wav")},
            headers={**admin_h, "Idempotency-Key": "rbac-bil-1"},
        )
        assert up_bil.status_code == 202
        bil_tid = up_bil.json()["ticket_id"]
        bil_vm_id = up_bil.json()["voicemail_id"]

        # Verify Admin sees both tickets & all 20 employees & SLA fields populated
        all_t = client.get("/api/tickets").json()
        assert all_t["total"] == 2
        net_summary = next(item for item in all_t["items"] if item["id"] == net_tid)
        assert net_summary["sla_target_minutes"] == 15
        assert net_summary["sla_remaining_seconds"] is not None
        assert len(client.get("/api/agents").json()) == 20
        sara = next(a for a in client.get("/api/agents").json() if a["employee_code"] == "BIL-01")

        # 3. Network Supervisor is strictly scoped to Network department
        net_sup_h = _login(client, "network.supervisor@telecom.local", test_settings.svr_bootstrap_password)
        net_list = client.get("/api/tickets").json()
        assert net_list["total"] == 1
        assert net_list["items"][0]["id"] == net_tid

        net_agents = client.get("/api/agents").json()
        assert len(net_agents) == 5
        assert all(a["employee_code"].startswith("NET-") for a in net_agents)

        assert client.get(f"/api/tickets/{net_tid}").status_code == 200
        assert client.get(f"/api/tickets/{bil_tid}").status_code == 403
        assert client.get(f"/api/voicemails/{bil_vm_id}/audio").status_code == 403
        assert client.get(f"/api/tickets/{bil_tid}/callbacks").status_code == 403
        # Cannot reassign Network ticket to a Billing specialist
        assert (
            client.patch(
                f"/api/tickets/{net_tid}",
                json={"assigned_agent_id": sara["id"]},
                headers=net_sup_h,
            ).status_code
            == 403
        )

        # 4. Verify Tarek Mansour (NET-05) won due to angry_customer_handling + de_escalation + churn_retention,
        # and callback start freezes response_time_seconds on the ticket
        assert net_summary["assigned_agent_name"] == "Tarek Mansour"
        net_emp_h = _login(client, "tarek.network@telecom.local", test_settings.svr_bootstrap_password)
        cb_start = client.post(f"/api/tickets/{net_tid}/callbacks/start", headers=net_emp_h)
        assert cb_start.status_code == 200
        t_after = client.get(f"/api/tickets/{net_tid}").json()
        assert t_after["first_callback_at"] is not None
        assert t_after["response_time_seconds"] is not None
        assert t_after["sla_state"] in ("met", "breached")
