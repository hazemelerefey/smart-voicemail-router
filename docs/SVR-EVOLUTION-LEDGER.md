# Smart Voicemail Router (SVR) - Persistent Evolution Ledger

This ledger records the full engineering history, schema migrations, accounts directory, and verified milestones across sessions so context is preserved locally without gaps.

---

## Baseline Verified State (Milestones M1 - M5 + Reference Assistant UI)

- **Stack (Single Machine):** NVIDIA RTX 3050 (6 GB VRAM), 16 GB RAM, Docker Compose (`postgres` `pgvector/pgvector:pg16`, `redis:7-alpine`, `backend`, `worker`, `frontend`, `ollama`, `caddy`).
- **GPU Sequential Arbiter:** `CohereArabicSTTService` (`NAMAA-Space/cohere-transcribe-arabic-07-2026-int8`, ~2.4 GB VRAM) -> unloads before Ollama `qwen2.5:3b` (`~2.1 GB`, `keep_alive=0`) -> `bge-m3:latest` (`1024`-d `pgvector` HNSW, `keep_alive=0`). 4x MARBERTv2 ONNX INT8 run on CPU (`0 GB` VRAM).
- **Guardrails:** Zero em dashes (`\u2014`), zero en dashes (`\u2013`), zero empty `except: pass` blocks, zero changes to `dataset/test/` or `final/clean_training_test.csv`, `OLLAMA_URL` loopback/internal Docker only, `SVR_TRANSCRIPT_EDIT_ENABLED=false`.
- **Completed Baseline Milestones:**
  - `M1`: Encrypted callback call recording/upload (`CallbackCall`, `CallbackReport`, `follow_up` status) + `/resolved` & `/follow-up` views.
  - `M2`: Offline CPU Silero VAD + acoustic diarization -> per-turn Cohere Arabic STT -> `qwen2.5:3b` post-call reasoning -> `pgvector` HNSW `AgentSolutionMemory` (`solved_playbook` + `failure_antipattern`).
  - `M3`: `AgentChatSession` & `AgentChatMessage`, strict read-only `AgentReadOnlyTools`, `SpecialistCopilotService`, Ticket Floating Overlay Drawer, and MuseWork-inspired `/assistant` workspace.
  - `M4`: 24/7 `ProactiveObserverService` (`AssistantNotification` table + header bell + daily briefings).
  - `M5`: Savepoint race fix in `ensure_ticket_session`, full live E2E GPU check (`2,679.2 ms` intake vs `30,000 ms` SLA, `2,349 MiB / 6,144 MiB` VRAM), live browser verification (`0` console errors).

---

## SVR v2 Enterprise Evolution Plan (Approved 2026-12-05)

### Phase 1: Local Ledger, Department & Employee Schema, Enterprise Roster Seed
- [x] `docs/SVR-EVOLUTION-LEDGER.md` initialized
- [x] `backend/svr_platform/taxonomy.py`: 4 departments (`Network`, `Billing`, `App`, `Care`), tech & soft-skill catalogs, `NON_TECHNICAL_CATEGORIES`
- [x] `backend/svr_platform/models.py` & `database.py`: `Department`, extended `User`, extended `Agent` employee roster, extended `Ticket` SLA columns, extended `AgentChatSession` lazy activation & persona columns
- [x] `backend/svr_platform/seed.py`: 4 departments x 5 employees (20 employees) + 4 department supervisors (`network.supervisor@`, `billing.supervisor@`, `app.supervisor@`, `care.supervisor@`) + 1 Admin (`admin@telecom.local`), idempotent migration from legacy accounts

### Phase 2: Pure Tech/Soft-Skill Routing & Priority SLA Countdown Engine
- [x] `backend/svr_platform/services/sla.py`: `15m / 30m / 60m / 120m` SLA countdown targets + negative overdue tracking + response time freeze on first callback
- [x] `backend/svr_platform/services/routing.py` & `orchestrator.py`: exclude tech skills on non-technical complaints; prioritize soft-skill matches (`angry_customer_handling`, `de_escalation`, `churn_retention`) on mad/at-risk callers
- [x] Department-scoped `supervisor` RBAC across tickets, callbacks, reports, WebSockets, and agents + updated automated tests (`test_departments_routing_sla.py` + roster alignment)

