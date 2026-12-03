# Smart Voicemail Router (SVR) - Complete Hierarchical Features Sheet

Extracted directly from the production codebase (`backend/svr_platform/`, `frontend/src/`, `ops/`, `docker-compose*.yml`, `.github/workflows/ci.yml`).

---

## Domain Hierarchy Overview

1. **Domain 1: Voicemail Intake & Audio Security** (4 features)
2. **Domain 2: Local-First Sequential AI Pipeline (6 GB VRAM Safe)** (6 features)
3. **Domain 3: Triage, Scoring, Routing & Callback Enablement** (5 features)
4. **Domain 4: Human-in-the-Loop Review & Continuous Learning** (4 features)
5. **Domain 5: Role-Based Operations Console & Bilingual UX** (6 features)
6. **Domain 6: Administration, Configuration & Governance** (5 features)
7. **Domain 7: Observability, Telemetry & Model Evaluation** (4 features)
8. **Domain 8: Infrastructure, Security Hardening & CI/CD** (5 features)

**Total:** 8 Domains | 39 Features | 29 FastAPI/WebSocket Endpoints | 17 Frontend Routes

---

## 1. Voicemail Intake & Audio Security

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F1.1 | Audio Capture | File Upload & Validation | Accepts `.wav`, `.mp3`, `.m4a`; client & server checks enforce `<= 25 MB` size and `<= 60 s` duration via FFprobe/FFmpeg; normalizes audio metadata (`16 kHz`, mono). | Supervisor, Admin | `POST /api/voicemails`, `backend/svr_platform/services/intake.py`, `voicemail-intake-sheet.tsx` |
| F1.2 | Audio Capture | In-Browser WAV Microphone Recorder | Captures live microphone input directly into 16 kHz PCM WAV using Web Audio API (`AudioContext` + `ScriptProcessorNode` / `AudioWorklet` path) with live RMS level meter and auto-stop at `60 s`. | Supervisor, Admin | `frontend/src/lib/wavRecorder.ts`, `voicemail-intake-sheet.tsx` |
| F1.3 | Deduplication | SHA-256 Idempotency | Computes content `SHA-256` hash (`sha256:<hex>`) on upload to prevent duplicate ticket creation on accidental double submits or retries. | System / API | `backend/svr_platform/api/main.py`, `backend/svr_platform/models.py` (`Voicemail.idempotency_key`) |
| F1.4 | Encryption at Rest | Fernet Encrypted Audio Storage & Streaming Playback | Encrypts raw audio immediately on disk as `storage/voicemails/<id>.wav.enc` (Fernet AES-128-CBC + HMAC-SHA256); decrypts in memory only during STT and authorized audio playback (`Range` / stream). | Supervisor, Admin, Assigned Agent (scoped) | `GET /api/voicemails/{voicemail_id}/audio`, `backend/svr_platform/crypto.py`, `voicemail-audio-player.tsx` |

---

## 2. Local-First Sequential AI Pipeline (6 GB VRAM Safe)

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F2.1 | Orchestration | VoiceGate Stateful Orchestrator | Executes `Plan -> Decrypt -> STT -> Normalize -> Classify -> Calibrate -> Adjudicate -> Priority/Route/Brief`, persists per-stage status/timing (`stage_status`, `stage_timing_ms`), and unloads GPU models sequentially to stay within 6 GB VRAM. | System / Worker | `backend/svr_platform/services/orchestrator.py`, `pipeline.py` |
| F2.2 | Speech-to-Text | Cohere Arabic ASR INT8 + Offline Silero VAD | Primary STT using `NAMAA-Space/cohere-transcribe-arabic-07-2026-int8` (`~2.7-3.2 GB` VRAM) with bundled offline `silero-vad` chunking (`<= 30 s` segments) for Egyptian Arabic + English code-switching; unloads VRAM immediately after STT. | System / Worker | `backend/svr_platform/services/stt.py` (`CohereArabicSTTService`), `factories.py` |
| F2.3 | Speech-to-Text | Multi-Backend STT Fallbacks | Supports CPU fallback `faster-whisper` (`Whisper large-v3` INT8, `language="ar"`, zero `initial_prompt` echoing), `cohere_bf16` (>=8 GB GPU), and `cohere_gguf` (CPU CLI). | System / Config | `backend/svr_platform/services/stt.py` (`WhisperSTTService`), `config.py` |
| F2.4 | Immutable Transcript | Text Normalization & Immutability Guard | Normalizes Arabic Unicode (alef/taa marbuta/diacritics), Hindu-Arabic digits, and detects `arabic` / `english` / `mixed` language mix. Preserves raw `stt_v1_json` immutable (`SVR_TRANSCRIPT_EDIT_ENABLED=false`). | System / Worker | `backend/svr_platform/services/text_norm.py`, `transcript_gate.py`, `agentic_gate.py` |
| F2.5 | Classification | 4-Head MARBERTv2 ONNX INT8 Classifier | Runs 4 single-task `UBC-NLP/MARBERTv2` (`seed_99`) heads on CPU ONNX INT8 (`0 GB` VRAM, bounded LRU `2` resident heads, `~0.85 GB` RSS) for `complaint_category` (11 classes), `complaint_urgency` (3), `customer_state` (5), `churn_risk` (2), with PyTorch `model.safetensors` fallback. | System / Worker | `backend/svr_platform/services/classification.py`, `ops/export_marbert_onnx.py` |
| F2.6 | Calibration & Fallback | Temperature Scaling + Conditional VoiceGate Adjudicator | Applies per-head logit temperature calibration (`models/temperature_calibration_seed99.json`); triggers `qwen2.5:3b` (`keep_alive=0`) + `bge-m3:latest` kNN (`k=7`) adjudicator ONLY when calibrated confidence `< 0.50` without altering unchanged probabilities. | System / Worker | `backend/svr_platform/services/adjudicator.py`, `context_layer.py`, `ops/fit_temperature_scaling.py` |

