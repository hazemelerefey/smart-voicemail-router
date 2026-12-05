"""Integration and RBAC tests for callback call recording, outcomes, and report endpoints."""

from __future__ import annotations

import time
from typing import Any

from fastapi.testclient import TestClient

from svr_platform.api.main import create_app
from svr_platform.services.classification import MARBERTv2ClassifierService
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


def _build_app(test_settings, db_manager):
    stt = WhisperSTTService(
        transcriber_override=lambda _audio, _fmt: {
            "text": "الشبكة ضعيفة جدا ومحتاج حل فوري",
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
        predictor_override=lambda _text_norm: _pred("network_and_connectivity"),
    )
    return create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
    )


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("svr_csrf")
    assert csrf
    return {"X-CSRF-Token": csrf}


def _upload_ready_ticket(client: TestClient, headers: dict[str, str], idem: str) -> dict[str, Any]:
    up = client.post(
        "/api/voicemails",
        files={"file": ("voicemail.wav", make_wav_bytes(1.5), "audio/wav")},
        headers={**headers, "Idempotency-Key": idem},
    )
    assert up.status_code == 202, up.text
    tid = up.json()["ticket_id"]
    for _ in range(40):
        detail = client.get(f"/api/tickets/{tid}").json()
        if detail["status"] in ("ready", "unassigned"):
            return detail
        time.sleep(0.02)
    raise AssertionError("Ticket pipeline did not reach ready state in time")


def test_callback_multi_attempt_follow_up_to_resolved_and_audio_encryption(test_settings, db_manager):
    app = _build_app(test_settings, db_manager)
    with TestClient(app) as client:
        sup_headers = _login(client, "network.supervisor@telecom.local", test_settings.svr_bootstrap_password)
        ticket = _upload_ready_ticket(client, sup_headers, "cb-e2e-1")
        assert ticket["status"] == "ready"
        ticket_id = ticket["id"]

        # Switch to the assigned Network specialist
        agent_headers = _login(client, "ahmed.network@telecom.local", test_settings.svr_bootstrap_password)

        # Attempt #1: Start -> finish as follow_up with encrypted WAV upload
        start1 = client.post(f"/api/tickets/{ticket_id}/callbacks/start", headers=agent_headers)
        assert start1.status_code == 200, start1.text
        call1_id = start1.json()["call"]["id"]
        assert start1.json()["call"]["attempt_number"] == 1
        assert start1.json()["ticket_status"] == "in_progress"

        # Idempotent start while already in_call returns the same call
        start1_again = client.post(f"/api/tickets/{ticket_id}/callbacks/start", headers=agent_headers)
        assert start1_again.status_code == 200
        assert start1_again.json()["call"]["id"] == call1_id

        wav1 = make_wav_bytes(2.2)
        fin1 = client.post(
            f"/api/tickets/{ticket_id}/callbacks/{call1_id}/finish",
            data={"outcome": "follow_up", "specialist_note": "Subscriber requested evening callback after router reset."},
            files={"file": ("call1.wav", wav1, "audio/wav")},
            headers=agent_headers,
        )
        assert fin1.status_code == 200, fin1.text
        assert fin1.json()["ticket_status"] == "follow_up"
        assert fin1.json()["callback_attempts_count"] == 1
        assert fin1.json()["report"]["outcome"] == "follow_up"

        # Audio streams cleanly and matches exact bytes after decryption
        audio_res = client.get(f"/api/callbacks/{call1_id}/audio")
        assert audio_res.status_code == 200
        assert audio_res.content == wav1

        # Ticket remains assigned to Network specialist while in follow_up
        t_after1 = client.get(f"/api/tickets/{ticket_id}").json()
        assert t_after1["status"] == "follow_up"
        assert t_after1["assigned_agent_id"] == ticket["assigned_agent_id"]

        # Listed in /api/reports/follow-up and absent from /api/reports/resolved
        fu_list = client.get("/api/reports/follow-up").json()
        assert fu_list["total"] == 1
        assert fu_list["items"][0]["ticket_id"] == ticket_id
        assert fu_list["items"][0]["call_id"] == call1_id
        assert fu_list["items"][0]["attempt_number"] == 1
        assert client.get("/api/reports/resolved").json()["total"] == 0

        # Attempt #2: Start follow-up call -> cancel -> start attempt #3 -> resolve
        start2 = client.post(f"/api/tickets/{ticket_id}/callbacks/start", headers=agent_headers)
        assert start2.status_code == 200
        call2_id = start2.json()["call"]["id"]
        assert start2.json()["call"]["attempt_number"] == 2

        cancel2 = client.post(
            f"/api/tickets/{ticket_id}/callbacks/{call2_id}/cancel",
            headers=agent_headers,
        )
        assert cancel2.status_code == 200
        assert cancel2.json()["outcome"] == "cancelled"
        assert client.get(f"/api/tickets/{ticket_id}").json()["status"] == "follow_up"

        start3 = client.post(f"/api/tickets/{ticket_id}/callbacks/start", headers=agent_headers)
        assert start3.status_code == 200
        call3_id = start3.json()["call"]["id"]
        assert start3.json()["call"]["attempt_number"] == 3

        wav3 = make_wav_bytes(1.8)
        fin3 = client.post(
            f"/api/tickets/{ticket_id}/callbacks/{call3_id}/finish",
            data={"outcome": "resolved", "specialist_note": "Reset APN profile; 4G speed verified."},
            files={"file": ("call3.wav", wav3, "audio/wav")},
            headers=agent_headers,
        )
        assert fin3.status_code == 200, fin3.text
        assert fin3.json()["ticket_status"] == "resolved"
        assert fin3.json()["callback_attempts_count"] == 3

        t_final = client.get(f"/api/tickets/{ticket_id}").json()
        assert t_final["status"] == "resolved"
        assert t_final["resolved_at"] is not None
        assert t_final["last_call_id"] == call3_id

        # Moved from follow-up to resolved reports
        assert client.get("/api/reports/follow-up").json()["total"] == 0
        res_list = client.get("/api/reports/resolved").json()
        assert res_list["total"] == 1
        assert res_list["items"][0]["call_id"] == call3_id
        assert res_list["items"][0]["attempt_number"] == 3

        # Supervisor confirms Network Care agent concurrent load was released
        sup_again = _login(client, "network.supervisor@telecom.local", test_settings.svr_bootstrap_password)
        agents = client.get("/api/agents", headers=sup_again).json()
        net_agent = next(a for a in agents if a["name"] == "Ahmed El-Masry")
        assert net_agent["current_load"] == 0


