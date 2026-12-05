"""Tests for Milestone 3 Specialist AI Copilot, read-only E2E tools, pre-warming, RBAC, and farewells."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi.testclient import TestClient

from svr_platform.api.main import create_app
from svr_platform.services.classification import MARBERTv2ClassifierService
from svr_platform.services.copilot import SpecialistCopilotService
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
            "probabilities": _make_probs("complaint_urgency", "high", 0.89),
        },
        "customer_state": {
            "label": "frustrated",
            "probabilities": _make_probs("customer_state", "frustrated", 0.90),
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


def _build_app(test_settings, db_manager, *, captured_prompts: list[Any] | None = None):
    stt = WhisperSTTService(
        transcriber_override=lambda _audio, _fmt: {
            "text": "الشبكة ضعيفة جدا والراوتر بيفصل كل شوية",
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

    def _predict(text_norm: str):
        if "فاتورة" in text_norm or "رصيد" in text_norm:
            return _pred("billing_and_charges")
        return _pred("network_and_connectivity")

    clf = MARBERTv2ClassifierService(
        models_dir=test_settings.svr_models_dir,
        repo_root=test_settings.repo_root,
        allow_validated_artifact_fallback=False,
        predictor_override=_predict,
    )

    learner = PostCallLearningService(
        ollama_url=test_settings.ollama_url,
        ollama_model=test_settings.qwen_model_id,
        low_memory_mode=True,
        analyzer_override=lambda payload: {
            "call_summary": f"Attempt #{payload.get('attempt_number')} analyzed.",
            "resolution_summary": "Router DNS switched and line stabilized."
            if payload.get("outcome") == "resolved"
            else "",
            "problem_signature": "الشبكة ضعيفة والراوتر بيفصل - 4G/DSL router instability",
            "root_cause": "ISP DNS timeout + stale PPPoE session",
            "winning_intro": "أهلا بحضرتك من الدعم الفني، راجعنا حالة الخط وعندنا خطوة سريعة لحل التقطيع.",
            "diagnostic_questions": [
                "هل لمبة الإنترنت على الراوتر ثابتة أم بتومض؟",
                "هل جربت تفصل الراوتر 30 ثانية؟",
            ],
            "resolution_steps": [
                "Reset subscriber PPPoE port session from NOC tool.",
                "Ask subscriber to toggle router power and confirm speed test.",
            ],
            "verification_check": "Confirm stable ping and browsing.",
            "failure_reason": "Customer not beside router during call."
            if payload.get("outcome") == "follow_up"
            else "",
            "failed_steps": ["Remote ping test without physical power cycle"]
            if payload.get("outcome") == "follow_up"
            else [],
            "what_to_avoid": "Do not close ticket without verifying router LOS LED."
            if payload.get("outcome") == "follow_up"
            else "",
            "recommended_next_step": "Call back after 5 PM when customer is at home."
            if payload.get("outcome") == "follow_up"
            else "",
            "learned_lesson": "Port reset resolves stale PPPoE drops.",
        },
    )

    def _copilot_chat(mode: str, messages: list[dict[str, str]], is_json: bool) -> str:
        if captured_prompts is not None:
            captured_prompts.append((mode, messages))
        if is_json:
            payload = json.loads(messages[-1]["content"])
            playbooks = payload.get("matched_playbooks") or []
            antipatterns = payload.get("failure_antipatterns") or []
            warnings = [
                f"Avoid: {ap.get('what_to_avoid')}" for ap in antipatterns if ap.get("what_to_avoid")
            ]
            if payload.get("mode") == "follow_up_retry":
                warnings.insert(0, "Prior callback attempt did not finish reset because customer was away.")
            if playbooks:
                top = playbooks[0]
                return json.dumps(
                    {
                        "matched_playbook": True,
                        "intro": top.get("winning_intro")
                        or "أهلا بحضرتك من فريق الدعم الفني، هنحل المشكلة سوا دلوقتي.",
                        "questions": top.get("diagnostic_questions")
                        or ["هل لمبة الراوتر ثابتة الآن؟"],
                        "steps": top.get("resolution_steps")
                        or ["إعادة ضبط الجلسة من النظام ثم اختبار السرعة."],
                        "warnings": warnings,
                        "confidence_note": f"Matched playbook ({top.get('support_count', 1)}x solved).",
                        "narrative_summary": "خطة الحل الجاهزة بناء على الحالات المماثلة المحلولة.",
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                {
                    "matched_playbook": False,
                    "intro": "أهلا بحضرتك من فريق الدعم، نعتذر عن أي إزعاج وهنراجع المشكلة حالا.",
                    "questions": ["متى بدأت المشكلة بالتحديد؟", "هل تظهر على كل الأجهزة؟"],
                    "steps": ["فحص حالة الخط", "تسجيل القراءات والتحقق مع العميل"],
                    "warnings": warnings,
                    "confidence_note": "No close solved playbook yet; discovery checklist ready.",
                    "narrative_summary": "دليل استكشاف أولي قبل الاتصال بالمشترك.",
                },
                ensure_ascii=False,
            )
        ctx_msg = next((m["content"] for m in messages if m["content"].startswith("READ_ONLY_CONTEXT=")), "")
        return f"Read-only copilot analysis ready. Context length={len(ctx_msg)}."

    copilot = SpecialistCopilotService(
        ollama_url=test_settings.ollama_url,
        ollama_model=test_settings.qwen_model_id,
        low_memory_mode=True,
        enabled=True,
        chat_override=_copilot_chat,
    )

    return create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
        post_call_learner=learner,
        copilot=copilot,
    )


def _upload_and_wait_ticket(client: TestClient, headers: dict[str, str], filename: str, duration_s: float = 1.6) -> str:
    up = client.post(
        "/api/voicemails",
        files={"file": (filename, make_wav_bytes(duration_s), "audio/wav")},
        headers={**headers, "Idempotency-Key": f"idem-{filename}"},
    )
    assert up.status_code in (200, 202), up.text
    tid = up.json()["ticket_id"]
    for _ in range(40):
        detail = client.get(f"/api/tickets/{tid}")
        if detail.status_code == 200 and detail.json()["status"] not in ("received", "processing"):
            return tid
        time.sleep(0.05)
    return tid


def test_copilot_prewarm_follow_up_farewell_and_rbac(test_settings, db_manager):
    captured: list[Any] = []
    app = _build_app(test_settings, db_manager, captured_prompts=captured)
    pw = test_settings.svr_bootstrap_password

    with TestClient(app) as client:
        # 1. Seed a solved playbook & failure anti-pattern from ticket #1 resolved by network agent
        sup_headers = _login(client, "network.supervisor@telecom.local", pw)
        t1_id = _upload_and_wait_ticket(client, sup_headers, "t1_seed.wav", 1.5)

        net_headers = _login(client, "ahmed.network@telecom.local", pw)
        start1 = client.post(f"/api/tickets/{t1_id}/callbacks/start", headers=net_headers)
        assert start1.status_code == 200, start1.text
        c1_id = start1.json()["call"]["id"]
        fin1 = client.post(
            f"/api/tickets/{t1_id}/callbacks/{c1_id}/finish",
            data={"outcome": "resolved", "specialist_note": "Reset PPPoE port session"},
            files={"file": ("cb1.wav", make_wav_bytes(2.2), "audio/wav")},
            headers=net_headers,
        )
        assert fin1.status_code == 200, fin1.text

        # Wait for post-call learning to store solution memory, and verify ticket #1 session got farewell!
        sess1_res = client.get(f"/api/assistant/sessions/by-ticket/{t1_id}")
        assert sess1_res.status_code == 200, sess1_res.text
        sess1_data = sess1_res.json()
        assert sess1_data["session"]["status"] == "completed"
        assert any(m["message_kind"] == "farewell" for m in sess1_data["messages"])

        kb_res = client.get("/api/assistant/knowledge")
        assert kb_res.status_code == 200, kb_res.text
        assert kb_res.json()["total"] >= 1

        # 2. New ticket #2 arrives -> should pre-warm with matched solved playbook & E2E citations
        sup_headers = _login(client, "network.supervisor@telecom.local", pw)
        t2_id = _upload_and_wait_ticket(client, sup_headers, "t2_new.wav", 1.7)

        # Network agent opens ticket #2 copilot session (already pre-warmed by pipeline!)
        net_headers = _login(client, "ahmed.network@telecom.local", pw)
        sess2_res = client.get(f"/api/assistant/sessions/by-ticket/{t2_id}")
        assert sess2_res.status_code == 200, sess2_res.text
        sess2_data = sess2_res.json()
        assert sess2_data["session"]["status"] == "active"
        assert sess2_data["session"]["prewarm_status"] == "ready"
        brief = sess2_data["session"]["brief"]
        assert brief is not None
        assert brief["matched_playbook"] is True
        assert len(brief["questions"]) >= 1
        assert len(brief["steps"]) >= 1
        assert any(
            m["message_kind"] == "prewarm_brief" and any(c.get("source_call_id") == c1_id for c in m["citations"])
            for m in sess2_data["messages"]
        )

        # 3. Follow-up callback generates retry brief + anti-pattern while staying active
        start2 = client.post(f"/api/tickets/{t2_id}/callbacks/start", headers=net_headers)
        assert start2.status_code == 200
        c2_id = start2.json()["call"]["id"]
        fin2 = client.post(
            f"/api/tickets/{t2_id}/callbacks/{c2_id}/finish",
            data={"outcome": "follow_up", "specialist_note": "Customer was out of house"},
            files={"file": ("cb2.wav", make_wav_bytes(2.0), "audio/wav")},
            headers=net_headers,
        )
        assert fin2.status_code == 200, fin2.text

        sess2_after_fu = client.get(f"/api/assistant/sessions/by-ticket/{t2_id}").json()
        assert sess2_after_fu["session"]["status"] == "active"
        assert any(m["message_kind"] == "retry_brief" for m in sess2_after_fu["messages"])

        # 4. E2E read-only trace + interactive copilot chat grounded on ticket + call history
        trace_res = client.get(f"/api/assistant/tickets/{t2_id}/trace")
        assert trace_res.status_code == 200, trace_res.text
        trace = trace_res.json()["trace"]
        assert trace["ticket_id"] == t2_id
        assert len(trace["callback_calls"]) == 1
        assert trace["callback_calls"][0]["call_id"] == c2_id

        sess2_id = sess2_after_fu["session"]["id"]
        chat_res = client.post(
            f"/api/assistant/sessions/{sess2_id}/messages",
            json={"content": "Why did the previous attempt fail and what should I ask now?"},
            headers=net_headers,
        )
        assert chat_res.status_code == 200, chat_res.text
        chat_payload = chat_res.json()
        assert "Read-only copilot analysis ready" in chat_payload["assistant_message"]["content"]
        # Verify READ_ONLY_CONTEXT sent to LLM carried E2E trace
        last_mode, last_msgs = captured[-1]
        assert last_mode == "chat"
        ctx_str = next(m["content"] for m in last_msgs if m["content"].startswith("READ_ONLY_CONTEXT="))
        assert t2_id in ctx_str and c2_id in ctx_str

        # 5. Main assistant list & per-user isolation + cross-agent RBAC 403 check
        net_list = client.get("/api/assistant/sessions").json()
        net_main_id = net_list["main_session"]["id"]
        assert len(net_list["ticket_sessions"]) >= 2

        bill_headers = _login(client, "sara.billing@telecom.local", pw)
        bill_list = client.get("/api/assistant/sessions").json()
        bill_main_id = bill_list["main_session"]["id"]
        assert bill_main_id != net_main_id
        assert client.get(f"/api/assistant/sessions/{net_main_id}/messages").status_code == 403
        assert client.get(f"/api/assistant/sessions/by-ticket/{t2_id}").status_code == 403
        assert client.get(f"/api/assistant/tickets/{t2_id}/trace").status_code == 403
        assert client.post(
            f"/api/assistant/sessions/{sess2_id}/messages",
            json={"content": "Should be blocked"},
            headers=bill_headers,
        ).status_code == 403

        # 6. Admin & Supervisor have 0 ticket side chats and get 403 on ticket copilot / callback / status mutations
        for manager_email in ("admin@telecom.local", "network.supervisor@telecom.local"):
            mgr_headers = _login(client, manager_email, pw)
            mgr_list = client.get("/api/assistant/sessions").json()
            assert mgr_list["main_session"]["title"] == "Main"
            assert mgr_list["total_ticket_sessions"] == 0
            assert mgr_list["ticket_sessions"] == []
            assert client.get(f"/api/assistant/sessions/by-ticket/{t2_id}").status_code == 403
            assert client.post(f"/api/tickets/{t2_id}/callbacks/start", headers=mgr_headers).status_code == 403
            assert (
                client.patch(
                    f"/api/tickets/{t2_id}",
                    json={"status": "resolved", "note": "Blocked for manager"},
                    headers=mgr_headers,
                ).status_code
                == 403
            )

        # Assigned specialist resolves via patch_ticket -> triggers farewell in specialist ticket session
        net_headers = _login(client, "ahmed.network@telecom.local", pw)
        patch_res = client.patch(
            f"/api/tickets/{t2_id}",
            json={"status": "resolved", "note": "Verified closed with customer."},
            headers=net_headers,
        )
        assert patch_res.status_code == 200, patch_res.text
        sess2_done = client.get(f"/api/assistant/sessions/by-ticket/{t2_id}").json()
        assert sess2_done["session"]["status"] == "completed"
        assert any(m["message_kind"] == "farewell" for m in sess2_done["messages"])