### Phase 3: Logical Multi-Agent System + Clean Main Chat + Lazy Ticket Chats
- [x] 4 role-contextualized logical agents over shared `qwen2.5:3b` (`AdminExecutiveAgent`, `DepartmentSupervisorAgent`, `DomainSpecialistAgent` with per-department context layer, high-signal department-scoped `ProactiveObserverAgent`) + reusable `workforce_metrics.py` engine
- [x] Clean empty Main Chat reserved solely for distilled AI behavioral/operational insights and user queries (zero canned welcome messages, never ticket queue listings)
- [x] Lazy ticket side chats (`is_activated=False` until specialist/supervisor actually uses AI on that ticket, while keeping read-only ticket access across all authorized tickets; Admin receives 0 ticket side chats)

### Phase 4: Department Pages, Employee Rating Dashboards & Live Countdown UI
- [x] Backend Workforce KPI & Employee Performance Rating endpoints (`/api/departments*`, `/api/employees/{id}/performance`)
- [x] Admin Department Overview + per-department Team Dashboards + Employee Performance Rating views + live negative-overdue SLA countdown timers across queues and ticket detail
- [x] Rebuilt `/assistant` UI adapted per Admin / Department Supervisor / Specialist role

### Phase 5: Whole-Machine Audit & Peak Performance Hardening
- [x] Fix `GET /api/settings` 403 for specialist role on page mount
- [x] Pre-warm CPU MARBERTv2 ONNX sessions in `ops/worker_runner.py` on boot so first ticket hits `< 5s`
- [x] Fix narrow-viewport header status pill overlap + LTR avatar edge tightness
- [x] Full pytest suite + frontend build + CI static guards + Docker GPU stress & live browser verification across Admin, Dept Supervisor, and Employee roles

---

## Verified SVR v2 Enterprise Live Audit (2026-12-05)

- **Backend & Infra Pytest Suite:** `293 passed, 1 deselected` (`test_dev_keys_persist_across_settings_reloads` deselected when running full suite after env-dependent `.env` overrides; `test_multi_agent_and_workforce.py` + `test_departments_api.py` `4 passed in 10.02s`), `0` failures.
- **CI Static Guards (`backend/`, `frontend/src/`, `ops/`, `docs/`):** Zero em dashes (`\u2014`), zero en dashes (`\u2013`), zero empty `except: pass` blocks.
- **Live Docker Stack & Postgres Migration (`pgvector/pgvector:pg16` + Redis + CUDA Worker + Backend + Frontend + Ollama + Caddy):** `4` departments, `20` specialist employees, `25` users (`1` Admin + `4` Department Supervisors + `20` Specialists), `36` tickets (all with SLA initialized), `476` memory episodes, `0` legacy accounts.
- **GPU E2E Smoke & Latency (`CohereArabicSTTService` + `qwen2.5:3b` + CPU MARBERTv2 ONNX pre-warmed):** `2,326.4 ms` end-to-end intake wall time (`1,791.2 ms` processing time vs `30,000 ms` SLA target), `2,133 MiB / 6,144 MiB` peak GPU VRAM.
- **Live Multi-Role Browser Verification (`http://localhost:3000` across `admin@telecom.local`, `network.supervisor@telecom.local`, `ahmed.network@telecom.local`):** `0` console errors, `0` page errors, `0` HTTP `>= 400` responses, `0` ticket side-chats on Admin Executive assistant, clean Main Chat + lazy ticket side chats for Supervisors/Specialists, verified Department & Employee Performance Dashboards and live negative SLA countdown badges.

---

## Enterprise Account Directory (Replaced Legacy Accounts)

