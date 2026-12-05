"""Tests for CPU speaker diarization, vector solution memory, and post-call self-improving learning."""

from __future__ import annotations

import io
import time
import wave
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from svr_platform.api.main import create_app
from svr_platform.models import Organization
from svr_platform.services.classification import MARBERTv2ClassifierService
from svr_platform.services.diarization import CallbackDiarizationService
from svr_platform.services.memory import AgentMemoryService, LocalEmbeddingClient
from svr_platform.services.post_call_learning import PostCallLearningService
from svr_platform.services.solution_memory import SolutionMemoryService
from svr_platform.services.stt import WhisperSTTService
from svr_platform.services.transcript_gate import TranscriptVerificationGate
from svr_platform.taxonomy import TRAINED_CLASSES_BY_FIELD
from tests.conftest import make_wav_bytes


def _make_two_speaker_wav_bytes(sr: int = 16000) -> bytes:
    """Create a 16 kHz mono WAV with two acoustically distinct syllabic speakers separated by silence."""
    t1 = np.linspace(0.0, 1.4, int(1.4 * sr), endpoint=False, dtype=np.float32)
    env1 = 0.55 + 0.45 * np.sin(2.0 * np.pi * 4.5 * t1)
    spk1 = 0.28 * env1 * (np.sin(2.0 * np.pi * 125.0 * t1) + 0.5 * np.sin(2.0 * np.pi * 250.0 * t1))
    silence = np.zeros(int(0.8 * sr), dtype=np.float32)
    t2 = np.linspace(0.0, 1.4, int(1.4 * sr), endpoint=False, dtype=np.float32)
    env2 = 0.55 + 0.45 * np.sin(2.0 * np.pi * 5.0 * t2)
    spk2 = 0.28 * env2 * (np.sin(2.0 * np.pi * 230.0 * t2) + 0.6 * np.sin(2.0 * np.pi * 1610.0 * t2) + 0.4 * np.sin(2.0 * np.pi * 2530.0 * t2))

    pcm = np.concatenate([spk1, silence, spk2])
    pcm_i16 = (np.clip(pcm, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16)
    return buf.getvalue()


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


def test_diarization_separates_two_distinct_speakers():
    wav_bytes = _make_two_speaker_wav_bytes()
    turn_idx = {"n": 0}

    def _transcribe(_audio: bytes, _fmt: str) -> dict[str, Any]:
        turn_idx["n"] += 1
        if turn_idx["n"] == 1:
            return {"text": "أهلا بحضرتك معاك فريق الدعم الفني في الشبكة"}
        return {"text": "عندي الشبكة واقعة خالص ومش لاقي إشارة 4G"}

    stt = WhisperSTTService(transcriber_override=_transcribe)
    diarizer = CallbackDiarizationService()
    res = diarizer.diarize_and_transcribe(wav_bytes, "wav", stt)

    assert len(res.segments) >= 2
    roles = {s.role for s in res.segments}
    assert roles == {"specialist", "customer"}
    assert "[Specialist" in res.full_transcript
    assert "[Customer" in res.full_transcript


def test_diarization_separates_short_pause_single_mic_conversation():
    """Verify CPU diarizer splits rapid alternating turns separated by 0.35s single-mic pauses."""
    sr = 16000
    t_turn = np.linspace(0.0, 1.1, int(1.1 * sr), endpoint=False, dtype=np.float32)
    env_a = 0.55 + 0.45 * np.sin(2.0 * np.pi * 4.2 * t_turn)
    voice_a = 0.28 * env_a * (np.sin(2.0 * np.pi * 120.0 * t_turn) + 0.5 * np.sin(2.0 * np.pi * 240.0 * t_turn))
    env_b = 0.55 + 0.45 * np.sin(2.0 * np.pi * 4.8 * t_turn)
    voice_b = 0.28 * env_b * (
        np.sin(2.0 * np.pi * 245.0 * t_turn)
        + 0.65 * np.sin(2.0 * np.pi * 1720.0 * t_turn)
        + 0.45 * np.sin(2.0 * np.pi * 2680.0 * t_turn)
    )
    pause = np.zeros(int(0.35 * sr), dtype=np.float32)
    pcm = np.concatenate([voice_a, pause, voice_b, pause, voice_a])
    pcm_i16 = (np.clip(pcm, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16)

    turn_idx = {"n": 0}

    def _transcribe(_audio: bytes, _fmt: str) -> dict[str, Any]:
        turn_idx["n"] += 1
        if turn_idx["n"] == 1:
            return {"text": "أهلا بحضرتك معاك فريق الدعم الفني"}
        if turn_idx["n"] == 2:
            return {"text": "الإنترنت عندي بيفصل كل شوية"}
        return {"text": "تم تنشيط الخط، ممكن تجرب الخدمة الآن؟"}

    stt = WhisperSTTService(transcriber_override=_transcribe)
    diarizer = CallbackDiarizationService()
    res = diarizer.diarize_and_transcribe(buf.getvalue(), "wav", stt)

    assert res.speaker_count == 2
    assert len(res.segments) >= 2
    assert {s.role for s in res.segments} == {"specialist", "customer"}


def test_post_call_learning_reinforces_playbooks_stores_failures_and_evicts_gpu(test_settings, db_manager):
    events: list[str] = []

    class _TrackingSTT(WhisperSTTService):
        def unload(self) -> None:
            events.append("stt_unload")
            super().unload()

    turn_calls = {"n": 0}

    def _stt_cb(_audio: bytes, _fmt: str) -> dict[str, Any]:
        turn_calls["n"] += 1
        if turn_calls["n"] % 2 == 1:
            return {"text": "أهلا بحضرتك معاك فريق الشبكة، ممكن نراجع إعدادات ال APN"}
        return {"text": "عملت إعادة ضبط لل APN والشبكة رجعت شغالة كويس"}

    stt = _TrackingSTT(low_memory_mode=True, transcriber_override=_stt_cb)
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
        predictor_override=lambda _tn: _pred("network_and_connectivity"),
    )
    mem = AgentMemoryService(embed_client=LocalEmbeddingClient(use_ollama=False), enabled=True)
    sol_mem = SolutionMemoryService(embed_client=mem.embed_client)

    def _analyzer(payload: dict[str, Any]) -> dict[str, Any]:
        events.append("llm_analyze")
        if payload["outcome"] == "resolved":
            return {
                "call_summary": "Verified 4G APN configuration and restored data connectivity.",
                "resolution_summary": "Guided subscriber to reset APN settings and toggle airplane mode.",
                "problem_signature": "4G data drop solved via APN reset and airplane toggle",
                "root_cause": "Stale APN PDP context after cell tower handoff.",
                "winning_intro": "أهلا بحضرتك، خلينا نراجع إعدادات الشبكة مع بعض في دقيقة.",
                "diagnostic_questions": ["هل علامة ال 4G ظاهرة جنب الشبكة؟"],
                "resolution_steps": ["Reset APN profile to default", "Toggle airplane mode 10s"],
                "verification_check": "Subscriber confirmed mobile data speed restored.",
                "learned_lesson": "APN reset resolves post-handoff 4G stalls quickly.",
            }
        return {
            "call_summary": "Customer did not have SIM PIN available during first callback.",
            "problem_signature": "4G outage unresolved when customer away from handset",
            "failure_reason": "Customer could not reboot handset during driving.",
            "failed_steps": ["Attempted remote diagnostic while phone was locked in car"],
            "what_to_avoid": "Do not start APN reset walkthrough while subscriber is driving.",
            "recommended_next_step": "Confirm subscriber is stationary at home before APN reset.",
            "learned_lesson": "Verify subscriber readiness before starting device steps.",
        }

    learner = PostCallLearningService(low_memory_mode=True, analyzer_override=_analyzer)
    app = create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
        memory_service=mem,
        solution_memory=sol_mem,
        post_call_learner=learner,
    )

    def _upload_and_ready(client: TestClient, headers: dict[str, str], idem: str, dur_s: float) -> str:
        up = client.post(
            "/api/voicemails",
            files={"file": (f"{idem}.wav", make_wav_bytes(dur_s), "audio/wav")},
            headers={**headers, "Idempotency-Key": idem},
        )
        assert up.status_code == 202
        tid = up.json()["ticket_id"]
        for _ in range(40):
            st = client.get(f"/api/tickets/{tid}").json()["status"]
            if st in ("ready", "unassigned"):
                return tid
            time.sleep(0.02)
        raise AssertionError("Voicemail pipeline timeout")

    two_spk_wav = _make_two_speaker_wav_bytes()

    with TestClient(app) as client:
        client.post(
            "/api/auth/login",
            json={"email": "network.supervisor@telecom.local", "password": test_settings.svr_bootstrap_password},
        )
        sup_h = {"X-CSRF-Token": client.cookies["svr_csrf"]}
        tid1 = _upload_and_ready(client, sup_h, "learn-t1", 1.5)

        client.post(
            "/api/auth/login",
            json={"email": "ahmed.network@telecom.local", "password": test_settings.svr_bootstrap_password},
        )
        ag_h = {"X-CSRF-Token": client.cookies["svr_csrf"]}

        # 1. Ticket 1 resolved -> creates solved_playbook; verify GPU eviction before LLM
        c1 = client.post(f"/api/tickets/{tid1}/callbacks/start", headers=ag_h).json()["call"]["id"]
        f1 = client.post(
            f"/api/tickets/{tid1}/callbacks/{c1}/finish",
            data={"outcome": "resolved", "specialist_note": "Reset APN"},
            files={"file": ("cb1.wav", two_spk_wav, "audio/wav")},
            headers=ag_h,
        )
        assert f1.status_code == 200
        assert "stt_unload" in events and "llm_analyze" in events
        assert events.index("stt_unload") < events.index("llm_analyze")

        kb1 = client.get("/api/assistant/knowledge?memory_type=solved_playbook").json()
        assert kb1["total"] == 1
        assert kb1["items"][0]["source_ticket_id"] == tid1
        assert kb1["items"][0]["source_call_id"] == c1
        assert kb1["items"][0]["support_count"] == 1

        # 2. Ticket 2 uploaded sequentially so NET-01 (Ahmed) takes it -> reinforces existing playbook (support_count == 2)
        client.post(
            "/api/auth/login",
            json={"email": "network.supervisor@telecom.local", "password": test_settings.svr_bootstrap_password},
        )
        sup_h = {"X-CSRF-Token": client.cookies["svr_csrf"]}
        tid2 = _upload_and_ready(client, sup_h, "learn-t2", 1.8)
        client.post(
            "/api/auth/login",
            json={"email": "ahmed.network@telecom.local", "password": test_settings.svr_bootstrap_password},
        )
        ag_h = {"X-CSRF-Token": client.cookies["svr_csrf"]}

        c2 = client.post(f"/api/tickets/{tid2}/callbacks/start", headers=ag_h).json()["call"]["id"]
        f2 = client.post(
            f"/api/tickets/{tid2}/callbacks/{c2}/finish",
            data={"outcome": "resolved", "specialist_note": "Reset APN again"},
            files={"file": ("cb2.wav", two_spk_wav, "audio/wav")},
            headers=ag_h,
        )
        assert f2.status_code == 200
        kb2 = client.get("/api/assistant/knowledge?memory_type=solved_playbook").json()
        assert kb2["total"] == 1
        assert kb2["items"][0]["support_count"] == 2
        assert kb2["items"][0]["success_count"] == 2
        assert set(kb2["items"][0]["linked_call_ids"]) == {c1, c2}

        # 3. Ticket 3 follow_up -> creates failure_antipattern
        client.post(
            "/api/auth/login",
            json={"email": "network.supervisor@telecom.local", "password": test_settings.svr_bootstrap_password},
        )
        sup_h = {"X-CSRF-Token": client.cookies["svr_csrf"]}
        tid3 = _upload_and_ready(client, sup_h, "learn-t3", 2.1)
        client.post(
            "/api/auth/login",
            json={"email": "ahmed.network@telecom.local", "password": test_settings.svr_bootstrap_password},
        )
        ag_h = {"X-CSRF-Token": client.cookies["svr_csrf"]}

        c3 = client.post(f"/api/tickets/{tid3}/callbacks/start", headers=ag_h).json()["call"]["id"]
        f3 = client.post(
            f"/api/tickets/{tid3}/callbacks/{c3}/finish",
            data={"outcome": "follow_up", "specialist_note": "Driving, call later"},
            files={"file": ("cb3.wav", two_spk_wav, "audio/wav")},
            headers=ag_h,
        )
        assert f3.status_code == 200
        kb_fail = client.get("/api/assistant/knowledge?memory_type=failure_antipattern").json()
        assert kb_fail["total"] == 1
        assert kb_fail["items"][0]["source_ticket_id"] == tid3
        assert kb_fail["items"][0]["source_call_id"] == c3
        assert len(kb_fail["items"][0]["failed_steps"]) >= 1
        assert kb_fail["items"][0]["what_to_avoid"]

        # Verify CallbackCall segments + report updated cleanly
        cb1_list = client.get(f"/api/tickets/{tid1}/callbacks").json()
        assert cb1_list[0]["processing_status"] == "completed"
        assert len(cb1_list[0]["diarized_segments"]) >= 2
        assert cb1_list[0]["report"]["learned_memory_id"] == kb1["items"][0]["id"]

        # 4. Vector search returns both playbooks and failure anti-patterns
        with db_manager.session_factory() as ses:
            org = ses.query(Organization).first()
            assert org is not None
            search_res = sol_mem.search(
                ses,
                org.id,
                "4G data drop solved via APN reset",
                category="network_and_connectivity",
            )
            assert len(search_res.playbooks) == 1
            assert search_res.playbooks[0].source_call_id == c1
            assert len(search_res.antipatterns) == 1
            assert search_res.antipatterns[0].source_call_id == c3
