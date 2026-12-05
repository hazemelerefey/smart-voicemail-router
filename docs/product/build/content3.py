"""Content, part 3: chapters 9 to 13 and appendices A to D."""

CH9 = [
    ("h1", "9. Verification, Measured Results and Evidence"),
    ("p", "Every metric in this chapter traces directly to a recorded evaluation artifact, automated test run, live API response, or browser audit. Unmet targets and known measurement defects are reported explicitly alongside passing results."),
    ("h2", "9.1 Evaluation dataset and split discipline"),
    ("p", "Offline training and validation use the **SVR Voicemail Corpus** (`dataset_version v2`, `split_seed 42`). From `6,522` recorded clips (`12.63` hours), Whisper transcription generated `6,024` transcripts, excluding `655` low-logprob samples (`< -0.30`) to freeze a clean `5,096`-row corpus split stratified `70/20/10` into `3,575` training, `1,003` validation, and `518` held-out test rows."),
    ("bul", [
        "All recordings are simulated with acted emotions and carry zero real subscriber personal data.",
        "The `518`-row test split is protected by a SHA-256 `once_guard` (`runs/test_evaluations.json`) and remained **untouched** across all development, calibration, and benchmarks.",
        "`memory.py` rejects any training-seed path containing `test`, `val`, or `validation`, preventing evaluation leakage into episodic memory.",
    ]),
    ("h2", "9.2 Classification and routing accuracy (validation split)"),
    ("p", "Across an independent five-seed validation re-run (`seeds 42, 1337, 2023, 7, 99`, `AdamW`, learning rate `2e-5`, max sequence length `128`), four single-task MARBERTv2 heads achieved a combined macro-F1 mean of `0.7907`, outperforming an EgyBERT fair re-run (`0.6718`), a TF-IDF baseline (`0.7534`), and a rejected multi-task Kendall model (`0.7554`)."),
    ("fig", "fig_f1.png", 6.2, "Deployed ONNX INT8 vs PyTorch FP32 MARBERTv2 (seed 99) validation macro-F1 (1,003 rows) against AI9 release gates."),
    ("tbl", "Production checkpoint (seed 99) validation macro-F1: PyTorch FP32 and deployed ONNX INT8", ["Classification head", "PyTorch FP32", "Deployed ONNX INT8", "AI9 gate", "Validation support / notes"], [
        ["`complaint_category` (11)", "0.7903", "0.7847", ">= 0.75", "1,003 rows (Pass)"],
        ["`complaint_urgency` (3)", "0.7196", "0.7055", ">= 0.70", "1,003 rows (Pass)"],
        ["`customer_state` (4 scored)", "0.7505", "0.7487", ">= 0.70", "1,002 scored; 1 `unclear` excluded (Pass)"],
        ["`churn_risk` (2)", "0.9162", "0.9162", ">= 0.80", "Only 7 `at_risk` rows in validation (Pass; low positive support)"],
        ["Combined mean", "0.7941", "0.7888", ">= 0.75", "All 4 release gates cleared; ONNX delivers 2.18x CPU speedup"],
    ], [4.0, 2.2, 2.6, 2.0, 5.6], {"first_col_bold": True}),
    ("p", "On the FP32 validation run at threshold `0.50`, historical 3-skill routing agreement reached `89.33%` (`896/1,003`, target `>= 80%`), priority bucket agreement reached `75.45%` (`1,002` scored), and the human-review rate was `8.37%` (`84/1,003`, target `<= 20%`). On `churn_risk`, validation contains only `7` `at_risk` samples (`5` TP, `0` FP, `2` FN, `996` TN; precision `1.0000`, recall `0.7143`, F1 `0.8333`), requiring pilot verification on real retention calls."),
    ("p", "Per-head validation temperature scaling improved calibration: `complaint_category` (`T = 0.753`) cut Expected Calibration Error (ECE) from `0.1060` to `0.0453`, `complaint_urgency` (`T = 1.137`) cut ECE from `0.0458` to `0.0305`, `churn_risk` (`T = 1.013`) improved from `0.0021` to `0.0019`, and `customer_state` (`T = 0.995`) measured `0.0303` versus `0.0261`."),
    ("h2", "9.3 Pipeline latency benchmarks"),
    ("p", "CPU ONNX INT8 classification alone ran at `105.3 ms` median (`170.8 ms` `p95`, vs `229.8 ms / 374.1 ms` PyTorch), with deterministic priority, routing, and brief rules under `20 ms`. Under the v2 GPU stack (`Cohere` INT8 + `qwen2.5:3b` + pre-warmed ONNX on RTX 3050 `6 GB`), end-to-end intake finished in `2,326.4 ms` wall time (`1,791.2 ms` processing, `2,133 MiB` peak VRAM)."),
    ("fig", "fig_latency.png", 6.2, "Controlled 36-ticket pipeline comparison (28 November 2026 baseline, qwen2.5:3b) versus the 30-second p95 SLA target."),
    ("tbl", "Controlled 36-ticket benchmark modes (28 November 2026 baseline, qwen2.5:3b)", ["Mode", "Ready", "Unassigned", "p50 (s)", "p95 (s)", "Within 30 s"], [
        ["`mode_1`: legacy full LLM pass", "36", "0", "16.34", "69.87", "27 / 36 (75.0%)"],
        ["`mode_2`: direct raw MARBERT (no LLM)", "27", "9 (25.0%)", "10.10", "15.41", "36 / 36 (100.0%)"],
        ["`mode_3`: calibrated fallback baseline (qwen2.5:3b)", "34", "2 (5.56%)", "12.36", "43.59", "34 / 36 (94.44%)"],
    ], [5.8, 1.4, 2.4, 1.8, 1.8, 3.2], {"first_col_bold": True}),
    ("note", "Latency caveat.", "In the 28 November `36`-ticket comparison on `qwen2.5:3b`, `mode_3` kept `34` of `36` tickets (`94.44%`) within `30 s` (`31` fast-verified, `5` LLM-adjudicated), yet the `5` adjudicated tickets raised `p95` to `43.59 s` (`max 64.73 s`), above the `30 s` SLA target. A separate RTX 3050 `qwen2.5:3b` run reported `p50 = 14.3 s` / `p90 = 24.3 s` on fast-path tickets and `p95 = 30.2 s` across `11` adjudicated tickets. Re-running the 36-ticket benchmark on the new `gemma3:4b` stack is an acceptance condition (Chapter 13)."),
    ("h2", "9.4 Live Version 4.0 verification suite (5 December 2026)"),
    ("tbl", "Verification checks executed on the rebuilt Docker Version 4.0 release", ["Verification check", "Scope and test conditions", "Observed result"], [
        ["Live System Performance API", "`GET /api/system-performance` across `37` completed seeded operational and validation tickets", "`89.2%` Straight-Through E2E Success (`33 / 37`); `21.24 s` `p95` E2E (`3.30 s` median, `7.53 s` mean); `0.0%` error rate (`0` failed, `4` review); `100%` urgent readout (`0` breached urgent tickets, subject to `sla_state` match bug in Ch. 12); Admin `200`, Supervisor/Agent `403`"],
        ["Live multimodal Gemma 3 4B chat", "`POST /api/assistant/sessions/{id}/messages` with Egyptian Arabic query + PNG attachment", "`200 OK`; polite Egyptian Arabic guidance; `0` CJK characters; `0` `<think>` blocks; `0` backend fallback errors; image decoded in `12 ms`, `108` tokens at `37.35 tok/s`, `2.9 GB` `100%` GPU at `num_ctx=2,048`, unloaded to `0 MiB` via `keep_alive=0`"],
        ["Backend & infra pytest + CI guards", "`pytest backend/tests infra/tests -k \"not test_dev_keys_persist_across_settings_reloads\"` + static code guard", "`296 passed, 1 deselected, 0 failed` in `133.96 s` (`test_dev_keys_persist_across_settings_reloads` deselected under `.env` overrides; `238` static test functions expanded across fixtures); `0` em/en dashes and `0` empty `except: pass` blocks"],
        ["Frontend production build", "`cd frontend && npm run build` (`tsc -b && vite build`)", "Exited `0` in `781 ms` (`3,072` modules transformed)"],
        ["Multi-role live browser audit", "`http://localhost:3000` at `1440x900` across Admin, Department Supervisor, and Specialist", "`0` console errors, `0` uncaught page errors, `0` HTTP `>= 400` errors, `0` horizontal overflow; Supervisor blocked from `/system-performance` (`0` leaked metrics); `0` CJK and `0` `@@@` acoustic markers across all `5` specialist side chats; minor X-axis label crowding noted on narrow System Performance chart card"],
    ], [3.6, 5.2, 7.6], {"first_col_bold": True}),
]