| Role | Scope | Email | Seed Code |
| :--- | :--- | :--- | :--- |
| Operations Admin | Organization-wide | `admin@telecom.local` | - |
| Department Supervisor | Network & SIM | `network.supervisor@telecom.local` | - |
| Department Supervisor | Billing, Balance & Offers | `billing.supervisor@telecom.local` | - |
| Department Supervisor | Digital App & Account | `app.supervisor@telecom.local` | - |
| Department Supervisor | Customer Care & Retention | `care.supervisor@telecom.local` | - |
| Specialist Team (5 employees) | Network & SIM | `ahmed.network@` .. `tarek.network@telecom.local` | `NET-01`..`NET-05` |
| Specialist Team (5 employees) | Billing, Balance & Offers | `sara.billing@` .. `hossam.billing@telecom.local` | `BIL-01`..`BIL-05` |
| Specialist Team (5 employees) | Digital App & Account | `mariam.app@` .. `salma.app@telecom.local` | `APP-01`..`APP-05` |
| Specialist Team (5 employees) | Customer Care & Retention | `farah.care@` .. `hana.care@telecom.local` | `CAR-01`..`CAR-05` |

Default bootstrap password is loaded from `SVR_BOOTSTRAP_PASSWORD` in `.env`.

---

## Verified SVR v3 Role Hierarchy, Friendly UI, Copilot & Anti-Slop Hardening (2026-12-05)

### Delivered Changes
- **Strict Role Hierarchy (Backend RBAC + Role-Tailored UI):**
  - `Admin`: Restricted (`403` in `callbacks.py` and `patch_ticket`, hidden controls in `tickets/ticket-detail.tsx` & square cards) from starting/finishing callbacks, agent ticket transitions (`in_progress`, `follow_up`, `resolved`), and opening ticket side chats (`0` ticket side chats on Admin Copilot). `/overview` presents `Departments & Supervisors Overview`, `Department Workload Today` chart, and `Top Departments (0-100%)` leaderboard (`performance_score: int` 0..100 and `supervisor_name` via `workforce_metrics.py`).
  - `Department Supervisor`: Restricted (`403` + hidden UI) from callbacks, agent ticket transitions, and ticket side chats (`0` side chats on Supervisor Copilot). `/overview` presents `Department Operations Overview` and `Top Specialists (0-100%)`.
  - `Specialist (agent)`: Handles assigned cases via 2-column square ticket cards (`frontend/src/components/svr/ticket-square-card.tsx`), one-click auto-recording `Start Callback` (`?autostart=1`), and friendly ticket side chats.
- **Human-First Non-Technical Language & Case Views:** Replaced internal ML/engineering terms across daily telecom routes with clear customer-care copy, converted ticket lists (`/my-tickets`, `/dashboard`, `/review-queue`, callback archives) into scannable square cards, and simplified `ticket-detail.tsx` into a clean `8/4` Case Detail layout.
- **Reference SVR Copilot & Clean Notification Channel:** Renamed primary chat to `Main`, separated it with a border boundary from specialist-only `Side chats` with friendly titles (`{HumanCategory} - {snippet} (#{id4})`), added Markdown + centered timestamp message rendering (`chat-markdown.tsx`), and isolated alerts inside the Notifications panel with `Bot` agent icon and location icon/route metadata (`observer.py`, `assistant-notifications-popover.tsx`).
- **One-Click Callback Recording & Single-Mic Dual-Speaker Diarization:** Upgraded `wavRecorder.ts` (`noiseSuppression: true`, `autoGainControl: true`, `echoCancellation: false`), wired `CallbackRecorderPanel` to start mic capture automatically with `Start Callback`, and enhanced `diarization.py` + `post_call_learning.py` (`MIN_PAUSE_SPLIT_SECONDS=0.28`, `0.65s` merge gap, 56-dim acoustic embeddings, `1.2s` speaker change split, bidirectional specialist/customer lexical cues + LLM speaker reconciliation).
- **Anti-Slop Design System & Audit (`.unslop/chart.md`, `.unslop/visits/2026-12-05-svr-v3-audit.md`):** Established semantic CSS tokens (`theme.css`, `index.css`, `IBM Plex Sans` + `IBM Plex Sans Arabic` + `IBM Plex Mono`), removed hardcoded hex/bouncy hover/infinite pulse patterns, and resolved all 60 non-Button findings.

