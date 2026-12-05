"""Tests for Milestone 4 24/7 Proactive Observer, daily briefings, skill_learned notifications, and RBAC."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from svr_platform.api.main import create_app
from svr_platform.models import Agent, Organization, Ticket, Voicemail
from svr_platform.services.classification import MARBERTv2ClassifierService
from svr_platform.services.copilot import SpecialistCopilotService
from svr_platform.services.observer import ProactiveObserverService
from svr_platform.services.post_call_learning import PostCallLearningService
from svr_platform.services.stt import WhisperSTTService
from svr_platform.services.transcript_gate import TranscriptVerificationGate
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
            "label": "high",
            "probabilities": _make_probs("complaint_urgency", "high", 0.90),
        },
        "customer_state": {
            "label": "frustrated",
            "probabilities": _make_probs("customer_state", "frustrated", 0.91),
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


def _build_app(test_settings, db_manager):
    stt = WhisperSTTService(
        transcriber_override=lambda _audio, _fmt: {
            "text": "الشبكة واقعة خالص ومفيش انترنت من الصبح",
            "min_avg_logprob": -0.14,
            "max_no_speech_prob": 0.03,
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
        predictor_override=lambda _text_norm: _pred("network_and_connectivity"),
    )
    learner = PostCallLearningService(
        ollama_url=test_settings.ollama_url,
        ollama_model=test_settings.qwen_model_id,
        low_memory_mode=True,
        analyzer_override=lambda payload: {
            "call_summary": "Solved connectivity outage via tower reprovision.",
            "resolution_summary": "Line reprovisioned and verified.",
            "problem_signature": "Network drop on 4G tower handover",
            "root_cause": "Stale SIM HLR session",
            "winning_intro": "أهلا بحضرتك من الدعم الفني، راجعنا الخط وحلينا سبب الانقطاع.",
            "diagnostic_questions": ["هل تم إعادة تشغيل الهاتف بعد التحديث؟"],
            "resolution_steps": ["Refresh HLR profile and verify LTE attachment."],
            "verification_check": "Confirm data speeds.",
            "learned_lesson": "HLR refresh clears handover drops.",
        },
    )
    copilot = SpecialistCopilotService(
        ollama_url=test_settings.ollama_url,
        ollama_model=test_settings.qwen_model_id,
        low_memory_mode=True,
        enabled=False,
    )
    observer = ProactiveObserverService(enabled=True, interval_seconds=60)
    return create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
        post_call_learner=learner,
        copilot=copilot,
        observer=observer,
    )


def test_proactive_observer_sweep_dedup_briefings_skill_learned_and_rbac(test_settings, db_manager):
    app = _build_app(test_settings, db_manager)
    pw = test_settings.svr_bootstrap_password

    with TestClient(app) as client:
        # 1. Seed SLA aging, follow-up pending, category spike (>=3), and agent overload directly in DB
        with db_manager.session_factory() as db:
            org = db.scalar(select(Organization))
            assert org is not None
            net_agent = db.scalar(
                select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == "NET-01")
            )
            assert net_agent is not None
            net_agent.current_load = net_agent.capacity

            def _make_ticket(tag: str, **ticket_kwargs: Any) -> Ticket:
                vm = Voicemail(
                    organization_id=org.id,
                    file_name=f"{tag}.wav",
                    file_path=f"/tmp/{tag}.wav",
                    format="wav",
                    size_bytes=1024,
                    duration_seconds=3.0,
                    idempotency_key=f"idem-{tag}",
                    content_sha256=(tag.encode().hex() * 16)[:64].ljust(64, "0"),
                    encrypted=False,
                    created_by="system",
                )
                db.add(vm)
                db.flush()
                tk = Ticket(
                    voicemail_id=vm.id,
                    organization_id=org.id,
                    **ticket_kwargs,
                )
                db.add(tk)
                return tk

            old_time = datetime.now(timezone.utc) - timedelta(minutes=45)
            _make_ticket(
                "sla-critical",
                assigned_agent_id=net_agent.id,
                status="ready",
                complaint_category="network_and_connectivity",
                complaint_urgency="critical",
                customer_state="angry",
                summary="Aging critical outage",
                created_at=old_time,
                updated_at=old_time,
            )
            _make_ticket(
                "followup-pending",
                assigned_agent_id=net_agent.id,
                status="follow_up",
                complaint_category="network_and_connectivity",
                complaint_urgency="medium",
                customer_state="calm",
                summary="Follow-up pending callback",
                callback_attempts_count=1,
                created_at=old_time,
                updated_at=old_time,
            )
            # 3 recent tickets in billing_and_charges trigger anomaly spike
            for idx in range(3):
                _make_ticket(
                    f"billing-spike-{idx}",
                    status="ready",
                    complaint_category="billing_and_charges",
                    complaint_urgency="medium",
                    summary=f"Billing spike #{idx}",
                )
            db.commit()

        # 2. RBAC: agent cannot trigger manual observer sweep (403); supervisor/admin triggers it (200)
        net_headers = _login(client, "ahmed.network@telecom.local", pw)
        assert client.post("/api/assistant/observer/run", headers=net_headers).status_code == 403

        sup_headers = _login(client, "admin@telecom.local", pw)
        sweep1 = client.post("/api/assistant/observer/run", headers=sup_headers)
        assert sweep1.status_code == 200, sweep1.text
        cats_1 = {n["category"] for n in sweep1.json()["notifications"]}
        assert {"sla_risk", "follow_up_pending", "anomaly_spike", "workload_overload", "daily_briefing"} <= cats_1

        # Second immediate sweep must deduplicate cleanly (0 new notifications emitted)
        sweep2 = client.post("/api/assistant/observer/run", headers=sup_headers)
        assert sweep2.status_code == 200
        assert sweep2.json()["emitted_count"] == 0

        # Supervisor receives notifications with source_type="agent" + location metadata, while Main Chat stays clean (0 messages)
        sup_list = client.get("/api/assistant/notifications").json()
        assert sup_list["unread_count"] >= 4
        assert sup_list["total"] >= 4
        for notif_item in sup_list["items"]:
            assert notif_item["payload"]["source_type"] == "agent"
            assert notif_item["payload"].get("location_type")
            assert notif_item["payload"].get("location_href")
        sup_sessions = client.get("/api/assistant/sessions").json()
        assert sup_sessions["main_session"]["title"] == "Main"
        sup_main_msgs = client.get(f"/api/assistant/sessions/{sup_sessions['main_session']['id']}/messages").json()
        assert sup_main_msgs["messages"] == []

        # Restore Network agent capacity so newly uploaded voicemail routes cleanly to Ahmed El-Masry (NET-01)
        with db_manager.session_factory() as db:
            for net_ag in db.scalars(select(Agent).where(Agent.employee_code.like("NET-%"))).all():
                net_ag.current_load = 0
            db.commit()

        # 3. Upload + finish a resolved callback -> emits skill_learned notification into Main Assistant
        up = client.post(
            "/api/voicemails",
            files={"file": ("obs_cb.wav", make_wav_bytes(1.6), "audio/wav")},
            headers={**sup_headers, "Idempotency-Key": "obs-cb-1"},
        )
        assert up.status_code == 202
        t_new_id = up.json()["ticket_id"]
        for _ in range(40):
            det = client.get(f"/api/tickets/{t_new_id}")
            if det.status_code == 200 and det.json()["status"] not in ("received", "processing"):
                break
            time.sleep(0.05)

        net_headers = _login(client, "ahmed.network@telecom.local", pw)
        s_cb = client.post(f"/api/tickets/{t_new_id}/callbacks/start", headers=net_headers)
        assert s_cb.status_code == 200, s_cb.text
        c_id = s_cb.json()["call"]["id"]
        f_cb = client.post(
            f"/api/tickets/{t_new_id}/callbacks/{c_id}/finish",
            data={"outcome": "resolved", "specialist_note": "Refreshed HLR profile"},
            files={"file": ("cb_done.wav", make_wav_bytes(2.0), "audio/wav")},
            headers=net_headers,
        )
        assert f_cb.status_code == 200, f_cb.text

        net_notifs = client.get("/api/assistant/notifications").json()
        assert any(n["category"] == "skill_learned" and n["call_id"] == c_id for n in net_notifs["items"])

        # 4. Daily briefing scoping (agent gets scope=agent) & mark-read + cross-user RBAC
        agent_brief = client.post("/api/assistant/briefing/generate", headers=net_headers)
        assert agent_brief.status_code == 200
        assert agent_brief.json()["payload"]["scope"] == "agent"
        net_notif_id = agent_brief.json()["id"]

        bill_headers = _login(client, "sara.billing@telecom.local", pw)
        assert (
            client.post(f"/api/assistant/notifications/{net_notif_id}/read", headers=bill_headers).status_code
            == 403
        )

        # Network agent marks single notification read then marks all read
        net_headers = _login(client, "ahmed.network@telecom.local", pw)
        r1 = client.post(f"/api/assistant/notifications/{net_notif_id}/read", headers=net_headers)
        assert r1.status_code == 200 and r1.json()["is_read"] is True
        r_all = client.post("/api/assistant/notifications/read-all", headers=net_headers)
        assert r_all.status_code == 200
        after_all = client.get("/api/assistant/notifications").json()
        assert after_all["unread_count"] == 0