CH10 = [
    ("h1", "10. Security, Privacy and Regulatory Alignment"),
    ("h2", "10.1 Regulatory posture and data residency"),
    ("p", "The project's pre-launch Data Protection Impact Assessment (`docs/DPIA.md`) aligns SVR System with **Egyptian Personal Data Protection Law (Law No. 151 of 2020)**, citing Articles `2`, `3`, and `6` (lawful basis, purpose limitation, storage limitation) and Articles `14` to `16` (cross-border transfer controls). Those statutory article citations are reproduced from `docs/DPIA.md` pending independent verification by operator legal counsel. The telecom operator acts as Data Controller, and all customer interactions remain under human control."),
    ("note", "Pre-launch legal gate.", "The training and evaluation dataset uses simulated voices with zero real subscriber PII. Legal counsel and Data Protection Officer sign-off, alongside refreshing `docs/DPIA.md` for v4 components, must precede live subscriber traffic."),
    ("h2", "10.2 Zero third-party AI exposure"),
    ("p", "All speech, classification, embedding, and conversational inference remains strictly inside the deployment boundary. `validate_loopback_url` constrains `OLLAMA_URL` to loopback interfaces (`127.0.0.1`, `localhost`, `::1`) or internal Docker `ollama` when `SVR_ALLOW_DOCKER_OLLAMA=1` is explicitly enabled, while ASR loaders enforce `local_files_only=True`."),
    ("h2", "10.3 Implemented security and access controls"),
    ("tbl", "Implemented cryptographic, session, and hardening controls", ["Security domain", "Implemented control"], [
        ["Passwords and authentication", "`bcrypt` (`cost = 12`) with constant-time dummy verification on unknown emails. `validate_password_strength` (`>= 10` chars, mixed case, digit, breached-password denylist) is implemented and unit-tested (`security.py`), with no user-creation or password-reset endpoint exposed in MVP"],
        ["Sessions and CSRF", "Random session tokens stored exclusively as SHA-256 hashes; `HttpOnly`, `SameSite=Lax` cookies (`Secure` enabled in Compose); `8`-hour sliding inactivity expiry; immediate revocation on logout, role change, or deactivation; double-submit `X-CSRF-Token` (`hmac.compare_digest`) + Origin/Referer checks"],
        ["Tenant and RBAC isolation", "All queries filter by `organization_id`; Specialists access only assigned cases (`403` IDOR block); Supervisors manage own department queues and scorecards (`403` on manager callback handling or Admin configuration)"],
        ["Audio encryption at rest", "Fernet (`AES-128-CBC` + `HMAC-SHA256`) encrypts all voicemail uploads and callback recordings; decrypted audio responses set `Cache-Control: no-store`. Production startup fails closed on placeholder `SVR_SECRET_KEY`, `SVR_ENCRYPTION_KEY`, or default passwords"],
        ["Rate limits and input validation", "Sliding-window rate limits: login (`10/min/IP` + lockout on the `5th` failed attempt within `15` minutes for `5` minutes), voicemail upload (`30/min/IP`), audit export (`10/min/IP`). Uploads enforce extension allowlists, byte/duration limits, `ffprobe` container verification, and Pydantic `extra=\"forbid\"` validation"],
        ["HTTP and frontend hardening", "`CSP` (`default-src 'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy: microphone=(self)`. CI guards prohibit `dangerouslySetInnerHTML` and tokens in browser web storage"],
        ["LLM output sanitization", "`llm_guard.py` enforces `\"think\": false`, removes non-AR/EN scripts in Copilot and Post-Call Learning, strips `<think>` blocks and `@` acoustic markers; Copilot executes read-only tools only"],
        ["Retention and audit trail", "Configurable retention policy (`90` days default via `retention_days`, purged by `ops/retention_purge.py` and logged as `retention_purged`); immutable `audit_events` history with old/new JSON diffs and CSV/JSON export"],
    ], [4.2, 12.2], {"first_col_bold": True}),
]

