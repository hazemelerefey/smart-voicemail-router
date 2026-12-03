# Smart Voicemail Router (SVR) - Committee Demo Presentation Script

- **Video File:** `01_SVR_E2E_Demo_Video.mp4`
- **Format:** `1920x1080` (Full HD), `30 fps`, H.264 MP4 + AAC Audio (Dark Mode UI)
- **Total Duration:** `01:16` (`76.02 s`)
- **Live Voicemail Tested:** `calm_0011.wav` (`5.06 s`) -> Ticket `#05221a09` (`05221a09-78e6-4552-8534-4b75c1d59030`)

---

## Presenter Guidelines Before You Play

1. Play `01_SVR_E2E_Demo_Video.mp4` full-screen with projector/room audio enabled so the committee hears the real decrypted Egyptian Arabic voicemail at **`00:31`**.
2. Each section below includes **exact video timestamps**, **what appears on screen**, and **spoken narration** written at natural presentation pace.
3. Use the **Committee Q&A Cheat Sheet** at the bottom for architecture and model quality questions.

---

## Scene-by-Scene Script

### `[00:00 - 00:08]` Scene 1: Operator Sign-In & Security Boundary (`/login`)
- **On Screen:** Dark-mode login console, custom telecom backdrop, typing `admin@telecom.local` and signing in.
- **Spoken Script:**
  > "Good morning, respected members of the committee. This is **Smart Voicemail Router (SVR)**, an end-to-end, local-first AI platform for Egyptian Telecom Care. Authentication is hardened with Argon2id hashing, HttpOnly database sessions, CSRF double-submit cookies, and a strict `script-src 'self'` CSP. Let's sign in as Admin."

### `[00:08 - 00:13]` Scene 2: Operations Overview Baseline (`/overview`)
- **On Screen:** Dark-mode Operations Overview showing **`37`** baseline voicemails processed, `Urgent Now`, `Escalated Review Rate (5.4%)`, `E2E Pipeline p95 (29.8s)`, and the 11-category distribution chart.
- **Spoken Script:**
  > "On the **Operations Overview**, every metric updates live over WebSockets. We start at **37 processed voicemails**, a **5.4%** human-review escalation rate (well below our 20% ceiling), and **29.8s** p95 end-to-end latency within our 30-second telecom SLA. Now let's upload a live voicemail and watch the pipeline execute end-to-end."

### `[00:13 - 00:30]` Scene 3: Live Voicemail Upload & Sequential AI Pipeline (`calm_0011.wav`)
- **On Screen:** Opening **New Voicemail**, selecting `calm_0011.wav` (`5.06 s`), clicking **Upload & Run Pipeline**, opening Ticket `#05221a09`, and watching live WebSocket completion in `17.0 s`.
- **Spoken Script:**
  > "We open **New Voicemail** (which supports both 16 kHz browser mic recording and WAV/MP3/M4A upload up to 25 MB / 60s), select `calm_0011.wav`, and click **Upload & Run Pipeline**.
  > Behind the scenes, FastAPI validates the audio with FFmpeg, SHA-256 deduplicates it, encrypts it on disk with Fernet AES, and dispatches it to **VoiceGate Orchestrator**. First, **Cohere Arabic INT8 ASR** (`11.6 s`) transcribes the Egyptian Arabic speech with offline `silero-vad` and immediately unloads GPU VRAM. Next, **4x MARBERTv2 ONNX INT8 heads** classify the text on CPU (`5.4 s`, `0 GB` VRAM), calibrated via temperature scaling. In **17.0 seconds total**, ticket `#05221a09` reaches **Ready** status."

### `[00:30 - 00:44]` Scene 4: Live Decrypted Audio Playback & Ticket Inspection (`/tickets/05221a09-...`)
- **On Screen:** Clicking **Play** at **`00:31`** (playing `calm_0011.wav` live in the audio player), then scrolling through Callback Brief, Verified Arabic Transcript, 4-head MARBERTv2 probabilities, and Priority/Routing rationale.
- **Spoken Script:**
  > *(Pause 5 seconds at `00:31` while the committee hears the real Arabic voicemail playing from the encrypted `.wav.enc` stream)*
  > "That audio was decrypted strictly in memory for playback. Our **Callback Brief** provides an instant Arabic opening script, and the **Verified Arabic Transcript** reads: *'تطبيق مش بيظهر باقتي الحالية ولا استهلاكها بقاله يومين كده'* (immutable, `SVR_TRANSCRIPT_EDIT_ENABLED=false`).
  > MARBERTv2 predicts **Subscriber App & Account** (`app_and_account`), **Medium** urgency, **Calm** state, and **Not At Risk** churn with **69.1% confidence**. Because all routing heads cleared the `50%` threshold, VoiceGate fast-verified the ticket without needing the fallback LLM, scored it `2/6`, and assigned it directly to **Subscriber Care Specialist**."