def test_callback_rbac_and_validation_guards(test_settings, db_manager):
    app = _build_app(test_settings, db_manager)
    with TestClient(app) as client:
        sup_headers = _login(client, "network.supervisor@telecom.local", test_settings.svr_bootstrap_password)
        ticket = _upload_ready_ticket(client, sup_headers, "cb-rbac-1")
        ticket_id = ticket["id"]

        # Start and finish a call as the assigned Network agent
        net_headers = _login(client, "ahmed.network@telecom.local", test_settings.svr_bootstrap_password)
        start = client.post(f"/api/tickets/{ticket_id}/callbacks/start", headers=net_headers)
        assert start.status_code == 200
        call_id = start.json()["call"]["id"]

        # Invalid outcome rejected with 422
        bad_out = client.post(
            f"/api/tickets/{ticket_id}/callbacks/{call_id}/finish",
            data={"outcome": "unknown_outcome"},
            headers=net_headers,
        )
        assert bad_out.status_code == 422

        # Invalid audio file rejected with 400
        bad_audio = client.post(
            f"/api/tickets/{ticket_id}/callbacks/{call_id}/finish",
            data={"outcome": "resolved"},
            files={"file": ("not_audio.txt", b"plain text", "text/plain")},
            headers=net_headers,
        )
        assert bad_audio.status_code == 400

        fin = client.post(
            f"/api/tickets/{ticket_id}/callbacks/{call_id}/finish",
            data={"outcome": "resolved"},
            files={"file": ("ok.wav", make_wav_bytes(1.1), "audio/wav")},
            headers=net_headers,
        )
        assert fin.status_code == 200

        # Billing agent cannot access, start, list, or stream Network agent's ticket callbacks
        bill_headers = _login(client, "sara.billing@telecom.local", test_settings.svr_bootstrap_password)
        assert client.get(f"/api/tickets/{ticket_id}/callbacks", headers=bill_headers).status_code == 403
        assert client.get(f"/api/callbacks/{call_id}/audio", headers=bill_headers).status_code == 403
        assert client.post(f"/api/tickets/{ticket_id}/callbacks/start", headers=bill_headers).status_code == 403
        assert client.get("/api/reports/resolved", headers=bill_headers).json()["total"] == 0