CH11 = [
    ("h1", "11. Operations, Deployment and Resilience"),
    ("h2", "11.1 Docker Compose runtime topology"),
    ("p", "Services communicate over an isolated `svr_internal` bridge network, exposing public traffic solely through Caddy (`80`/`443`) or local Nginx/Uvicorn ports in standalone deployments (Table 11.1)."),
    ("tbl", "Docker Compose services and responsibilities", ["Service", "Container / runtime", "Operational role"], [
        ["`postgres`", "`pgvector/pgvector:pg16`", "Relational database + `vector(1024)` HNSW index (`agent_solution_memory`)"],
        ["`redis`", "`redis:7-alpine` (`appendonly`, `noeviction`)", "Job queue (`ops/worker_runner.py`), WebSocket Pub/Sub, sliding rate-limit counters"],
        ["`backend`", "Python 3.11 + FastAPI + Uvicorn (`127.0.0.1:8000`)", "REST API, auth/RBAC, WebSocket hub, SLA/workforce/System Performance analytics"],
        ["`worker`", "Python 3.11 (`ops/worker_runner.py`, scalable replicas)", "Pre-warms ONNX sessions, runs voicemail pipeline, callback learning, and `60 s` Observer sweeps"],
        ["`frontend`", "Node 22 Vite build + `nginx:1.27-alpine` (`127.0.0.1:3000`)", "Bilingual `EN/AR` RTL/LTR operator SPA"],
        ["`ollama`", "`ollama/ollama:latest`", "Local inference server hosting `gemma3:4b` and `bge-m3:latest`"],
        ["`caddy`", "`caddy:2-alpine` (`docker-compose.prod.yml`)", "Automatic HTTPS reverse proxy"],
        ["`prometheus`, `grafana`", "`v2.55.1` (`30 d` retention) + `11.3.0` (`monitoring` profile)", "Optional telemetry (`:9090` / `:3001`) with `20 s` warning and `30 s` SLA alerting rules"],
    ], [3.0, 5.2, 8.2], {"first_col_bold": True}),
    ("h2", "11.2 Resilience, backups, and CI/CD gates"),
    ("bul", [
        "**Encrypted backup and restore (`ops/backup_restore.py`):** Produces Fernet-encrypted `tar.gz.enc` archives of PostgreSQL data, configuration, and encrypted audio alongside a SHA-256 manifest targeting `RPO <= 24 h` and `RTO <= 4 h` with quarterly restore drills.",
        "**CI/CD workflows (`.github/workflows/`):** `ci.yml` runs `pytest`, `pip-audit`, `tsc --noEmit`, Vite build, `npm audit`, and static code guards (zero em/en dashes, zero empty `except: pass`, zero web-storage tokens). `deploy.yml` builds multi-architecture GHCR container images.",
        "**Automated release gates:** Enforce validation macro-F1 floors (`category >= 0.75`, `urgency >= 0.70`, `state >= 0.70`, `churn >= 0.80`, `combined >= 0.75`), review rate `<= 20%`, and routing agreement `>= 80%`.",
    ]),
]