### `[00:44 - 00:50]` Scene 5: Live Queue Updates (`/dashboard` & `/review-queue`)
- **On Screen:** **Callback Queue** now showing **`38` tickets** with the newly routed ticket ready for callback, followed by the **Human Routing Queue** for escalated cases.
- **Spoken Script:**
  > "In the **Callback Queue**, our count updated live to **38 tickets**. Only low-confidence, unclear, or unassignable calls escalate to the **Human Routing Queue**, keeping manual triage focused and measurable."

### `[00:50 - 00:58]` Scene 6: Models Quality, Telemetry & Release Gates (`/evaluation`)
- **On Screen:** Real-time 3-Model Telemetry (`Cohere Arabic ASR`, `MARBERTv2`, `VoiceGate Orchestrator` + 4-layer memory), Validation Macro-F1 (`0.7888`), Per-Field Macro-F1 chart, and Release Quality Gates (`PASS`).
- **Spoken Script:**
  > "On **Model Evaluation**, engineering and QA leads track live telemetry across all three AI components: `Cohere Arabic ASR` (`100%` success), `MARBERTv2` per-head confidence, and `VoiceGate` episodic memory (`475` vectors) & procedural Reflexion rules. Below are our validation Macro-F1 (`0.7888`) and Release Quality Gates, all passing with the test split protected by `once_guard.py`."

### `[00:58 - 01:06]` Scene 7: Admin Routing Controls & Immutable Audit Log (`/admin/agents`, `/admin/settings`, `/audit-log`)
- **On Screen:** Specialist skill capacities (`Network`, `Billing`, `General`), confidence/retention settings & emergency kill-switch, and the immutable Audit Log with CSV/JSON export.
- **Spoken Script:**
  > "Admins manage specialist capacities, 11-category skill mappings, confidence thresholds, retention windows, bilingual script templates, and an emergency auto-routing kill-switch. Every action is recorded in the **immutable Audit Log** with one-click CSV and JSON compliance export."

### `[01:06 - 01:16]` Scene 8: RBAC Isolation Demo (`/my-tickets`)
- **On Screen:** Signing out of Admin, signing in as `network.agent@telecom.local`, landing on `/my-tickets` (`My Assigned Callbacks`) with all Admin/Operations menus removed.
- **Spoken Script:**
  > "Finally, signing in as `network.agent@telecom.local` demonstrates strict RBAC isolation: specialists see only `/my-tickets` scoped to their own urgent-first callbacks, decrypted audio playback, and status transitions. Thank you, and we welcome your questions."

---

## Committee Q&A Cheat Sheet

- **How does SVR fit Cohere ASR + MARBERTv2 + VoiceGate LLM inside 6 GB VRAM?**
  Sequentially: Cohere Arabic INT8 runs on GPU (`~2.7-3.2 GB` VRAM) and unloads; 4x MARBERTv2 ONNX INT8 heads run on CPU (`0 GB` VRAM, LRU 2 resident heads); Ollama `qwen2.5:3b` (`~2.1 GB`, `keep_alive=0`) runs only as a conditional fallback when calibrated confidence `< 0.50`.
- **What happens when an operator corrects a ticket label?**
  Previewing and saving a correction updates `label_sources` and agent assignment atomically, feeds `VoiceGate` Reflexion memory (`memory_episodes` + `memory_procedural_rules`), and appends to `training_feedback_samples` (exportable via JSONL/CSV) without touching the frozen test split.
- **What are the fallback models?**
  `faster-whisper large-v3 INT8` (`language="ar"`) on CPU when CUDA is absent; PyTorch `MARBERTv2` if ONNX is absent; `qwen2.5:3b` adjudicator when MARBERTv2 confidence `< 0.50`.
