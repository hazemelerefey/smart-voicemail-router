# Local Accounts, Passwords & Non-Default Port Guide

This document lists the seeded operator accounts, default bootstrap credentials, and non-default localhost ports for running **Smart Voicemail Router (SVR)** alongside other projects that occupy ports `3000`/`8000` or `3001`/`8001`.

---

## 1. Seeded Platform Accounts

All 25 enterprise accounts (1 Admin, 4 Department Supervisors, and 20 Department Specialists) are created idempotently by `seed_initial_data` in [backend/svr_platform/seed.py](../backend/svr_platform/seed.py) for the default `Egypt Telecom Care` organization.

| Email | Role | Display Name | Department / Scope | Capabilities |
| --- | --- | --- | --- | --- |
| `admin@telecom.local` | `admin` | Telecom Operations Admin | Organization-wide (All 4 Departments) | Full executive access: system settings, kill-switch, departments & employee management, audit export, ticket corrections, monitoring, Admin Executive Assistant |
| `network.supervisor@telecom.local` | `supervisor` | Network Department Supervisor | Network & SIM (`network_and_connectivity`, `sim_services`) | Department-scoped queue KPIs, Human Routing Queue, label corrections, reassignment within Network, team performance & Network Supervisor Assistant |
| `billing.supervisor@telecom.local` | `supervisor` | Billing Department Supervisor | Billing, Balance & Offers (`billing_and_charges`, `balance_and_data`, `offers_and_packages`) | Department-scoped queue KPIs, Human Routing Queue, label corrections, reassignment within Billing, team performance & Billing Supervisor Assistant |
| `app.supervisor@telecom.local` | `supervisor` | Digital App Department Supervisor | Digital App & Account (`app_and_account`) | Department-scoped queue KPIs, Human Routing Queue, label corrections, reassignment within App, team performance & App Supervisor Assistant |
| `care.supervisor@telecom.local` | `supervisor` | Customer Care Department Supervisor | Customer Care & Retention (`cancellation_request`, `branch_and_staff`, `no_reply_or_long_wait`, `thanks_or_praise`, `other`) | Department-scoped queue KPIs, soft-skill retention oversight, Human Routing Queue, label corrections & Care Supervisor Assistant |
| `ahmed.network@` .. `tarek.network@telecom.local` | `agent` | 5 Network Specialists (`NET-01`..`NET-05`) | Network & SIM | Scoped `/my-tickets` callback queue, callback recording & resolution, Domain Specialist Copilot |
| `sara.billing@` .. `hossam.billing@telecom.local` | `agent` | 5 Billing Specialists (`BIL-01`..`BIL-05`) | Billing, Balance & Offers | Scoped `/my-tickets` callback queue, callback recording & resolution, Domain Specialist Copilot |
| `mariam.app@` .. `salma.app@telecom.local` | `agent` | 5 App Specialists (`APP-01`..`APP-05`) | Digital App & Account | Scoped `/my-tickets` callback queue, callback recording & resolution, Domain Specialist Copilot |
| `farah.care@` .. `hana.care@telecom.local` | `agent` | 5 Care Specialists (`CAR-01`..`CAR-05`) | Customer Care & Retention (soft-skill routed) | Scoped `/my-tickets` callback queue, callback recording & resolution, Domain Specialist Copilot |

### Bootstrap Password

- **Local Development Password (all 25 accounts):** `SvrTelecom2026!`
- **Configuration Variable:** `SVR_BOOTSTRAP_PASSWORD` in `.env` (default in `.env.example` and `Settings`).
- **Security Note:** Change `SVR_BOOTSTRAP_PASSWORD` immediately before any staging or production deployment (`backend/svr_platform/config.py` blocks default bootstrap passwords when `SVR_ENV=production`).

---

## 2. Non-Default Localhost Ports (Avoids 3000 / 8000 Collisions)

When another project uses `3000` / `8000` (or `3001` / `8001`), run SVR on:

- **Frontend Web App (Vite Preview / Dev):** `http://127.0.0.1:4175` (also reachable at `http://localhost:4175`)
- **Backend FastAPI API:** `http://127.0.0.1:8085`
- **Swagger / OpenAPI Docs:** `http://127.0.0.1:8085/docs`
- **Health Check:** `http://127.0.0.1:8085/api/health` (and proxied via frontend at `http://127.0.0.1:4175/api/health`)
- **VoiceGate Memory & Self-Training Stats (Supervisor/Admin):** `http://127.0.0.1:8085/api/agent/memory/stats`
- **Self-Training Dataset Export (JSONL / CSV):** `http://127.0.0.1:8085/api/agent/memory/training-export?format=jsonl`

Make sure `.env` includes `:4175` in `SVR_CORS_ORIGINS`:

```ini
SVR_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://localhost:4175,http://127.0.0.1:4175
```

---

## 3. Startup Commands on Alternate Ports (`8085` & `4175`)

### Terminal 1: Backend API (`127.0.0.1:8085`)

**Windows PowerShell:**

```powershell
$env:PYTHONPATH = ".;backend"
$env:HF_HOME = (Join-Path $PWD ".cache\huggingface")
$env:TORCH_HOME = (Join-Path $PWD ".cache\torch")
$env:PYTHONUNBUFFERED = "1"
.venv\Scripts\python.exe -m uvicorn svr_platform.api.main:app --host 127.0.0.1 --port 8085
```

**Linux / macOS:**

```bash
PYTHONPATH=.:backend HF_HOME=./.cache/huggingface TORCH_HOME=./.cache/torch \
  uvicorn svr_platform.api.main:app --host 127.0.0.1 --port 8085
```

### Terminal 2: Frontend App (`127.0.0.1:4175`)

Note: Build once (`npm run build`) and serve with `vite preview` so the strict `script-src 'self'` CSP in `frontend/vite.config.ts` works without dev inline HMR scripts.

**Windows PowerShell:**

```powershell
Set-Location frontend
$env:SVR_API_UPSTREAM = "http://127.0.0.1:8085"
npm.cmd run build
npm.cmd run preview -- --host 127.0.0.1 --port 4175 --strictPort
```

**Linux / macOS:**

```bash
cd frontend
SVR_API_UPSTREAM=http://127.0.0.1:8085 npm run build
SVR_API_UPSTREAM=http://127.0.0.1:8085 npm run preview -- --host 127.0.0.1 --port 4175 --strictPort
```

---

## 4. Active Runtime Defaults & Console Layout

- **Immutable STT (`SVR_TRANSCRIPT_EDIT_ENABLED=false`):** Cohere Arabic ASR (`cohere_gpu_int8`) is the sole transcript author. VoiceGate runs in `analyze_only` + 4-layer memory + MARBERTv2 classification adjudicator mode without altering ASR transcript text.
- **Latency Target (`30,000 ms` / `30 s` p95):** Pipeline SLA and `high_p95_latency` alerting use `30 s` p95 (`20 s` Grafana early-warning line per ETSI EG 202 057-1), derived from Telecom Egypt / NTRA / ETSI / ITU standards and RTX 3050 6 GB runtime measurements ([ARCHITECTURE-AND-DEPLOYMENT.md](ARCHITECTURE-AND-DEPLOYMENT.md#L248-L262)).
- **Console Views:** `/overview` shows **Overview** and **Analytics** only, with KPIs and alerts computed over **total tickets** (`human_review_rate`, `end_to_end_latency_ms`). Real-time 3-model telemetry (`Cohere Arabic ASR`, `MARBERTv2`, `VoiceGate`), Per-Field Macro-F1, and Release Quality Gates live on **Model Evaluation** (`/evaluation`).
- **Calibrated Routing & Honest Fallback Adjudication:** `models/temperature_calibration_seed99.json` calibrates MARBERTv2 logits (`ECE 0.1060 -> 0.0453` on `complaint_category`), routing gating checks `ROUTING_CRITICAL_FIELDS` (`complaint_category`, `complaint_urgency`, `churn_risk`), and fallback adjudication (`SVR_ADJUDICATOR_CONF_TRIGGER=0.50`, `SVR_ADJUDICATOR_MARGIN_TRIGGER=0.0`, `AGENTIC_GATE_ENABLED=false`) runs only on sub-threshold tickets without inflating unchanged probabilities ([calibration_and_36_ticket_comparison.json](evidence/calibration_and_36_ticket_comparison.json)).