CH12 = [
    ("h1", "12. Limitations, Risks and Honest Boundaries"),
    ("p", "Every verified technical constraint, open code defect, and pending operational requirement is disclosed below to guide pilot gating."),
    ("tbl", "Verified technical limitations, defects, and required actions", ["Area", "Observed limitation or defect", "Impact and required remediation"], [
        ["Simulated dataset", "Training and validation rely on `5,096` acted recordings with zero live subscriber audio", "Field noise, background crosstalk, and live churn ratios will differ; evaluate in a bounded shadow pilot"],
        ["Untouched test split", "`518` held-out test rows remain unevaluated (`once_guard` unused)", "Generalization on held-out split unverified; execute one guarded test run before pilot launch"],
        ["Low `at_risk` churn support", "Validation holds only `7` `at_risk` samples (`+/- 0.0616` macro-F1 std across seeds)", "Monitor churn precision/recall closely on real cancellation calls"],
        ["Unmeasured ASR WER", "No standalone Egyptian Arabic Word Error Rate benchmark is recorded in repository evidence", "Measure WER against transcribed ground truth prior to full operator rollout"],
        ["Adjudication tail latency", "28 Nov `36`-ticket `qwen2.5:3b` `mode_3` run hit `p95 = 43.59 s` when `5` tickets adjudicated", "Re-benchmark the 36-ticket suite on `gemma3:4b`; retain `0.50 / 0.0` fallback-only settings"],
        ["SLA match bug in System Performance", "`system_performance.py:391-394` checks `\"on_time\"`/`\"completed_on_time\"`, whereas `sla.py` returns `\"met\"`", "Prevents `\"met\"` urgent cases from entering `urgent_sla_eval` (defaulting to `100%` when unbreached); patch `system_performance.py` to match `\"met\"` before pilot"],
        ["Validated prediction lookup fallback", "`classification.py` enables `allow_validated_artifact_fallback=True` (returns cached `seed_42` validation lookups if local checkpoints are missing)", "Verify `marbert_checkpoints_ready=true` on `/api/health` in deployment checks so live inference is guaranteed"],
        ["Supervisor scope on shared logs", "`/api/audit-logs*`, `/api/monitoring/*`, and `/api/agent/memory/*` permit Supervisors with org-level filtering only", "Add `department_id` scoping or restrict cross-department endpoints to Admin"],
        ["Minor runtime/guard gaps", "6 GB GPU compose defaults ONNX heads to `4` (vs `2` in `AGENTS.md`); `observer.py:422` checks non-taxonomy `'critical'` urgency (downgrading open aging `'high'` tickets to `'warning'`); `llm_guard.py` does not run on `adjudicator.py` and `copilot.py:396` checks `'angry'` vs `'mad'`", "Fix those minor code and compose mismatches cleanly prior to pilot launch"],
        ["DB text security & cron purge", "PostgreSQL text (`transcript`, `audit_events`) is plaintext (audio only is Fernet-encrypted), transcript PII redaction is unimplemented, and `retention_purge.py` requires external scheduling", "Enable volume/DB encryption, wire daily retention cron, and add PII redaction in Phase 2"],
        ["Stale DPIA and unsigned checklist", "`docs/DPIA.md` (`2026-11-24`) omits Cohere ASR, `gemma3:4b`, `bge-m3`, callbacks, and solution memory; checklist boxes remain open", "Refresh `docs/DPIA.md` for Version 4.0 and complete DPO/legal sign-off (Law 151/2020)"],
    ], [3.2, 6.4, 6.8], {"first_col_bold": True}),
]

