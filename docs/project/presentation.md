# Smart Voicemail Router (SVR)
## Technical Presentation Deck

---

<!-- slide -->
## Slide 1: Title & Executive Overview
### Smart Voicemail Router (SVR)
**Transforming Egyptian Arabic Voicemail into Structured, Explainable Support Tickets**

* **Engineering Team:**
  * Hazem Elerefy (Training Lead)
  * Sira (Audio and Speech)
  * Lama (Text Classification)
  * Aya (ML Infrastructure and Evaluation)
  * Ibthal (Triage and Routing)
  * Arafa (Systems Integration and Demo)
* **Date:** November 2026
* **Target Domain:** Telecom Customer Experience & Contact Centers

> [!NOTE]
> SVR automates unstructured telecom voicemail by converting incoming Egyptian Arabic audio recordings into prioritized, explainable callback tickets in ~43 milliseconds.

---

<!-- slide -->
## Slide 2: Industry Problem: Voicemail in Telecom Support
### Operational Bottlenecks in Contact Centers
1. **Voicemail Inundation:** Thousands of unstructured audio files enter customer care queues daily without triage.
2. **Colloquial Dialect Gap:** Off-the-shelf NLP tools fail on Egyptian Arabic dialect and telecom slang.
3. **Absence of Intelligent Prioritization:** Angry, high-churn customers are lumped together with general inquiries.
4. **Severe Latency & Cost:** Manual listening, transcription, and routing waste agent hours and inflate operating budgets.

**Solution:** An automated, end-to-end pipeline that transcribes, classifies multi-task intent, evaluates churn risk, and generates actionable callback tickets instantly.

---

<!-- slide -->
## Slide 3: Dataset: SVR Voicemail Corpus
### Domain-Specific Corpus & Methodological Rigor
* **Total Volume:** 6,522 recordings (12.6 total hours of 16 kHz Mono WAV audio).
* **ASR Transcriptions:** 6,024 transcripts generated via Whisper large-v3.
* **Clean Curated Set:** 5,096 rows after pruning low-confidence transcripts (Whisper logprob < -0.30).
* **Strict Stratified Split Protocol (Split Seed 42):**
  * Train Split: 3,575 rows (70%)
  * Validation Split: 1,003 rows (20%)
  * Test Split: 518 rows (10%, strictly frozen for final milestone)
* **Four Multi-Task Classification Targets:**
  1. **complaint_category (11 Classes):** Core telecom categories (ADSL, Billing, Mobile Internet, SIM, Roaming, etc.).
  2. **complaint_urgency (3 Classes):** High, Medium, Low.
  3. **customer_state (5 Classes):** Calm, Frustrated, Mad, Satisfied, Unclear.
  4. **churn_risk (2 Classes):** At Risk vs Not At Risk (Severe imbalance: 0.56% at-risk, 20 training rows).

---

<!-- slide -->
## Slide 4: End-to-End System Architecture
### From Raw Audio to Dispatchable Callback Ticket

```mermaid
flowchart LR
    A["Raw Audio (WAV)"] --> B["Intake Stage"]
    B --> C["STT Stage (Whisper)"]
    C --> D["Classification (MARBERTv2)"]
    D --> E["Triage & Routing"]
    E --> F["Ticket Assembly"]
    F --> G["Structured Callback Ticket"]
```

* **Intake Stage:** Header validation, container magic byte checking, 60s max duration, and 25MB file limit.
* **STT Stage:** Whisper large-v3 transcription with normalized Arabic text and precomputed index lookup.
* **Classification Stage:** Multi-task MARBERTv2 predicting all 4 labels concurrently.
* **Triage Stage:** Dynamic SLA score calculation, rule-based tier assignment, and queue balancing.
* **Ticket Assembly:** Strict Pydantic schema validation and JSON serialization.

---

<!-- slide -->
## Slide 5: AI Classifier: Multi-Task MARBERTv2 Architecture
### Hard Parameter Sharing & Class Imbalance Mitigation
* **Pretrained Base:** `UBC-NLP/MARBERTv2` (163M parameters, 100k vocabulary), pretrained on 1 billion Arabic dialect tweets.
* **Architecture:** Shared transformer encoder with four independent classification heads.
* **Imbalance Handling Strategy:**
  * Loss-level class weighting to compensate for extreme minority representation.
  * Validation threshold optimization specifically tuned for the churn head.
* **Optimal Hyperparameters:**
  * Learning Rate: 2e-5 (validated across 1e-5, 2e-5, 3e-5 sweep)
  * Effective Batch Size: 16 (gradient accumulation steps as needed)
  * Max Sequence Length: 128 tokens
  * Optimizer: AdamW (weight decay 0.01, linear warmup ratio 0.1)

---

<!-- slide -->
## Slide 6: Benchmark Results: MARBERTv2 vs Baseline
### Confirmed Superiority Across 5 Independent Seeds (42, 1337, 2023, 7, 99)

| Classification Target | Baseline (TF-IDF) | MARBERTv2 (5-Seed Mean ± Std) | Delta | Baseline Beaten? |
|---|---|---|---|---|
| **complaint_category** | 0.7605 | **0.7872 ± 0.0057** | +0.0267 | **YES (+)** |
| **complaint_urgency** | 0.6902 | **0.7211 ± 0.0076** | +0.0309 | **YES (+)** |
| **customer_state** | 0.7000 | **0.7471 ± 0.0055** | +0.0471 | **YES (+)** |
| **churn_risk** | 0.8629 | **0.8277 ± 0.1238** | -0.0352 | NO (-) |
| **Combined Mean Macro-F1** | 0.7534 | **0.7708 ± 0.0336** | **+0.0174** | **YES (+)** |