---

## 3. Triage, Scoring, Routing & Callback Enablement

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F3.1 | Prioritization | Deterministic Priority Scoring (0-6) & Queue Buckets | Scores urgency (`high +3`, `medium +2`, `low +1`), churn (`at_risk +2`), and customer state (`mad +1`, `frustrated +1` capped at 6) into buckets (`urgent`, `high`, `normal`, `low`) with human-readable `priority_reason` and `priority_signals`. | All Authenticated | `backend/svr_platform/services/priority.py` |
| F3.2 | Routing | Skill-Based Capacity & Seed-Order Agent Assignment | Maps all 11 complaint categories to 3 telecom skills (`Network`, `Billing`, `General`) and assigns the first eligible available agent with `current_load < capacity` by `seed_order`, recording an explainable `route_reason`. | System / Admin | `backend/svr_platform/services/routing.py`, `PUT /api/settings/skills` |
| F3.3 | Routing Gate | Multi-Field Confidence & Safety Gating | Gates auto-routing across `ROUTING_CRITICAL_FIELDS` (`complaint_category`, `complaint_urgency`, `churn_risk`) against `confidence_threshold`, kill-switch (`auto_routing_enabled`), transcript quality, and agent availability. | System / Supervisor / Admin | `backend/svr_platform/services/orchestrator.py` |
| F3.4 | Callback Brief | Bilingual Customer Request Summary & Script Generator | Populates structured Arabic/English `customer_request` and `suggested_script` from editable category templates with one-click clipboard copy for rapid specialist callbacks. | All Authenticated | `backend/svr_platform/services/brief.py`, `script_templates`, `ticket-detail.tsx` |
| F3.5 | Real-Time Updates | WebSocket Live Queue Push & SLA Countdown | Broadcasts pipeline state transitions via Redis Pub/Sub and FastAPI `/ws/queue` to update Overview, Callback Queue, Review Queue, Evaluation, and My Tickets in real time with SLA countdown badges. | All Authenticated | `WEBSOCKET /ws/queue`, `backend/svr_platform/api/ws.py`, `sla-badge.tsx` |

---

## 4. Human-in-the-Loop Review & Continuous Learning

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F4.1 | Escalation Queue | Dedicated Human Routing Queue | Lists only escalated tickets (`low_confidence`, `uncertain_transcript`, `missing_label`, `invalid_label`, `no_eligible_agent`, `kill_switch_active`, `processing_error`, `supervisor_requested`) with filter by reason, agent picker, and one-click resolve/assign. | Supervisor, Admin | `frontend/src/features/review-queue/index.tsx`, `PATCH /api/tickets/{ticket_id}` |
| F4.2 | Label Correction | Two-Step Impact Preview & Operator Label Correction | Allows supervisors/admins to preview routing & priority impact before saving label corrections across all 4 classification fields, updating `label_sources` (`model` -> `agent`) and active agent assignment atomically. | Supervisor, Admin | `POST /api/tickets/{ticket_id}/preview-correction`, `POST /api/tickets/{ticket_id}/correct` |
| F4.3 | Cognitive Memory | 4-Layer VoiceGate Memory (Reflexion & Rules) | Stores Working, Episodic (`memory_episodes`, `bge-m3` embeddings), Semantic (`memory_semantic_entries`), and Procedural (`memory_procedural_rules`) knowledge; operator corrections automatically teach new rules and update episodic trust weights. | Supervisor, Admin, System | `backend/svr_platform/services/memory.py`, `GET /api/agent/memory/stats` |
| F4.4 | Self-Training Loop | Silver/Gold Feedback Sample Collection & Export | Records every prediction and human correction in `training_feedback_samples` (`quality_tier`) and exports curated datasets in `JSONL` or `CSV` for future fine-tuning without touching the frozen test split. | Supervisor, Admin | `GET /api/agent/memory/training-export` |