CH13 = [
    ("h1", "13. Acceptance Conditions and Production Roadmap"),
    ("h2", "13.1 Pilot acceptance criteria"),
    ("p", "SVR System delivers an implemented, tested end-to-end care operations platform ready for pilot review upon closing four concrete pre-pilot gates:"),
    ("num", [
        "**Fresh `gemma3:4b` latency run:** Execute the `36`-ticket end-to-end benchmark on the `6 GB` GPU profile with `gemma3:4b` and verify `p95` meets operator SLA thresholds.",
        "**Single guarded test-split evaluation & ASR WER check:** Run the one-time SHA-256 guarded `518`-row test evaluation (`once_guard.py`) and record a standalone Egyptian Arabic ASR WER measurement.",
        "**Targeted pre-pilot code patches:** Fix the `system_performance.py` `'met'` SLA-state string match, scope or restrict Supervisor access on cross-department audit/monitoring/memory routes, align `ONNX` head count (`2`), fix `observer.py` `'high'` urgent severity and `copilot.py` `'mad'` check, and cover `adjudicator.py` with `llm_guard`.",
        "**Legal and operational readiness:** Refresh `docs/DPIA.md` for v4, obtain operator DPO and Egyptian Law 151/2020 counsel sign-off, wire `ops/retention_purge.py` daily cron, and complete a verified encrypted backup/restore drill (`RTO <= 4 h`).",
    ]),
    ("h2", "13.2 Production roadmap (Planned)"),
    ("p", "The capabilities in Table 13.1 are **Planned** post-pilot enhancements excluded from Version 4.0:"),
    ("tbl", "Planned post-pilot phases", ["Phase", "Planned capabilities", "Expected operational benefit"], [
        ["Phase 2: Telephony, CRM & Compliance Automation", "SIP/telephony CDR ingestion, bidirectional CRM sync, automated transcript PII redaction, and Compose-managed daily retention purge", "Removes manual file handling and strengthens privacy safeguards across stored text"],
        ["Phase 3: Multi-Operator Scale & Dialect Expansion", "Multi-tenant organization isolation, multi-node HA GPU pools, Gulf/Levantine Arabic support, and supervised human-gold retraining workflows", "Supports multi-carrier scale and continuous domain accuracy improvements"],
    ], [3.6, 7.2, 5.6], {"first_col_bold": True}),
]