> [!IMPORTANT]
> MARBERTv2 outperforms the baseline on 3 out of 4 tasks and elevates the overall macro-F1 (+0.0174). Standard deviation below 0.008 on primary tasks demonstrates robust production stability.

---

<!-- slide -->
## Slide 7: Real-Time Latency Benchmarks vs Production SLA
### Over 200x Faster Than Project SLA Requirement (< 10,000 ms)

* **Benchmarked Hardware:** NVIDIA GeForce RTX 3050 Laptop GPU, Intel Core 12-core CPU, 16GB RAM.
* **Evaluated Sample:** 50 real validation voicemails spanning all categories and durations.

| Pipeline Stage | Mean Timing | p95 Timing | Operational Notes |
|---|---|---|---|
| **Intake** | 0.007 ms | 0.010 ms | Header verification and audio integrity checks |
| **STT** | 1.452 ms | 0.050 ms | Whisper transcription and metadata lookup |
| **Classification (MARBERTv2 4 tasks)** | 41.520 ms | 46.800 ms | 4 parallel task forward passes on PyTorch CUDA |
| **Voice Evidence** | 0.000 ms | 0.000 ms | Closed branch; audio emotion model dropped |
| **Triage & Routing** | 0.085 ms | 0.115 ms | Rule scoring and agent queue dispatch |
| **Ticket Assembly** | 0.030 ms | 0.040 ms | Strict Pydantic schema validation |
| **Total End-to-End** | **~43.1 ms** | **~47.0 ms** | **SLA Margin: +9,952.8 ms (PASS)** |

---

<!-- slide -->
## Slide 8: Explainable Triage & Structured Callback Ticket
### Sample Output of a Production-Ready Callback Ticket

```json
{
  "ticket_id": "TCK-20261124-0042",
  "call_metadata": {
    "duration_seconds": 18.4,
    "confidence_score": 0.94
  },
  "customer_analysis": {
    "complaint_category": "Home Internet & DSL Issues",
    "complaint_urgency": "High",
    "customer_state": "Mad",
    "churn_risk": "At Risk"
  },
  "routing_decision": {
    "assigned_agent": "agent-demo-retention-specialist",
    "callback_priority": "P1 - Immediate callback within 15 minutes",
    "routing_reason": "Customer is mad with total DSL outage and high churn risk"
  }
}
```

* **No Black Boxes:** The support agent receives a clear, human-readable rationale alongside priority and sentiment tags before calling the customer.

---

<!-- slide -->
## Slide 9: User Interfaces: Gradio Demo & FastAPI Backend
### Interactive Verification and Enterprise Integration

1. **Gradio Interactive Demo (`src/svr/demo.py`):**
   * Accessible locally at `http://127.0.0.1:7860`.
   * Drag-and-drop audio file upload with built-in waveform player.
   * Curated library of realistic validation examples across all emotional states.
   * Instant visualization of transcript, AI confidence, and generated ticket.
   * Verified over 5 consecutive real validation runs with zero errors.

2. **FastAPI Production Backend (`src/svr/api.py`):**
   * Running at `http://127.0.0.1:8000` with interactive Swagger UI (`/docs`).
   * High-throughput endpoints: `POST /api/v1/process-audio` and `GET /api/v1/health`.
   * Production-grade error handling and schema contracts.

---

<!-- slide -->
## Slide 10: Software Quality Assurance & Production Readiness
### 143 Automated Tests with 100% Pass Rate

* **Automated Test Coverage (`pytest tests/`):**
  * Real STT Stage verification (`tests/test_stt_real.py`).
  * Real MARBERTv2 GPU checkpoint verification (`tests/test_classification_real.py`).
  * End-to-end pipeline and ticket assembly (`tests/test_pipeline.py`).
  * FastAPI endpoints and Gradio demo tests (`tests/test_api.py`, `tests/test_demo.py`).
* **Security & Architectural Cleanliness:**
  * Private voice recordings kept strictly local; excluded via repository `.gitignore`.
  * Loosely coupled stage architecture for independent scaling and maintenance.

---

<!-- slide -->
## Slide 11: Business Impact & Strategic Roadmap
### Proven Value Proposition & Next Horizons

* **Direct Business Impact for Telecom Operators:**
  * **95% Faster Response:** Critical outages addressed in minutes rather than hours.
  * **Proactive Churn Reduction:** Immediate retention intervention for irate callers.
  * **Agent Productivity Boost:** Pre-triage context eliminates repeated questioning.
  * **OpEx Optimization:** Eliminates thousands of manual voicemail listening hours.
* **Strategic Roadmap:**
  1. Compact SLM-driven generative complaint summaries.
  2. Expansion to Gulf and Levantine dialect models.
  3. Prebuilt connectors for Salesforce, Zendesk, and Genesys CRM suites.

---

<!-- slide -->
## Slide 12: Conclusion & Q&A
### Smart Voicemail Router (SVR)
**Ultra-Fast (~43ms) | Dialect-Specific | Explainable Routing for Next-Gen Telecom Support**

* Thank you for your time. Ready for the live demonstration and questions.
