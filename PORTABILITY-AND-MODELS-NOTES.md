# SVR Project Portability & Active Models Notes

Baseline snapshot recorded on 2026-12-03 after workspace cleanup and verification.

---

## 1. Stable Snapshot Summary

- **Database (`storage/svr.db`):** `37` tickets and `37` voicemails, `475` seeded `memory_episodes`, `0` missing or orphaned voicemail files.
- **Audio Storage (`storage/voicemails/`):** `37` encrypted `.wav.enc` files matching the `37` DB voicemail records 1:1 (paths stored relative to the repo root, e.g. `storage\voicemails\<id>.wav.enc`).
- **Local Classification Checkpoints (`models/marbertv2-single-task/seed_99/`):** all 4 single-task heads (`complaint_category`, `complaint_urgency`, `customer_state`, `churn_risk`) present with both `model_int8.onnx` and `model.safetensors`, plus calibrated temperatures in `models/temperature_calibration_seed99.json`.
- **Verification Status at Snapshot:** `pytest backend/tests infra/tests -q` (`276 passed`), `tsc --noEmit` (passed), `npm run build` (passed), CI static guards (passed).

---

## 2. Sibling Folders (`svr-data` & `svr-prod`)

Both sibling directories in `C:\Users\PC\Smart voicemail-router\` are external Git worktrees registered under `.git/worktrees/`, not runtime dependencies of the app:

- **`svr-prod` (`64d74e8`, detached HEAD):** `0` references anywhere in code, `.env`, or `storage/svr.db`. Completely unused by this checkout.
- **`svr-data` (`d12fb41`, branch `smart-voicemail-router`):** holds the raw/clean dataset CSVs. Only `2` non-runtime references exist inside `smart-voicemail-router`:
  1. `.env` line 55: `SVR_MEMORY_TRAIN_SEED_CSV="C:/Users/PC/Smart voicemail-router/svr-data/final/clean_training_train.csv"` (only used for one-time memory seeding on an empty database; `storage/svr.db` already has `475` `memory_episodes` seeded).
  2. `ops/fit_temperature_scaling.py` line 76: offline script pointing to `../svr-data/final/clean_training_val.csv` (already generated `models/temperature_calibration_seed99.json`; not executed at runtime).

---

## 3. Isolation & Portability Checklist (Moving Anywhere)

`smart-voicemail-router` has `0` symlinks and stores all DB voicemail paths, `DATABASE_URL`, `SVR_STORAGE_DIR`, and `SVR_MODELS_DIR` as relative paths.

### Before Moving
1. Clear `SVR_MEMORY_TRAIN_SEED_CSV=` in `.env` so it does not point to an old absolute path.
2. If you remove `svr-data` and `svr-prod`, run `git worktree prune` inside `smart-voicemail-router` so Git drops stale worktree links. (Archive `svr-data` elsewhere only if you plan to re-run training or `ops/fit_temperature_scaling.py`.)

### After Moving to a New Path or New Machine
1. **Recreate `.venv`** (Python virtual environments bake absolute paths into `.venv/Scripts/`):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
   .\.venv\Scripts\python.exe -m pip install --no-deps -e backend
   ```
2. **External Model Caches (new machine only):**
   - Pull Ollama models:
     ```powershell
     ollama pull qwen2.5:3b
     ollama pull bge-m3:latest
     ```
   - Ensure the HuggingFace cache for `NAMAA-Space/cohere-transcribe-arabic-07-2026-int8` (plus bundled `silero-vad`) is available, or run:
     ```powershell
     .\.venv\Scripts\python.exe ops/download_models.py --with-cohere-int8
     ```
3. **Start Backend & Built Frontend Preview:**
   - Note: `frontend/vite.config.ts` enforces strict `script-src 'self'` CSP and blocks dot-prefixed paths (`/.vite`), so build once and serve with `vite preview` rather than `vite dev`:
   ```powershell
   # Terminal 1 (Backend API on http://127.0.0.1:8000)
   $env:PYTHONPATH = ".;backend"
   .\.venv\Scripts\python.exe -m uvicorn svr_platform.api.main:app --host 127.0.0.1 --port 8000

   # Terminal 2 (Frontend on http://127.0.0.1:3000)
   cd frontend
   npm run build
   npm run preview -- --host 127.0.0.1 --port 3000 --strictPort
   ```
   - Default local login accounts (password `SvrTelecom2026!` from `SVR_BOOTSTRAP_PASSWORD` in `.env`): `admin@telecom.local` (admin), `supervisor@telecom.local` (supervisor), `network.agent@telecom.local`, `billing.agent@telecom.local`, `general.agent@telecom.local`.

---

## 4. Active Models, Fallbacks, and Current 37-Ticket Breakdown

### Primary (Active) Models