APP_A = [
    ("h1", "Appendix A. Nomenclature and Abbreviations"),
    ("tbl", "Terms, acronyms, and platform definitions", ["Term", "Meaning"], [
        ["AI / LLM", "Artificial Intelligence / Large Language Model (local `gemma3:4b` via Ollama in Version 4.0)"],
        ["Anti-pattern", "`AgentSolutionMemory` entry distilled from a `follow_up` callback recording failed steps and cautions"],
        ["ASR / STT", "Automatic Speech Recognition / Speech-to-Text (`CohereArabicSTTService` INT8 or `faster-whisper`)"],
        ["CSRF", "Cross-Site Request Forgery; mitigated via double-submit cookie + `X-CSRF-Token` and Origin check"],
        ["Diarization", "Acoustic speaker separation separating Care Specialist and Customer turns in callback recordings"],
        ["DPIA", "Data Protection Impact Assessment (`docs/DPIA.md`, referencing Egyptian PDPL Law No. 151 of 2020)"],
        ["ECE", "Expected Calibration Error measuring alignment between predicted confidence and empirical accuracy"],
        ["FCR", "First-Call Resolution; resolved on attempt `1` (`20%` weight of employee performance scorecard)"],
        ["Gold Metric", "Straight-Through End-to-End Success Rate: share of completed cases traversing the pipeline cleanly without error or rework"],
        ["HNSW", "Hierarchical Navigable Small World approximate nearest-neighbor vector index (`pgvector`, cosine)"],
        ["IDOR", "Insecure Direct Object Reference; blocked via server-side tenant, department, and assignee ownership checks"],
        ["Macro-F1", "Unweighted average of per-class F1 scores across all classes of a classification head"],
        ["NTRA / ETSI / ITU-T", "National Telecommunication Regulatory Authority (Egypt) / European Telecom Standards Institute / ITU Standardization Sector"],
        ["ONNX INT8", "Open Neural Network Exchange 8-bit quantized CPU inference runtime (`~105.3 ms` median)"],
        ["Playbook", "`AgentSolutionMemory` guide distilled from a `resolved` callback recording verified opening, diagnostics, and fix steps"],
        ["RBAC", "Role-Based Access Control across Operations Admin, Department Supervisor, and Care Specialist"],
        ["SLA", "Service Level Agreement (`30,000 ms` `p95` pipeline SLA; `15 / 30 / 60 / 120` min callback targets)"],
        ["VAD", "Voice Activity Detection (`silero-vad`, offline CPU) removing silence and segmenting long audio"],
        ["VRAM", "GPU Video RAM (arbitrated within `6 GB` on the reference NVIDIA RTX 3050 profile via sequential unloading)"],
    ], [3.8, 12.6], {"first_col_bold": True}),
]