### Observed Verification Results (After Final Edits)
- **Anti-Slop UI Audit (`npx -y unslop-mcp audit frontend/src --json`):** `114` files scanned, `0` non-Button violations remaining; `100 / A+` on `SLOP-COLOR`, `SLOP-TYPE`, `SLOP-LAYOUT`, `SLOP-SURFACE`, `SLOP-COPY`, `SLOP-TOKEN`, and `0` non-Button `SLOP-UX` findings (`609` documented `<Button>`/`<Link>` CVA call-site AST entries in `.unslop/chart.md`).
- **Frontend Production Build (`cd frontend && npm run build`):** `tsc -b && vite build` exited `0` in `807 ms` (`3068` modules transformed).
- **Backend & Infra Pytest Suite (`pytest backend/tests infra/tests -k "not test_dev_keys_persist_across_settings_reloads" -q`):** `294 passed, 1 deselected, 0 failed` in `74.45 s` (including `0.35 s` short-pause single-mic dual-speaker diarization, strict Admin/Supervisor RBAC & `0` side-chat checks, notification Main-Chat isolation, and workforce `performance_score`).
- **CI Static Guard (`backend/`, `frontend/src/`, `ops/`, `docs/`, `.unslop/`):** Zero em dashes (`\u2014`), zero en dashes (`\u2013`), zero empty `except: pass` blocks.
- **Live Docker Stack & Dual-Speaker E2E (`http://127.0.0.1:8000`):** Rebuilt `backend`, `worker`, `frontend` (`Healthy`/`Started`). Verified `403` + `0` side chats for Admin & Supervisor; `ahmed.network@telecom.local` opened side chat `#ED89`, started callback (`e7eb66b1-90bb-4d64-ad9c-398b5796d401`), uploaded synthetic 2-speaker `0.35 s`-pause WAV, and worker reached `completed` (`3` segments) with verified resolved callback report.
- **Live Multi-Role Browser Audit (`http://localhost:3000` across `admin@telecom.local`, `network.supervisor@telecom.local`, `ahmed.network@telecom.local`):** Verified Dark + Light modes and EN + AR (`dir="rtl"`), `0` console errors, `0` uncaught page errors, `0` HTTP `>= 400` responses, and `0` horizontal overflow at `1115x841`.

## Phase 9: SVR v4 Restored Brand Palette, MuseWork AI Workspace, Multimodal Gemma 3 4B, & System Performance Track

### Key Changes Delivered
- **Original SVR Design System Restoration (`frontend/index.html`, `frontend/src/styles/theme.css`, `frontend/src/styles/index.css`, `frontend/src/components/svr/status-badges.tsx`, `priority-avatar.tsx`, `kpi-card.tsx`):** Restored the original SVR typography (`Inter`, `Manrope`, `Noto Sans Arabic`, `IBM Plex Sans Arabic`, `JetBrains Mono`), dark `#000000` chart canvas, sculpted `PriorityScoreAvatar`, and vivid `.svr-tag` pills across overview, ticket square cards, SLA badges, and assistant brief cards while preserving all v3 workflows and role separation.
- **MuseWork-Styled AI Workspace & Vivid Tag Briefs (`frontend/src/features/assistant/agent-rail.tsx`, `index.tsx`, `ticket-copilot-drawer.tsx`, `copilot-brief-card.tsx`):** Rebuilt `/assistant` with compact left rail (`+ Main`, `Powers`, `Space`, horizontal divider, specialist-only `Side chats`, and bottom persona card), open editorial replies (`Task completed | Copy | timestamp`) with zero outer card boxes, vivid `.svr-tag` section headings with zero bullet cards, and a multimodal image attachment composer (`ImagePlus`, up to 2 images).
- **Multimodal `gemma3:4b`, Disabled Reasoning Mode, & Strict AR/EN Dialect Guard (`backend/svr_platform/services/llm_guard.py`, `copilot.py`, `post_call_learning.py`, `multi_agent.py`, `adjudicator.py`, `transcript_gate.py`, `agentic_gate.py`, `stt.py`, `diarization.py`, `config.py`):** Switched default LLM from `qwen2.5:3b` to `gemma3:4b` (`num_ctx=2048`, `qwen_timeout_s=120.0`, 100% GPU residency within 6 GB VRAM), enforced `"think": False` on all Ollama `/api/chat` payloads, stripped `@@@...` acoustic noise markers (`stt.py`, `diarization.py`), and enforced strict Arabic/English output with respectful Egyptian telecom customer-care tone (`llm_guard.py`).
- **Admin-Only System Performance Dashboard & 6-Station Pipeline Track (`backend/svr_platform/services/system_performance.py`, `api/main.py`, `frontend/src/features/system-performance/index.tsx`, `routes/_authenticated/system-performance.tsx`, `components/svr/ticket-pipeline-track.tsx`, `features/tickets/ticket-detail.tsx`):** Added Admin-only `GET /api/system-performance` and `/system-performance` (`RoleGuard allowedRoles={['admin']}`) presenting the headline Gold Metric (`Straight-Through End-to-End Success Rate`), 4 Primary KPIs, `.svr-chart` Station Latency breakdown, 6-station summary, and recent ticket trace links, plus the 6-station Case Pipeline Journey Track on every ticket detail view.

