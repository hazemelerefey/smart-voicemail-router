"""Tests for language/reasoning guard, multimodal chat forwarding, pipeline stations, and Admin System Performance."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi.testclient import TestClient

from svr_platform.api.main import create_app
from svr_platform.config import Settings
from svr_platform.database import DatabaseManager
from svr_platform.services.classification import MARBERTv2ClassifierService
from svr_platform.services.copilot import SpecialistCopilotService
from svr_platform.services.llm_guard import (
    has_forbidden_script,
    sanitize_ar_en_text,
    sanitize_nested_strings,
    strip_acoustic_markers,
    strip_thinking_tags,
)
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
        "complaint_category": {"label": category, "probabilities": _make_probs("complaint_category", category, 0.92)},
        "complaint_urgency": {"label": "high", "probabilities": _make_probs("complaint_urgency", "high", 0.91)},
        "customer_state": {"label": "mad", "probabilities": _make_probs("customer_state", "mad", 0.90)},
        "churn_risk": {"label": "at_risk", "probabilities": _make_probs("churn_risk", "at_risk", 0.93)},
    }


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("svr_csrf")
    assert csrf
    return {"X-CSRF-Token": csrf}


def test_llm_guard_strips_thinking_cjk_and_acoustic_markers() -> None:
    dirty = "<think>internal chain of thought</think> 。疑问是否有更多问题需要回答 @@@فراغ العميل محتاج متابعة @@@ضوضاء"
    assert has_forbidden_script(dirty) is True
    assert strip_thinking_tags(dirty).startswith("。疑问")
    assert strip_acoustic_markers("@@@فراغ أهلا بحضرتك @@@ضوضاء") == "أهلا بحضرتك"
    cleaned = sanitize_ar_en_text(dirty)
    assert "<think>" not in cleaned
    assert "疑问" not in cleaned
    assert "@@@" not in cleaned
    assert "العميل محتاج متابعة" in cleaned

    nested = sanitize_nested_strings(
        {
            "summary": "。疑问 العميل يشتكي من الشبكة @@@فراغ",
            "steps": ["فحص الراوتر", "。多余"],
        }
    )
    assert nested["summary"] == "العميل يشتكي من الشبكة"
    assert nested["steps"] == ["فحص الراوتر"]


def test_system_performance_rbac_pipeline_stations_and_multimodal_think_false(
    test_settings: Settings,
    db_manager: DatabaseManager,
    monkeypatch,
) -> None:
    captured_copilot: list[tuple[str, list[dict[str, Any]]]] = []
    stt = WhisperSTTService(transcriber_override=lambda _b, _f: {"text": "الشبكة بتفصل عندي دايما ومش عارف اتصل"})
    gate = TranscriptVerificationGate(
        reviewer_override=lambda ctx: {
            "thinking": "",
            "suspect_words": [],
            "corrected_text": ctx["current_text"],
            "confidence": 0.96,
            "is_coherent": True,
            "changes": [],
        }
    )
    clf = MARBERTv2ClassifierService(
        models_dir=test_settings.svr_models_dir,
        repo_root=test_settings.repo_root,
        allow_validated_artifact_fallback=False,
        predictor_override=lambda _t: _pred("network_and_connectivity"),
    )

    def _chat_override(mode: str, messages: list[dict[str, Any]], want_json: bool) -> str:
        captured_copilot.append((mode, messages))
        if want_json:
            return json.dumps(
                {
                    "matched_playbook": False,
                    "intro": "أهلاً بحضرتك، خلينا نراجع الشبكة مع بعض دلوقتي.",
                    "questions": ["هل المشكلة مستمرة في كل الأماكن؟"],
                    "steps": ["إعادة ضبط إعدادات الشبكة"],
                    "warnings": [],
                    "confidence_note": "توجيه مباشر.",
                    "narrative_summary": "خطة سريعة للمكالمة.",
                },
                ensure_ascii=False,
            )
        return "أهلاً بحضرتك، تم تحليل الصورة والبيانات بنجاح."

    copilot = SpecialistCopilotService(
        ollama_url=test_settings.ollama_url,
        ollama_model="gemma3:4b",
        low_memory_mode=True,
        enabled=True,
        chat_override=_chat_override,
    )
    app = create_app(
        settings=test_settings,
        db_manager=db_manager,
        stt_service=stt,
        transcript_gate=gate,
        classifier_service=clf,
        copilot=copilot,
    )
    pw = test_settings.svr_bootstrap_password

    with TestClient(app) as client:
        # 1. Admin creates a voicemail ticket
        adm_h = _login(client, "admin@telecom.local", pw)
        up = client.post(
            "/api/voicemails",
            files={"file": ("perf_v4.wav", make_wav_bytes(1.6), "audio/wav")},
            headers={**adm_h, "Idempotency-Key": "sys-perf-v4-1"},
        )
        assert up.status_code == 202
        tid = up.json()["ticket_id"]

        det = None
        for _ in range(40):
            r = client.get(f"/api/tickets/{tid}")
            if r.status_code == 200 and r.json()["status"] not in ("received", "processing"):
                det = r.json()
                break
            time.sleep(0.05)
        assert det is not None

        # Verify 6 ordered pipeline stations on TicketDetail
        station_keys = [s["key"] for s in det["pipeline_stations"]]
        assert station_keys == ["intake", "transcription", "ai_analysis", "routing", "callback_wait", "resolution"]
        assert det["pipeline_stations"][0]["status"] == "completed"
        assert det["pipeline_stations"][1]["duration_ms"] is not None

        # 2. Admin receives 200 on /api/system-performance with Gold Metric & station timings
        sp_res = client.get("/api/system-performance")
        assert sp_res.status_code == 200, sp_res.text
        sp = sp_res.json()
        assert 0.0 <= sp["end_to_end_success_rate"] <= 1.0
        assert sp["total_tickets"] >= 1
        assert sp["error_rate"] == 0.0
        assert sp["urgent_metrics"]["total"] >= 1
        assert [s["key"] for s in sp["stations"]] == station_keys
        assert any(row["ticket_id"] == tid for row in sp["recent_tickets"])

        # 3. Supervisor and Specialist receive 403 on /api/system-performance
        _login(client, "network.supervisor@telecom.local", pw)
        assert client.get("/api/system-performance").status_code == 403

        agt_h = _login(client, "ahmed.network@telecom.local", pw)
        assert client.get("/api/system-performance").status_code == 403

        # 4. Multimodal image forwarding in /api/assistant/sessions/{id}/messages
        main_id = client.get("/api/assistant/sessions").json()["main_session"]["id"]
        sample_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7+X8sAAAAASUVORK5CYII="
        msg_res = client.post(
            f"/api/assistant/sessions/{main_id}/messages",
            json={"content": "حلل الصورة المرفقة", "images": [f"data:image/png;base64,{sample_b64}"]},
            headers=agt_h,
        )
        assert msg_res.status_code == 200, msg_res.text
        _, sent_msgs = captured_copilot[-1]
        assert sent_msgs[-1]["images"] == [sample_b64]

    # 5. Live HTTP payload test verifying think=False on Ollama /api/chat
    captured_http: list[dict[str, Any]] = []

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"message": {"content": "<think>hidden</think>أهلاً بحضرتك، تحت أمرك."}}

    class _FakeClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_FakeClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, _url: str, json: dict[str, Any] | None = None) -> _FakeResp:
            if json is not None:
                captured_http.append(json)
            return _FakeResp()

    import httpx as _httpx

    monkeypatch.setattr(_httpx, "Client", _FakeClient)
    live_copilot = SpecialistCopilotService(ollama_model="gemma3:4b", enabled=True)
    out = live_copilot._call_ollama_chat(
        [{"role": "user", "content": "اختبار", "images": ["abc123"]}]
    )
    assert out == "أهلاً بحضرتك، تحت أمرك."
    assert captured_http[0]["think"] is False
    assert captured_http[0]["model"] == "gemma3:4b"
    assert captured_http[0]["messages"][0]["images"] == ["abc123"]