APP_B = [
    ("h1", "Appendix B. API Surface and Core Data Model"),
    ("h2", "B.1 HTTP and WebSocket API surface"),
    ("p", "The FastAPI backend (`backend/svr_platform/api/`) exposes `51` HTTP endpoints plus `1` real-time WebSocket stream (`/ws/queue`), totaling `52` route decorators. Mutating routes enforce double-submit CSRF tokens and strict Pydantic `extra=\"forbid\"` schemas."),
    ("tbl", "API route groups and verified RBAC boundaries", ["Group", "Endpoints", "Access control"], [
        ["Authentication (`3`)", "`POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`", "Public login (rate-limited); authenticated session"],
        ["Voicemail intake (`2`)", "`POST /api/voicemails`, `GET /api/voicemails/{id}/audio`", "All 3 roles upload; audio access scoped to owner/dept/Admin"],
        ["Tickets & corrections (`5`)", "`GET /api/tickets`, `GET /api/tickets/{id}`, `POST .../preview-correction`, `POST .../correct`, `PATCH /api/tickets/{id}`", "Specialist: own + active statuses only; Supervisor: own dept + review/assign/`closed`; Admin: org-wide + `closed`, blocked from callback states"],
        ["Callbacks & reports (`8`)", "`POST .../callbacks/start`, `POST .../finish`, `POST .../cancel`, `GET .../callbacks`, `GET /api/callbacks/{id}/audio`, `GET /api/reports/resolved`, `GET /api/reports/follow-up`, `GET /api/assistant/knowledge`", "Start/finish/cancel strictly assigned Specialist only (`403` Admin/Supervisor); read/reports/audio scoped by role/dept"],
        ["Workforce (`3`)", "`GET /api/departments`, `GET /api/departments/{slug_or_id}`, `GET /api/employees/{agent_id}/performance`", "Admin: all; Supervisor: own dept; Specialist: own scorecard"],
        ["System Performance & monitoring (`7` + `1` WS)", "`GET /api/system-performance`, `GET /api/monitoring/summary`, `GET /api/monitoring/models`, `GET /api/evaluation/runs`, `GET /api/metrics`, `GET /api/agent/memory/stats`, `GET /api/agent/memory/training-export`, `/ws/queue`", "`/api/system-performance` Admin-only (`403` otherwise); evaluation/monitoring/memory allow Admin + Supervisor (org-scoped); `/api/metrics` bearer or Admin/Supervisor"],
        ["Copilot & Observer (`11`)", "`GET /api/assistant/sessions`, `GET .../by-ticket/{id}`, `POST .../prewarm`, `GET/POST .../messages`, `GET .../tickets/{id}/trace`, `GET/POST .../notifications*`, `POST .../briefing/generate`, `POST .../observer/run`", "Ticket side chats, prewarm, and trace blocked (`403`) for **both** Admin and Supervisor; Main/notifications role-scoped; observer sweep Admin/Supervisor"],
        ["Admin, settings, audit (`12`)", "`GET/POST/PATCH /api/agents*`, `GET/PATCH /api/settings`, `GET/PUT .../skills`, `GET/PUT .../templates*`, `GET /api/audit-logs`, `GET /api/audit-logs/export`, `GET /api/health`", "Agent mutations, skills, templates, confidence/retention/sampling Admin-only (`403` Supervisor/Agent); kill switch & audit logs Admin + Supervisor; `/api/health` public"],
    ], [3.2, 7.6, 5.6], {"first_col_bold": True}),
    ("h2", "B.2 Core data model and memory schema"),
    ("tbl", "Primary relational and cognitive memory tables (scoped by organization_id)", ["Table(s)", "Key schema and foreign-key relationships"], [
        ["`organizations`, `departments`, `users`, `user_sessions`, `agents`", "Tenant root -> `4` departments (`is_technical`, `agent_context_prompt`) -> users (`role`, `department_id`, `linked_agent_id`, `token_version`) -> SHA-256 sessions -> `20` seeded specialists (`capacity=5`, `tech_skills`, `soft_skills`)"],
        ["`voicemails`, `tickets`, `assignments`", "`tickets.voicemail_id` unique FK -> `voicemails.id`; 4 prediction heads + calibrated confidence + priority + `sla_started_at`/`sla_due_at`/`first_callback_at`/`sla_delay_seconds` + `stage_status`/`stage_timing_ms` + `callback_attempts_count` + `last_call_id`"],
        ["`callback_calls`, `callback_reports`", "`callback_calls.ticket_id` + unique `(ticket_id, attempt_number)`, Fernet `file_path`, `diarized_segments_json`; `callback_reports.call_id` unique FK -> `callback_calls.id`, `learned_memory_id`"],
        ["`agent_solution_memory`", "`memory_type` (`solved_playbook` / `failure_antipattern`), `source_ticket_id` FK, `source_call_id` FK, PostgreSQL `embedding_vec vector(1024)` + HNSW cosine index (`ix_solution_mem_hnsw`), JSON fallback, `support_count`, `success_count`"],
        ["`memory_episodes`, `memory_semantic_entries`, `memory_procedural_rules`, `training_feedback_samples`", "Episodic weighted cases (`1.5`/`1.1`/`1.0`) via JSON + NumPy cosine `kNN`, domain glossary/boundaries, adjudication/STT rules, and `gold_human`/`silver_agent`/`bronze_high_conf` export tiers"],
        ["`agent_chat_sessions`, `agent_chat_messages`, `assistant_notifications`, `audit_events`, `ai_interaction_logs`", "Main + lazy ticket chats (`brief_json`), messages (`citations_json`), cooldown-deduped alerts, immutable old/new audit trail, and per-stage AI latency log"],
    ], [4.4, 12.0], {"first_col_bold": True}),
]

