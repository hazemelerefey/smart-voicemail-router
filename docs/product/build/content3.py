"""Content, part 3: chapters 9 to 13 and appendices A to D."""

CH9 = [
    ("h1", "9. Verification, Measured Results and Evidence"),
    ("h2", "9.1 Evaluation dataset and split discipline"),
    ("p", "Corpus v2 has 5,096 simulated Egyptian Arabic cases (3,575 training, 1,003 validation and 518 held out). The project recorded 6,522 clips (12.63 h). After Whisper transcription and curation, the team froze the split. Model-generated reference labels were still under human audit when the held-out report was published."),
    ("h2", "9.2 Classification and routing accuracy (validation split)"),
    ("p", "In the fair re-run on validation, mean macro-F1 was 0.7907 for MARBERTv2, 0.6718 for EgyBERT, 0.7534 for TF-IDF and 0.7554 for the multi-task Kendall model. The seed-99 deployment comparison below uses the saved production checkpoint."),
    ("fig", "fig_f1.png", 5.6, "Seed-99 validation macro-F1 for ONNX INT8 and PyTorch FP32 against the release thresholds."),
    ("tbl", "Production checkpoint (seed 99) validation macro-F1: PyTorch FP32 and deployed ONNX INT8", ["Classification head", "PyTorch FP32", "Deployed ONNX INT8", "AI9 gate", "Validation support / notes"], [
        ["`complaint_category` (11)", "0.7903", "0.7847", ">= 0.75", "1,003 rows (Pass)"],
        ["`complaint_urgency` (3)", "0.7196", "0.7055", ">= 0.70", "1,003 rows (Pass)"],
        ["`customer_state` (4 scored)", "0.7505", "0.7487", ">= 0.70", "1,002 scored; 1 `unclear` excluded (Pass)"],
        ["`churn_risk` (2)", "0.9162", "0.9162", ">= 0.80", "Only 7 `at_risk` rows in validation (Pass; low positive support)"],
        ["Combined mean", "0.7941", "0.7888", ">= 0.75", "All 4 release gates cleared; ONNX delivers 2.18x CPU speedup"],
    ], [4.0, 2.2, 2.6, 2.0, 5.6], {"first_col_bold": True}),
    ("p", "At threshold 0.50, the FP32 validation run recorded 89.33% agreement for the historical three-skill mapping (896 of 1,003) and 8.37% review (84 of 1,003). Priority agreed on 75.45% of the 1,002 scored cases. The churn head recovered five of seven positives, with no false positives. The four-department routing policy requires its own evaluation."),
    ("p", "Temperature scaling reduced expected calibration error from 0.1060 to 0.0453 for category, 0.0458 to 0.0305 for urgency, 0.0021 to 0.0019 for churn and 0.0303 to 0.0261 for customer state."),
    ("h3", "Historical held-out evaluation", True),
    ("p", "The guarded run on 24 November evaluated five seeds from the earlier FP32 checkpoint set. Its combined macro-F1 was 0.8038 across seeds (standard deviation 0.0573). Seed 99 scored 0.8310. The single at-risk row makes the held-out churn score unsuitable for estimating live retention performance. The later fair re-run and deployed INT8 checkpoints were assessed on validation."),
    ("h2", "9.3 Pipeline latency benchmarks"),
    ("p", "In the CPU comparison, ONNX classification took 105.3 ms at the median and 170.8 ms at p95. PyTorch took 229.8 ms and 374.1 ms, respectively. Priority, routing and brief rules took under 20 ms. In a separate pre-warmed GPU intake check with Qwen, overall wall time was 2.33 s."),
    ("fig", "fig_latency.png", 6.2, "Controlled 36-ticket pipeline comparison (28 November 2026 baseline, qwen2.5:3b) versus the 30-second p95 SLA target."),
    ("tbl", "Controlled 36-ticket benchmark modes (28 November 2026 baseline, qwen2.5:3b)", ["Mode", "Ready", "Unassigned", "p50 (s)", "p95 (s)", "Within 30 s"], [
        ["`mode_1`: legacy full LLM pass", "36", "0", "16.34", "69.87", "27 / 36 (75.0%)"],
        ["`mode_2`: direct raw MARBERT (no LLM)", "27", "9 (25.0%)", "10.10", "15.41", "36 / 36 (100.0%)"],
        ["`mode_3`: calibrated fallback baseline (qwen2.5:3b)", "34", "2 (5.56%)", "12.36", "43.59", "34 / 36 (94.44%)"],
    ], [5.8, 1.4, 2.4, 1.8, 1.8, 3.2], {"first_col_bold": True}),
    ("note", "Fallback latency", "The calibrated Qwen configuration produced 34 ready tickets, and 34 of 36 completed within 30 s. Its aggregate p95 was 43.59 s and the maximum was 64.73 s. Five cases invoked language-model adjudication. These results apply to the November configuration."),
    ("h2", "9.4 Deployment verification", True),
    ("p", "The 5 December audit exercised the rebuilt deployment with seeded operational and validation cases. The System Performance p95 uses the processing-time values stored on tickets. The controlled benchmark in Section 9.3 has a fixed input set and a different runtime."),
    ("tbl", "Recorded checks on the 5 December deployment", ["Verification check", "Scope and test conditions", "Observed result"], [
        ["Live System Performance API", "`GET /api/system-performance` across `37` completed seeded operational and validation tickets", "33 of 37 straight-through (89.2%). Processing p95 21.24 s, median 3.30 s. Four review cases and zero failures. The urgent SLA readout is invalid for sign-off (Chapter 12). API access returned 200 for Admin and 403 for the other roles."],
        ["Live multimodal Gemma 3 4B chat", "`POST /api/assistant/sessions/{id}/messages` with Egyptian Arabic query + PNG attachment", "HTTP 200 for one Egyptian Arabic query with an image. The response contained no leaked reasoning tags or disallowed script. Gemma allocated about 2.9 GB on the GPU."],
        ["Backend & infra pytest + CI guards", "`pytest backend/tests infra/tests -k \"not test_dev_keys_persist_across_settings_reloads\"` + static code guard", "296 passed in 133.96 s. The settings-reload test was deselected because of environment overrides."],
        ["Frontend production build", "`cd frontend && npm run build` (`tsc -b && vite build`)", "Build succeeded. Vite transformed 3,072 modules."],
        ["Multi-role live browser audit", "`http://localhost:3000` at `1440x900` across Admin, Department Supervisor, and Specialist", "No console, page or HTTP errors in the recorded checks. The Supervisor account was blocked from System Performance. The audit noted crowded labels in the narrow performance chart card."],
    ], [3.6, 5.2, 7.6], {"first_col_bold": True}),
    ("p", "The seeded audit establishes that the measured paths were exercised in the deployment. Its 37-ticket mix does not establish peak concurrent throughput, independently verified field accuracy or callback performance on subscriber traffic. The final-stack pilot checks in Chapter 13 address the outstanding evidence."),
]