| Pipeline Stage | Primary Model | Runtime / Hardware | Role |
| --- | --- | --- | --- |
| **Speech-to-Text (STT)** | `NAMAA-Space/cohere-transcribe-arabic-07-2026-int8` (`SVR_STT_BACKEND=cohere_gpu_int8`) + offline `silero-vad` | GPU INT8 (`~2.7-3.2 GB` VRAM), unloads after transcription | Sole transcript author (`SVR_TRANSCRIPT_EDIT_ENABLED=false`). Handles Egyptian Arabic + English code-switching with `<=30s` VAD chunking. |
| **4-Head Classification** | `UBC-NLP/MARBERTv2` (`seed_99` single-task heads) + `models/temperature_calibration_seed99.json` | CPU ONNX INT8 (`SVR_MARBERT_BACKEND=onnx`, `SVR_ONNX_MAX_RESIDENT_HEADS=2`, `0 GB` VRAM) | Primary classifier across `complaint_category`, `complaint_urgency`, `customer_state`, and `churn_risk`. Runs on CPU so it never collides with GPU STT or Ollama in 6 GB VRAM. |
| **VoiceGate Adjudicator** | `qwen2.5:3b` via local Ollama (`http://127.0.0.1:11434`, `keep_alive=0`) | GPU/CPU via Ollama (`~2.1 GB` VRAM), unloads immediately | Conditional fallback adjudicator (`SVR_ADJUDICATOR_ENABLED=true`, `SVR_ADJUDICATOR_CONF_TRIGGER=0.50`, `SVR_ADJUDICATOR_MARGIN_TRIGGER=0.0`). Runs only on sub-threshold tickets (`confidence < 0.50`). |
| **Memory Embeddings** | `bge-m3:latest` via local Ollama | Local Ollama (unloads in low-memory mode) | Powers kNN (`k=7`) episodic memory retrieval for the VoiceGate adjudicator and operator correction learning. |
| **Priority, Routing & Brief** | Deterministic `rules` engine | CPU (`<2 ms`) | Computes priority score, matches agent skills/load (`Network`, `Billing`, `General`), and fills Arabic/English templates. |

### Fallback Models & Why They Exist

| Stage | Fallback Model / Backend | Why It Exists |
| --- | --- | --- |
| **STT (CPU / No-GPU)** | `faster-whisper` (`Whisper large-v3`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`, `language="ar"`) | Automatic/configured fallback on CPU-only servers without CUDA (`cohere_bf16` for >=8 GB GPUs and `cohere_gguf` for CPU GGUF CLI are also supported). |
| **Classification Runtime** | PyTorch `MARBERTv2` (`model.safetensors` in `models/marbertv2-single-task/seed_99/`) | Used if `SVR_MARBERT_BACKEND=pytorch` or if `model_int8.onnx` is missing in `auto` mode, and by calibration/export scripts. |
| **Low-Confidence Classification** | VoiceGate Adjudicator (`qwen2.5:3b` + `bge-m3:latest`) | Provides a contextual second opinion only when calibrated MARBERTv2 confidence is below `0.50`, keeping high-confidence predictions fast and deterministic. |
| **Transcript Gate (Disabled)** | `qwen2.5:3b` (Ollama) / `Qwen/Qwen2.5-0.5B-Instruct` (HF fallback) | Disabled by default (`SVR_TRANSCRIPT_EDIT_ENABLED=false`, `AGENTIC_GATE_ENABLED=false`) so Cohere Arabic ASR transcripts remain immutable. |
| **Larger VoiceGate LLM (Opt-in)** | `aya-expanse:8b` via Ollama | Optional upgrade on >=8 GB VRAM GPUs; `qwen2.5:3b` stays default for 6 GB GPUs to fit VRAM and the 30s p95 SLA. |

### Models That Ran on the Current 37 Tickets (`storage/svr.db`)

- **STT (`voicemails.stt_v1_json`):** `NAMAA-Space/cohere-transcribe-arabic-07-2026-int8` on **37 / 37** tickets.
- **Transcript Verification:** `Direct Pipeline` (`verify_transcript: skipped`, immutable Cohere transcript) on **37 / 37** tickets.
- **Classification (`tickets.model_version`):**
  - `UBC-NLP/MARBERTv2:single-task-lr2e5-sha3ec4889bda76` (pure MARBERTv2): **32 / 37** tickets.
  - `UBC-NLP/MARBERTv2:single-task-lr2e5-sha3ec4889bda76+vg-adjudicator` (MARBERTv2 + `qwen2.5:3b` adjudicator): **5 / 37** tickets (**2** overridden by adjudicator: `acf821b3-1565-47c5-a926-d86e1a5db212` `churn_risk`, `16c5faab-7a8f-4e43-a375-5cdd0ece9edc` `complaint_category`; **3** kept MARBERTv2 labels).
- **Priority, Routing & Brief (`ai_interaction_logs`):** `rules` on **37 / 37** tickets.