APP_C = [
    ("h1", "Appendix C. Reproducibility and Pre-Launch Checklist"),
    ("tbl", "Verification and pilot readiness status (5 December 2026)", ["Check domain", "Verification criterion", "Status"], [
        ["Build & static guards", "Frontend build (`npm run build`), CI guards (`0` em/en dashes, `0` empty `except: pass`, `0` web-storage tokens)", "Passed (`781 ms`, `3,072` modules; `0` guard hits)"],
        ["Automated tests", "Backend & infra `pytest` suite covering pipeline, RBAC, diarization, SLA, `llm_guard`, `/api/system-performance`", "Passed (`296 passed, 1 deselected`, `0` failed)"],
        ["Live multimodal AI & UI", "Live `gemma3:4b` multimodal Arabic check + 3-role browser audit (`admin`, `supervisor`, `specialist`)", "Passed (`200 OK`, `0` console/HTTP errors, `0` CJK/`@@@`)"],
        ["Artifact integrity", "`seed_99` ONNX export (`SHA256_MANIFEST.csv`), local `Cohere` INT8 / `silero-vad`, Ollama `gemma3:4b` + `bge-m3:latest`", "Verified in `ops/download_models.py` and Docker stack"],
        ["Held-out test gate", "Single SHA-256 guarded run across `518`-row held-out test split (`once_guard.py`)", "Pending (deferred to final pilot gate)"],
        ["`gemma3:4b` 36-ticket & WER run", "Re-run `36`-ticket latency benchmark under `gemma3:4b` and measure standalone Arabic ASR WER", "Pending (pilot acceptance condition)"],
        ["Patches, cron & DPIA", "Fix `system_performance.py` `'met'` bug, Supervisor log scope, `observer.py`/`copilot.py` checks; wire `retention_purge.py` cron; drill backup restore; refresh/sign `docs/DPIA.md`", "Pending (required before subscriber traffic)"],
    ], [3.4, 8.6, 4.4], {"first_col_bold": True}),
]

APP_D = [
    ("h1", "Appendix D. Metric Provenance and External Reference Notes"),
    ("p", "Every quantitative figure in this specification maps below to its repository source and distinguishes measured project metrics from external contextual benchmarks."),
    ("tbl", "Source provenance and verification scope", ["Evidence category", "Repository artifact(s)", "Provenance notes"], [
        ["Corpus & MARBERTv2 metrics (FP32 & ONNX INT8)", "`docs/MODEL-CARD.md` (lines `45-125`), `docs/BUILD-VERIFICATION.md` (`77-115`), `runs/eval_validation_production/eval_report.json`", "Measured on the simulated `1,003`-row validation split (`clean_training_val.csv`). Held-out test split (`518` rows) remains untouched."],
        ["Pipeline latency (`36`-ticket `qwen2.5:3b` & ONNX timings)", "`docs/evidence/calibration_and_36_ticket_comparison.json` (`28 Nov 2026`), `docs/ARCHITECTURE-AND-DEPLOYMENT.md` (`260`), `docs/MODEL-CARD.md` (`124`)", "Reflects `qwen2.5:3b` baseline (`mode_3` `p95 = 43.59 s` with `5` adjudicated cases; separate RTX 3050 run `14.3 s / 24.3 s / 30.2 s`) and standalone CPU ONNX timing (`105.3 ms / 170.8 ms`)."],
        ["v4 System Performance, `gemma3:4b` chat, tests, UI audit", "`docs/SVR-EVOLUTION-LEDGER.md` (`5 Dec 2026`), live API, `pytest`, multi-role browser audit", "Directly measured on the rebuilt v4 Docker stack (`5 Dec 2026`) against seeded/validation data; `100%` urgent health note subject to `system_performance.py:391-394` defect."],
        ["Telecom Egypt, NTRA, ETSI EG 202 057-1, ITU-T", "`docs/ARCHITECTURE-AND-DEPLOYMENT.md` (lines `250-261`)", "Contextual figures (`111`/`19777`, ISO 9001:2015, NTRA `48 h` response window, `92%-97%` response rate, `0.70-0.86` days escalated response, ETSI `20 s` target, ITU-T `F.748.67`/`G.114`/`Y.1541`) are cited from internal architecture notes without independent primary re-verification. No public second-level internal voicemail triage SLA exists."],
        ["Unverified / Unknown commercial metrics", "Product scope boundaries", "Market size (TAM), licensing/SaaS pricing, EGP/USD CAPEX/OPEX costs, live subscriber routing agreement, ASR WER, and operator labor-hour savings targets remain **unknown** and are intentionally omitted."],
    ], [3.8, 5.4, 7.2], {"first_col_bold": True}),
]