CH10 = [
    ("h1", "10. Security, Privacy and Regulatory Alignment"),
    ("h2", "10.1 Regulatory posture and data residency"),
    ("p", "The project DPIA assumes the operator is the data controller. Egypt's Personal Data Protection Law No. 151 of 2020 informs the review of lawful processing, retention, rights and data transfers. The operator must approve the basis for recording subscriber calls and processing the associated voicemail, transcript and callback records."),
    ("note", "Privacy approval", "The existing DPIA predates the current ASR, Copilot and callback-memory components. Operator legal and data protection approval is required before live subscriber recordings enter the platform."),
    ("h2", "10.2 Local inference boundary"),
    ("p", "The supported deployment loads ASR from local files and runs classification on the host. Ollama serves embeddings and language-model requests over loopback or the internal Docker network when explicitly enabled."),
    ("h2", "10.3 Implemented security and access controls"),
    ("tbl", "Implemented cryptographic, session, and hardening controls", ["Security domain", "Implemented control"], [
        ["Passwords and authentication", "`bcrypt` (`cost = 12`) with constant-time dummy verification on unknown emails. `validate_password_strength` (`>= 10` chars, mixed case, digit, breached-password denylist) is implemented and unit-tested (`security.py`), with no user-creation or password-reset endpoint exposed in MVP"],
        ["Sessions and CSRF", "Random session tokens stored exclusively as SHA-256 hashes; `HttpOnly`, `SameSite=Lax` cookies (`Secure` enabled in Compose); `8`-hour sliding inactivity expiry; immediate revocation on logout, role change, or deactivation; double-submit `X-CSRF-Token` (`hmac.compare_digest`) + Origin/Referer checks"],
        ["Tenant and RBAC isolation", "Ticket queries apply organization, department or assignment constraints according to role. Some audit, monitoring and memory routes expose organization-wide scope to Supervisors (Chapter 12)."],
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
    ("p", "Production services communicate over the private Docker bridge. Caddy is the public ingress in the production overlay. The standalone configuration uses loopback development ports."),
    ("tbl", "Docker Compose services and responsibilities", ["Service", "Container / runtime", "Operational role"], [
        ["`postgres`", "`pgvector/pgvector:pg16`", "Relational database + `vector(1024)` HNSW index (`agent_solution_memory`)"],
        ["`redis`", "`redis:7-alpine` (`appendonly`, `noeviction`)", "Job queue (`ops/worker_runner.py`), WebSocket Pub/Sub, sliding rate-limit counters"],
        ["`backend`", "Python 3.11 + FastAPI + Uvicorn (`127.0.0.1:8000`)", "REST API, auth/RBAC, WebSocket hub, SLA/workforce/System Performance analytics"],
        ["`worker`", "Python 3.11 (`ops/worker_runner.py`)", "One replica by default. Pre-warms ONNX and processes voicemail, callback learning and queue observation."],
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
    ("h1", "12. Limitations and Risks"),
    ("p", "These findings determine which evidence and controls remain outstanding before a subscriber pilot."),
    ("tbl", "Verified technical limitations, defects, and required actions", ["Area", "Observed limitation or defect", "Impact and required remediation"], [
        ["Simulated dataset", "Corpus v2 contains 5,096 simulated cases.", "Pilot validation must cover telephony audio and estimate performance on the deployment case mix."],
        ["Held-out evaluation scope", "The v2 holdout was consumed by the November FP32 run.", "Agree on an independently labeled, authorized release-evaluation set. Preserve the v2 guard record."],
        ["Low `at_risk` churn support", "Validation contains 7 positive churn cases. The historical holdout contains 1.", "Monitor churn precision/recall closely on real cancellation calls"],
        ["Unmeasured ASR WER", "The repository has no standalone Egyptian Arabic word error rate (WER) benchmark", "Measure WER against human transcripts before the subscriber pilot (Section 13.1)."],
        ["Adjudication tail latency", "28 Nov `36`-ticket `qwen2.5:3b` `mode_3` run hit `p95 = 43.59 s` when `5` tickets adjudicated", "Re-benchmark the 36-ticket suite on `gemma3:4b`; retain `0.50 / 0.0` fallback-only settings"],
        ["SLA match bug in System Performance", "`system_performance.py:391-394` checks `\"on_time\"`/`\"completed_on_time\"`, whereas `sla.py` returns `\"met\"`", "Completed on-time urgent cases are excluded from the denominator. An empty denominator displays 100%. The rate cannot support an SLA claim."],
        ["Validated prediction lookup fallback", "`classification.py` enables `allow_validated_artifact_fallback=True` (returns cached `seed_42` validation lookups if local checkpoints are missing)", "Check artifact fingerprints and health readiness, then verify inference on a novel fixture to rule out cached predictions."],
        ["Supervisor scope on shared logs", "`/api/audit-logs*`, `/api/monitoring/*`, and `/api/agent/memory/*` permit Supervisors with org-level filtering only", "Add `department_id` scoping or restrict cross-department endpoints to Admin"],
        ["Configuration and guard coverage", "6 GB GPU compose defaults ONNX heads to `4` (vs `2` in `AGENTS.md`); `observer.py:422` checks non-taxonomy `'critical'` urgency (downgrading open aging `'high'` tickets to `'warning'`); `llm_guard.py` does not run on `adjudicator.py` and `copilot.py:396` checks `'angry'` vs `'mad'`", "Align the 6 GB configuration with the two-head limit. Correct taxonomy checks and verify adjudicator output handling."],
        ["DB text security & cron purge", "PostgreSQL text (`transcript`, `audit_events`) is plaintext (audio only is Fernet-encrypted), transcript PII redaction is unimplemented, and `retention_purge.py` requires external scheduling", "Enable volume/DB encryption, wire daily retention cron, and add PII redaction in Phase 2"],
        ["Stale DPIA and unsigned checklist", "`docs/DPIA.md` (`2026-11-24`) omits Cohere ASR, `gemma3:4b`, `bge-m3`, callbacks, and solution memory; checklist boxes remain open", "Update `docs/DPIA.md` for the implemented system and complete DPO/legal sign-off (Law 151/2020)"],
    ], [3.2, 6.4, 6.8], {"first_col_bold": True}),
]

CH13 = [
    ("h1", "13. Acceptance Conditions and Production Roadmap"),
    ("h2", "13.1 Pilot acceptance criteria"),
    ("p", "Pilot approval is conditional on the following engineering and operating evidence."),
    ("tbl", "Evidence required before subscriber traffic", ["Acceptance area", "Verification", "Evidence for sign-off"], [
        ["Final-stack processing", "Repeat the controlled 36-ticket scenario on the 6 GB Gemma profile.", "Overall p95 at or below 30 s. Report disposition and latency for the adjudicated subset, including failures and review cases."],
        ["Classifier and speech evaluation", "Agree on an independent release-evaluation set with reviewed labels and enough churn positives. Measure Egyptian Arabic ASR word error rate on human transcripts.", "Report class support and per-head scores. Record the speech test conditions and the WER. Retain the previous v2 test-once record."],
        ["Runtime and access controls", "Verify the urgent SLA counter, Supervisor scope, the two-head ONNX limit, taxonomy checks and adjudicator output handling.", "Regression results for on-time and breached urgent cases. Confirm role visibility and record the effective API and worker settings."],
        ["Operator readiness", "Approve the revised DPIA and recording workflow. Demonstrate scheduled retention, model integrity and encrypted restore.", "Operator approval, verified model fingerprints, purge execution record and restore within four hours."],
    ], [3.4, 6.3, 6.7], {"first_col_bold": True, "row_padding": 95}),
    ("h2", "13.2 Future work and production roadmap"),
    ("p", "Table 13.2 records development planned after the pilot."),
    ("tbl", "Planned post-pilot phases", ["Phase", "Planned capabilities", "Expected operational benefit"], [
        ["Phase 2: Telephony and Service Automation", "Time-limited live-call assistance (Section 13.3), SIP and call-detail ingestion, bidirectional CRM sync, transcript redaction, and retention scheduling", "Tests whether routine faults can be resolved earlier and fewer calls require specialist handling"],
        ["Phase 3: Multi-Operator Scale & Dialect Expansion", "Multi-tenant organization isolation, multi-node HA GPU pools, Gulf/Levantine Arabic support, and supervised human-gold retraining workflows", "Supports multi-carrier scale and continuous domain accuracy improvements"],
    ], [3.6, 7.2, 5.6], {"first_col_bold": True}),
    ("h2", "13.3 Live-call assistance before specialist handoff", True),
    ("p", "SVR will pilot live audio streaming for a narrow set of routine telecom faults before expanding to more customers or issue categories. The automated voice agent will join the call after validation and attempt first-line troubleshooting within an operator-configured time limit. The existing voicemail and specialist workflow will remain available throughout the pilot."),
    ("h3", "Voicemail intake and validation"),
    ("p", "The voicemail service will explain how the call and customer data will be used, collect the minimum identifiers required by the operator, and keep those inputs separate from the troubleshooting conversation. The operator's validation service will return a pass or fail result. The voice agent will receive the result and only the context required for the issue. If validation fails, the caller declines automated help, or validation is unavailable, the service will route the case to a specialist without giving the voice agent access to protected account data."),
    ("h3", "Time-limited troubleshooting"),
    ("p", "Once the caller is validated, the voice agent will ask diagnostic questions and retrieve approved procedures drawn from resolved cases. During the pilot it will guide the caller through low-risk, reversible checks, such as checking device connectivity. Account changes, payments and other actions outside the pilot scope will require a specialist. The agent will record which steps were tried and ask the caller to confirm whether service was restored before recording a resolution."),
    ("h3", "Specialist handoff"),
    ("p", "The system will assign the existing ticket to a specialist when the time limit expires, the issue falls outside the pilot scope, the caller requests human help, or the audio stream or agent fails. If a specialist is available, the service will transfer the call. Otherwise it will queue the ticket for callback. The specialist will receive the complaint, validation status, checks already attempted and any unresolved symptoms. Raw verification data will be excluded from the handoff."),
    ("h3", "Evaluation before expansion"),
    ("p", "The pilot will compare eligible calls with the existing specialist workflow. The review will measure confirmed resolution without a specialist, specialist handling time, time to handoff, repeat contact and privacy incidents. Expansion will require evidence that the service reduces specialist workload while maintaining resolution quality and privacy controls."),
]

APP_A = [
    ("h1", "Appendix A. Nomenclature and Abbreviations"),
    ("tbl", "Terms, acronyms, and platform definitions", ["Term", "Meaning"], [
        ["AI / LLM", "Artificial Intelligence / Large Language Model (local `gemma3:4b` via Ollama)"],
        ["Anti-pattern", "`AgentSolutionMemory` entry distilled from a `follow_up` callback recording failed steps and cautions"],
        ["ASR / STT", "Automatic Speech Recognition / Speech-to-Text (`CohereArabicSTTService` INT8 or `faster-whisper`)"],
        ["CSRF", "Cross-Site Request Forgery; mitigated via double-submit cookie + `X-CSRF-Token` and Origin check"],
        ["Diarization", "Acoustic speaker separation separating Care Specialist and Customer turns in callback recordings"],
        ["DPIA", "Data Protection Impact Assessment (`docs/DPIA.md`, referencing Egyptian PDPL Law No. 151 of 2020)"],
        ["ECE", "Expected Calibration Error measuring alignment between predicted confidence and empirical accuracy"],
        ["FCR", "First-Call Resolution; resolved on attempt `1` (`20%` weight of employee performance scorecard)"],
        ["Straight-through processing", "Share of completed cases that clear the pipeline without failure, manual correction, reassignment or escalated review"],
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
    ("p", "The source defines 51 HTTP routes and one WebSocket route. Table B.1 groups the endpoints by responsibility. Mutating routes use server-side authorization and the applicable CSRF and request-validation checks."),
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
    ("h2", "B.2 Core data model and memory schema", True),
    ("p", "The voicemail-to-ticket relationship is one to one. A ticket can have multiple callback calls, with an attempt number unique within that ticket. Each completed report references its source call. A retrieval entry retains its source ticket and call so a proposed resolution can be traced to its origin."),
    ("tbl", "Relational tables and memory records", ["Table(s)", "Key schema and foreign-key relationships"], [
        ["`organizations`, `departments`, `users`, `user_sessions`, `agents`", "Tenant root -> `4` departments (`is_technical`, `agent_context_prompt`) -> users (`role`, `department_id`, `linked_agent_id`, `token_version`) -> SHA-256 sessions -> `20` seeded specialists (`capacity=5`, `tech_skills`, `soft_skills`)"],
        ["`voicemails`, `tickets`, `assignments`", "`tickets.voicemail_id` unique FK -> `voicemails.id`; 4 prediction heads + calibrated confidence + priority + `sla_started_at`/`sla_due_at`/`first_callback_at`/`sla_delay_seconds` + `stage_status`/`stage_timing_ms` + `callback_attempts_count` + `last_call_id`"],
        ["`callback_calls`, `callback_reports`", "`callback_calls.ticket_id` + unique `(ticket_id, attempt_number)`, Fernet `file_path`, `diarized_segments_json`; `callback_reports.call_id` unique FK -> `callback_calls.id`, `learned_memory_id`"],
        ["`agent_solution_memory`", "`memory_type` (`solved_playbook` / `failure_antipattern`), `source_ticket_id` FK, `source_call_id` FK, PostgreSQL `embedding_vec vector(1024)` + HNSW cosine index (`ix_solution_mem_hnsw`), JSON fallback, `support_count`, `success_count`"],
        ["`memory_episodes`, `memory_semantic_entries`, `memory_procedural_rules`, `training_feedback_samples`", "Episodic weighted cases (`1.5`/`1.1`/`1.0`) via JSON + NumPy cosine `kNN`, domain glossary/boundaries, adjudication/STT rules, and `gold_human`/`silver_agent`/`bronze_high_conf` export tiers"],
        ["`agent_chat_sessions`, `agent_chat_messages`, `assistant_notifications`, `audit_events`, `ai_interaction_logs`", "Main + lazy ticket chats (`brief_json`), messages (`citations_json`), cooldown-deduped alerts, immutable old/new audit trail, and per-stage AI latency log"],
    ], [4.4, 12.0], {"first_col_bold": True}),
    ("p", "Retention and access decisions span several stores. Audio is encrypted as a file, while transcript text, audit records and callback analysis reside in the database. The pilot review must cover these records and their backups as well as the original voicemail."),
]

APP_C = [
    ("h1", "Appendix C. Reproducibility and Pre-Launch Checklist"),
    ("p", "The December entries record completed verification. For pilot sign-off, the release evidence should include the source revision, Compose profile, model fingerprints, test population and deployment date. The final latency run should record both the reviewed cases and cases that completed automatically."),
    ("tbl", "Verification and pilot readiness status (5 December 2026)", ["Check domain", "Verification criterion", "Status"], [
        ["Build & static guards", "Frontend build (`npm run build`), CI guards (`0` em/en dashes, `0` empty `except: pass`, `0` web-storage tokens)", "Recorded pass (3,072 modules transformed)"],
        ["Automated tests", "Backend & infra `pytest` suite covering pipeline, RBAC, diarization, SLA, `llm_guard`, `/api/system-performance`", "Passed (`296 passed, 1 deselected`, `0` failed)"],
        ["Live multimodal AI & UI", "Live `gemma3:4b` multimodal Arabic check + 3-role browser audit (`admin`, `supervisor`, `specialist`)", "Recorded pass for the scripted scenarios"],
        ["Artifact integrity", "`seed_99` ONNX export (`SHA256_MANIFEST.csv`), local `Cohere` INT8 / `silero-vad`, Ollama `gemma3:4b` + `bge-m3:latest`", "Provisioning defined. Verify fingerprints on the pilot host."],
        ["Held-out test gate", "Historical guarded FP32 run on 518 cases. Prospective release evaluation requires a new authorized protocol.", "Historical result recorded. Release evaluation pending."],
        ["`gemma3:4b` 36-ticket & WER run", "Re-run `36`-ticket latency benchmark under `gemma3:4b` and measure standalone Arabic ASR WER", "Pending (pilot acceptance condition)"],
        ["Patches, cron & DPIA", "Fix `system_performance.py` `'met'` bug, Supervisor log scope, `observer.py`/`copilot.py` checks; wire `retention_purge.py` cron; drill backup restore; refresh/sign `docs/DPIA.md`", "Pending (required before subscriber traffic)"],
    ], [3.4, 8.6, 4.4], {"first_col_bold": True}),
    ("p", "A successful restore test verifies the database and encrypted audio from the same backup set, then opens a restored case and checks its callback and report links. Record elapsed recovery time against the four-hour objective."),
]

APP_D = [
    ("h1", "Appendix D. Metric Provenance and External Reference Notes"),
    ("p", "The source register identifies the artifact and scope of the measurements used for technical assessment."),
    ("tbl", "Source provenance and verification scope", ["Evidence category", "Repository artifact(s)", "Provenance notes"], [
        ["Corpus & MARBERTv2 metrics (FP32 & ONNX INT8)", "`docs/MODEL-CARD.md` (lines `45-125`), `docs/BUILD-VERIFICATION.md` (`77-115`), `runs/eval_validation_production/eval_report.json`", "The deployed INT8 and production FP32 scores use the simulated 1,003-row validation split."],
        ["Historical held-out evaluation", "`runs/test-evaluation-report-2026-11-24.md`, `runs/test_evaluations.json`", "518 simulated transcripts, five seeds, FP32. One positive churn example. Corpus v2 guard claimed on 24 November."],
        ["Pipeline latency (`36`-ticket `qwen2.5:3b` & ONNX timings)", "`docs/evidence/calibration_and_36_ticket_comparison.json` (`28 Nov 2026`), `docs/ARCHITECTURE-AND-DEPLOYMENT.md` (`260`), `docs/MODEL-CARD.md` (`124`)", "Reflects `qwen2.5:3b` baseline (`mode_3` `p95 = 43.59 s` with `5` adjudicated cases; separate RTX 3050 run `14.3 s / 24.3 s / 30.2 s`) and standalone CPU ONNX timing (`105.3 ms / 170.8 ms`)."],
        ["System Performance, `gemma3:4b` chat, tests, UI audit", "`docs/SVR-EVOLUTION-LEDGER.md` (`5 Dec 2026`), live API, `pytest`, multi-role browser audit", "Seeded and validation cases on the 5 December deployment. The urgent SLA percentage is excluded from acceptance evidence."],
        ["Pipeline target", "`docs/ARCHITECTURE-AND-DEPLOYMENT.md`, latency budget", "30 s p95 is the internal engineering target. It measures automated processing separately from the callback service target."],
        ["Regulatory reference", "[Egyptian Official Gazette, Law No. 151 of 2020](https://escc.gov.eg/assets/docs/law-151-2020.pdf), 15 July 2020", "Reference for the operator's legal review of personal data and recorded calls. See Section 10.1."],
    ], [3.8, 5.4, 7.2], {"first_col_bold": True}),
]