---

## 5. Role-Based Operations Console & Bilingual UX

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F5.1 | Executive View | Operations Overview & Analytics Tabs | Displays 4 live KPI cards (`Urgent Now`, `Voicemails Processed`, `Escalated Review Rate`, `E2E Pipeline p95`), interactive Recharts distributions (Categories, Confidence Histogram, Customer State, Churn Risk), Top-of-Queue table, and per-stage latencies. | Supervisor, Admin | `frontend/src/features/overview/index.tsx`, `crosshair-chart.tsx` |
| F5.2 | Triage Workspace | Searchable Callback Queue & CSV Export | Filterable/searchable ticket queue by priority bucket, category, status, assigned agent, and full-text query with cursor pagination and client-side CSV export. | Supervisor, Admin | `frontend/src/features/queue/index.tsx`, `GET /api/tickets` |
| F5.3 | Case Inspection | Full Ticket Detail Workspace | Shows encrypted audio player, immutable transcript + normalization diff, 4-head probability/source breakdown, priority signals, routing rationale, callback brief, reassignment, and correction form. | Supervisor, Admin, Assigned Agent (scoped) | `frontend/src/features/tickets/ticket-detail.tsx`, `GET /api/tickets/{ticket_id}` |
| F5.4 | Specialist View | Scoped Agent Callback Queue (`/my-tickets`) | Gives specialist agents a clean, urgent-first queue containing strictly their own assigned tickets, audio playback, callback brief, and status transitions (`in_progress`, `resolved`). | Agent | `frontend/src/features/my-tickets/index.tsx`, `role-guard.tsx` |
| F5.5 | Bilingual & Theme | English / Egyptian Arabic (RTL + Bidi) & Dark/Light Theme | Instant EN/AR language toggle with automatic `dir="rtl"` layout flipping, Unicode bidi isolates (`U+2066...U+2069`) for inline technical terms, and Dark/Light/System theme switching. | All Users | `frontend/src/lib/i18n.ts`, `context/direction-provider.tsx`, `theme-provider.tsx` |
| F5.6 | Auxiliary Pages | Account, Support, Privacy & Terms Pages | Self-service profile/session overview (`/account`), operational guide (`/support`), and compliance pages (`/privacy`, `/terms`) alongside a global Command Search (`Ctrl+K`). | All Users | `frontend/src/routes/_authenticated/account.tsx`, `support.tsx`, `privacy.tsx`, `terms.tsx`, `command-menu.tsx` |

---

## 6. Administration, Configuration & Governance

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F6.1 | Workforce Routing | Agents, Capacity & Skill Mapping Management | Create/edit specialist agents, toggle shift availability, set concurrent ticket capacity and `seed_order`, and remap any of the 11 complaint categories to `Network`, `Billing`, or `General` skills. | Admin (view: Supervisor) | `frontend/src/features/admin/agents-page.tsx`, `GET/POST/PATCH /api/agents`, `GET/PUT /api/settings/skills` |
| F6.2 | System Policy | Thresholds, Retention, QA Sampling & Kill-Switch | Configure `confidence_threshold`, `retention_days`, `weekly_sample_rate` (`>=5%`), and trigger the `auto_routing_enabled` emergency kill-switch with confirmation dialog (routing all incoming tickets to manual review). | Admin | `frontend/src/features/admin/settings-page.tsx`, `GET/PATCH /api/settings` |
| F6.3 | Response Playbooks | Bilingual Callback Script Templates Editor | Edit Arabic and English `customer_request` and `suggested_script` templates per complaint category with automatic versioning. | Admin | `GET /api/settings/templates`, `PUT /api/settings/templates/{category}` |
| F6.4 | Compliance Trail | Immutable Audit Log & CSV/JSON Export | Records every login, logout, upload, status transition, label correction, agent update, and setting change with old/new JSON diffs, actor, and timestamp; filterable and exportable as CSV or JSON. | Supervisor, Admin | `frontend/src/features/audit-log/index.tsx`, `GET /api/audit-logs`, `GET /api/audit-logs/export` |
| F6.5 | QA Governance | Deterministic 5% Weekly Quality Sampling | Uses SHA-256 deterministic bucketing (`is_weekly_quality_sample`) to tag >=5% of tickets for quality auditing separately from human-review escalation metrics. | Supervisor, Admin | `backend/svr_platform/services/orchestrator.py` (`is_weekly_quality_sample`) |