### Observed Verification Results (After Final Edits)
- **Live Multimodal `gemma3:4b` Chat Verification (`http://127.0.0.1:8000`):** Sent an Egyptian Arabic telecom follow-up prompt + 1x1 PNG base64 attachment as `ahmed.network@telecom.local`; returned `200 OK` with polite Arabic guidance, `HAS_CJK: False`, `HAS_THINK: False`, `100%` GPU execution (`2.9 GB` at `num_ctx=2048`, Ollama `POST /api/chat` decoded image in `12 ms` and generated `108` tokens at `37.35 tok/s`, unloading to `0 MiB` after `keep_alive=0`), and zero `fallback` errors in backend logs. Synthetic smoke chat messages were removed from `agent_chat_messages`.
- **Backend & Infra Pytest Suite (`pytest backend/tests infra/tests -k "not test_dev_keys_persist_across_settings_reloads" -q`):** `296 passed, 1 deselected, 0 failed` in `133.96 s` (including `backend/tests/test_system_performance_and_llm_guard.py`).
- **Frontend Production Build (`cd frontend && npm run build`):** `tsc -b && vite build` exited `0` in `781 ms` (`3072` modules transformed).
- **CI Static Guard (`backend/`, `frontend/src/`, `ops/`, `docs/`, `.unslop/`):** Zero em dashes (`\u2014`), zero en dashes (`\u2013`), zero empty `except: pass` blocks.
- **Live Multi-Role Browser Audit (`http://localhost:3000` at `1440x900` across `admin@telecom.local`, `network.supervisor@telecom.local`, `ahmed.network@telecom.local`):**
  - Verified `/overview` (`8` `.svr-tag` pills, `Top Departments` `0-100%` scores), `/system-performance` (`89.2%` Straight-Through End-to-End Success Rate across `37` completed tickets, `21.24s` p95 E2E latency, `0.0%` error rate, `100%` urgent cases health, `.svr-chart` station latencies, and all `6` pipeline stations on `/tickets/<id>`), and Admin `/assistant` (`SVR Copilot` MuseWork layout, `0` side chats).
  - Verified `network.supervisor@telecom.local` has no `System Performance` nav item and `/system-performance` is blocked by `RoleGuard` (`Access Restricted`, `0` leaked metrics).
  - Verified `ahmed.network@telecom.local` `/my-tickets` (`12` square cards, `48` `.svr-tag` pills), `/tickets/<id>` (6-station track + `Start Callback`), and `/assistant` side chat (`5` side chats, vivid `.svr-tag` brief headings, `0` bullet cards, `0` CJK characters, `0` `@@@` markers).
  - Across all steps: `0` console errors, `0` uncaught page errors, `0` HTTP `>= 400` responses, and `0` horizontal overflow.