---

## 7. Observability, Telemetry & Model Evaluation

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F7.1 | Live Telemetry | Real-Time 3-Model Telemetry Panel | Surfaces live health, run counts, p50/p95 latencies, overrides, and memory rule counts for `Cohere Arabic ASR`, `MARBERTv2`, and `VoiceGate Orchestrator` on `/evaluation`. | Supervisor, Admin | `GET /api/monitoring/models`, `ai-models-live-panel.tsx` |
| F7.2 | Benchmarking | Validation Macro-F1, Per-Skill F1 & Release Gates | Displays validation Per-Field Macro-F1, 5-seed fairness runs, churn at-risk precision/recall, and pass/fail release gates with `once_guard.py` protecting the frozen test split. | Supervisor, Admin | `GET /api/evaluation/runs`, `backend/svr_platform/eval/cli.py`, `once_guard.py`, `evaluation/index.tsx` |
| F7.3 | Alerting & Metrics | Prometheus Metrics & Alert Rules (`30s` p95 SLA) | Exposes `/api/metrics` (with optional Bearer token protection), `ops/prometheus-alerts.yml` (`p95 > 30s`, `API p95 > 2s`, `Human Review > 20%`, `Backend Down > 2m`), and `ops/grafana-dashboard.json` (`20s` early-warning line). | Supervisor, Admin, Ops | `GET /api/metrics`, `GET /api/monitoring/summary`, `monitoring-alerts-popover.tsx`, `ops/prometheus*.yml` |
| F7.4 | Healthcheck | System Readiness Probe | Reports database connectivity, active STT backend/model, MARBERTv2 checkpoint readiness, active WebSocket connections, and platform version. | Public / Docker Health | `GET /api/health` |

---

## 8. Infrastructure, Security Hardening & CI/CD

| ID | Category | Feature | Capabilities & Technical Details | Roles / Access | Code / Endpoint Evidence |
| --- | --- | --- | --- | --- | --- |
| F8.1 | Auth & RBAC | Argon2id + HttpOnly Cookie Sessions + CSRF + Role Guard | Hashes passwords with Argon2id, issues DB-backed sessions with `8h` inactivity expiry and `token_version` revocation, validates CSRF double-submit cookies on mutations, and enforces 3-role RBAC (`admin`, `supervisor`, `agent`). | All Users | `backend/svr_platform/auth.py`, `security.py`, `POST /api/auth/login`, `logout`, `GET /api/auth/me` |
| F8.2 | Security Hardening | Strict CSP, Rate Limiting, Loopback LLM Boundary & Path Guards | Enforces `script-src 'self'` CSP, blocks sensitive dotfiles/DB extensions, rate-limits login/upload, locks `OLLAMA_URL` to loopback or explicit internal Docker, and blocks default passwords in `production`. | System / Edge | `frontend/vite.config.ts`, `ops/Caddyfile`, `backend/svr_platform/config.py`, `api/main.py` |
| F8.3 | Async Scaling | Redis AOF Queue + Worker Runner + Crash Reaper | Decouples API uploads from GPU/CPU inference via Redis `RPOPLPUSH` queue, inflight ZSET lease tracking, and automatic stale-job recovery in `ops/worker_runner.py`. | System / Ops | `ops/worker_runner.py`, `docker-compose.yml` |
| F8.4 | Deployment & Ops | Multi-Profile Docker Compose & Lifecycle Scripts | Provides CPU (`docker-compose.yml` + `prod.yml`) and 6 GB VRAM GPU (`docker-compose.gpu-6gb.yml`) overlays, automated model downloader (`ops/download_models.py`), `backup_restore.py`, `retention_purge.py`, and rollback-safe `reprocess_tickets.py`. | Ops / DevOps | `docker-compose*.yml`, `ops/deploy_server.sh`, `ops/*.py` |
| F8.5 | CI/CD Pipeline | Automated Testing, Security & Static Hygiene Gates | GitHub Actions runs 276 pytest tests (`backend/tests` + `infra/tests`), `pip-audit`, `tsc --noEmit`, `vite build`, `npm audit --audit-level=high`, and static checks (0 em/en dashes, 0 empty `except: pass`, 0 `dangerouslySetInnerHTML`, 0 storage tokens). | Engineering / CI | `.github/workflows/ci.yml` |
