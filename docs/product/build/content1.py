"""Content, part 1: executive summary and chapters 1 to 4."""

EXEC = [
    ("h1", "Executive Summary"),
    ("p", "**SVR System** is a self-hosted operations platform built for telecom customer care in Egypt. When a subscriber leaves an Egyptian Arabic voicemail, the platform transcribes the audio, classifies the problem, calculates priority, routes the case to the right department and specialist, starts a response countdown, prepares a brief for the callback, separates and transcribes the recorded callback conversation, logs the structured outcome, and stores the lesson in searchable organizational memory. Operations Admins, Department Supervisors, and Care Specialists each work inside an interface and alongside an AI agent tailored to their exact responsibilities."),
    ("p", "Conventional voicemail tools stop at transcription or basic queue routing. SVR System manages the complete lifecycle from first customer voicemail to resolved case, turning every completed callback into institutional experience for the next interaction."),
    ("h2", "Operational differentiators"),
    ("num", [
        "**Full-lifecycle execution, not single-hop routing.** Intake, transcription, four-field classification, deterministic prioritization, skill routing, SLA timing, callback recording, resolution tracking, and follow-up loops operate over a single identifier chain, enabling end-to-end traceability from voicemail to lesson.",
        "**Self-improving memory from completed calls.** Resolved callbacks create structured solution playbooks; follow-up callbacks record failure anti-patterns explaining what failed and what to avoid. Subsequent specialists handling similar cases start with proven steps surfaced through vector similarity search.",
        "**Hierarchy-bound AI agents.** Care Specialists use Care Colleague for ticket briefs and call guidance; Department Supervisors manage team productivity and delays; Operations Admins track organization-wide SLA health and workforce metrics. Every agent executes read-only tools strictly within its role boundary.",
        "**Continuous performance accountability.** Priority-driven countdowns measure response latency automatically. Specialist scorecards combine SLA compliance, resolution rate, first-call resolution, and delay discipline, while the Admin System Performance view tracks straight-through end-to-end pipeline automation.",
        "**Strict local-first data residency.** Speech models, classifiers, embeddings, and multimodal language models run inside the operator's deployment perimeter. Audio files are encrypted at rest, and no customer audio or ticket data leaves the host.",
    ]),
    ("h2", "Verified release status (5 December 2026)"),
    ("stats", [
        ("89.2%", "straight-through success: 33 of 37 completed seeded/validation tickets traversed the pipeline without rework"),
        ("21.2 s", "95th percentile pipeline processing time on the live System Performance view (within the 30 s target)"),
        ("0.0%", "pipeline error rate across completed cases on the live dashboard"),
        ("296", "automated tests passing (1 environment-dependent settings test deselected under .env overrides)"),
    ]),
    ("p", "Operational and pipeline figures in this specification reflect the verified v4 build on 5 December 2026 using simulated recordings from the SVR Voicemail Corpus and seeded operational queues, not live subscriber traffic. Note that the `100%` urgent-case health readout on the live dashboard confirms zero breached urgent tickets, subject to an SLA state-label string mismatch disclosed in Chapters 9 and 12, and that an earlier `qwen2.5:3b` 36-ticket stress run exceeded `30 s` at `p95` when LLM adjudication triggered."),
    ("h2", "What reviewers are asked to decide"),
    ("p", "Approve SVR System for a bounded operator pilot, subject to closing the four acceptance gates in Chapter 13: a fresh controlled latency benchmark on the final `gemma3:4b` stack, a one-time evaluation on the held-out `518`-row test split, a standalone Egyptian Arabic speech-recognition Word Error Rate (WER) check, and legal sign-off alongside minor operational hardening."),
]

CH1 = [
    ("h1", "1. About This Document"),
    ("h2", "1.1 Purpose"),
    ("p", "This specification documents the architecture, role hierarchy, self-improving agent design, verified performance evidence, and security controls of SVR System Version 4.0. It supports technical and executive pilot acceptance review. Every quantitative claim traces directly to a repository artifact listed in Appendix D."),
    ("h2", "1.2 Audience guide"),
    ("tbl", "Reader groups and priority chapters", ["Reviewer group", "Primary focus", "Priority chapters"], [
        ["Operations leadership", "Operational value, differentiation, risk, pilot gates", "Executive Summary, Chapters 2, 3, 12, 13"],
        ["Customer care management", "Role hierarchy, daily workflow, SLA targets, scorecards", "Chapters 4, 5, 8"],
        ["Security, privacy, legal", "Law 151/2020 posture, local AI controls, RBAC boundaries", "Chapters 10, 12, Appendix D"],
        ["Engineering and AI leads", "Pipeline stages, ONNX/LLM runtime, memory, test evidence", "Chapters 6, 7, 9, Appendices B, C"],
    ], [4.6, 6.4, 5.4]),
    ("h2", "1.3 Evidence discipline"),
    ("p", "Every capability in this document is classified strictly as implemented, measured, or planned:"),
    ("bul", [
        "**Implemented** capabilities exist in the Version 4.0 codebase and ran during automated testing or the live multi-role browser audit on 5 December 2026.",
        "**Measured** figures originate from a specific test suite, model evaluation run, latency benchmark, or live API snapshot with dataset and date named explicitly.",
        "**Planned** capabilities belong to post-pilot phases (Chapter 13) and never count toward current operational metrics.",
    ]),
    ("note", "Simulated evidence boundary.", "All speech and classification benchmarks in this specification use the SVR Voicemail Corpus, recorded by speakers simulating telecom issues with acted emotions. Live telephony noise, overlapping dialects, and subscriber churn prevalence may alter field metrics."),
    ("h2", "1.4 Evolution from earlier routing specifications"),
    ("p", "Earlier internal documents framed SVR as a lightweight routing tool. Version 4.0 supersedes those drafts across workflow scope, organizational hierarchy, AI runtime, and evaluation metrics (Table 1.2)."),
    ("tbl", "Architectural evolution from initial routing concept to Version 4.0", ["Dimension", "Earlier prototype framing", "Version 4.0 production baseline"], [
        ["Product scope", "Voicemail to routed ticket", "End-to-end care operations: triage, callback recording, self-improving memory, and workforce analytics"],
        ["Team topology", "Three generic skills (Network, Billing, General)", "Four specialized departments with distinct technical and soft-skill catalogs"],
        ["Language model", "Text-only Qwen 2.5 3B without workspace tools", "Multimodal Gemma 3 4B via local Ollama, reasoning mode disabled, strict AR/EN output guard"],
        ["Memory", "None (`no RAG, no vector store`)", "Working, episodic, semantic, procedural, and pgvector HNSW solution/anti-pattern memory"],
        ["Callback loop", "Out of scope", "In-browser WAV capture, dual-speaker acoustic diarization, Cohere STT, and automated post-call analysis"],
        ["Management roles", "Single generic supervisor role", "Three strict RBAC tiers (Admin, Department Supervisor, Care Specialist) with separated duties"],
        ["Headline metric", "Offline classifier macro-F1", "Live Straight-Through End-to-End Success Rate backed by 6-station telemetry and validation F1"],
    ], [3.0, 5.4, 8.0]),
]

CH2 = [
    ("h1", "2. Business Context and Operational Problem"),
    ("h2", "2.1 Telecom customer care context in Egypt"),
    ("p", "Egyptian telecommunications operators support subscriber operations across hotline, mobile application, retail branch, and web channels. Public operator documentation for Telecom Egypt (`te.eg`), for instance, cites consumer care channels `111` and `19777` alongside `ISO 9001:2015` Quality Management certification. Unresolved disputes escalate to Egypt's National Telecommunication Regulatory Authority (NTRA), whose public guidance grants operators `48` hours for initial complaint response before regulatory escalation."),
    ("p", "Neither Telecom Egypt nor NTRA publishes a second-level service target for internal voicemail-to-specialist triage. SVR System therefore establishes an operational target of `30,000 ms` (`30 s`) at the `95th` percentile (`p95`) for clips up to `60` seconds, pairing measured local runtime profiles with `ETSI EG 202 057-1` guidance on monitoring calls answered within `20` seconds. External regulatory context citations appear in Appendix D."),
    ("h2", "2.2 Legacy voicemail queue failures"),
    ("p", "Product requirements identify five recurring failure modes in manual telecom voicemail operations:"),
    ("bul", [
        "**First-in, first-out blindness.** High-urgency service outages and churn-risk callers wait behind low-priority general inquiries.",
        "**Cold callbacks.** Specialists must play back raw audio before understanding the caller's intent, increasing call duration and customer frustration.",
        "**Unsearchable audio silos.** Critical subscriber complaints remain locked inside unstructured `.wav` or `.mp3` files with no structured taxonomy.",
        "**Loss of resolution knowledge.** When a skilled specialist resolves an unusual fault, the troubleshooting path ends with the call rather than helping peers.",
        "**Lack of management visibility.** Supervisors lack real-time SLA delay counters, attempt counts per resolution, and per-employee response metrics.",
    ]),
    ("h2", "2.3 Beyond triage routing"),
    ("p", "Basic queue routing only moves an unresolved audio file to a different inbox faster. Meaningful operational ROI requires preparing the specialist with prior solved cases before dialing, capturing what worked or failed during the callback, enforcing response timers per priority tier, and giving leadership clean visibility into bottlenecks across departments and pipeline stages."),
    ("h2", "2.4 Market positioning and alternatives"),
    ("p", "Internal market scans across four adjacent software categories identified no direct commercial competitor publishing pricing for Egyptian Arabic voicemail classification, routing, and closed-loop callback learning. Table 2.1 summarizes structural gaps across existing alternatives."),
    ("tbl", "Existing operational alternatives versus SVR System", ["Alternative", "Strength", "Operational gap addressed by SVR System"], [
        ["Manual agent listening", "Zero software integration cost", "Arrival-order delays, cold callbacks, high listening overhead, zero organizational learning"],
        ["Generic speech-to-text tools", "Produces searchable raw transcripts", "Weak Egyptian Arabic telecom accuracy; lacks triage labels, priority rules, SLA countdowns, and callback coaching"],
        ["Cloud LLM chatbots", "Fluent conversational drafting", "Violates telecom data residency; ungrounded in local tickets, RBAC boundaries, or workflow states"],
        ["Traditional IVR / CCaaS suites", "Mature live telephony and SIP routing", "Centered on live ACD routing; omits post-call voicemail learning loops, multimodal brief coaching, and granular E2E station metrics"],
    ], [3.8, 5.0, 7.6]),
]

CH3 = [
    ("h1", "3. Product Overview"),
    ("h2", "3.1 Platform summary"),
    ("p", "SVR System delivers an integrated web workspace (`EN/AR`, right-to-left supported), an asynchronous AI processing pipeline, and four role-contextualized AI assistants inside a single self-hosted stack. Every case progresses across six tracked stations, from intake to resolution or closure (Figure 3.1)."),
    ("fig", "fig_lifecycle.png", 6.4, "The six-station case journey. Stations 1 to 4 run automatically; Stations 5 and 6 execute under specialist ownership with Copilot assistance."),
    ("h2", "3.2 Architectural principles"),
    ("tbl", "Core product principles governing implementation", ["Principle", "Concrete enforcement in SVR System"], [
        ["Human authority over external actions", "The platform never dials or messages subscribers and never closes a ticket autonomously. Only assigned specialists initiate or finish callbacks."],
        ["End-to-end entity traceability", "Voicemail, ticket, callback call attempt, callback report, and learned solution memory share an explicit foreign-key chain."],
        ["Local-first data residency", "Ollama URLs must resolve to loopback or internal Docker hostnames; ASR models load strictly from local caches."],
        ["Care-domain language", "Customer-care screens replace internal ML terminology with clear operational states, countdowns, and plain-language labels."],
        ["Strict role boundaries", "RBAC and server-side IDOR checks confine Specialists to own assigned tickets and Supervisors to own department queues."],
        ["Safe uncertainty handling", "Low-confidence predictions and severe acoustic failures enter the Human Review Queue rather than silent auto-routing. A supervisor/admin kill switch halts auto-routing immediately."],
    ], [4.4, 12.0], {"first_col_bold": True}),
    ("h2", "3.3 Scope boundaries"),
    ("h3", "Included in Version 4.0"),
    ("bul", [
        "Voicemail upload and browser recording (`.wav`, `.mp3`, `.m4a` up to `25 MB` and `60 s`) with Fernet encryption at rest.",
        "Egyptian Arabic speech transcription preserving English telecom terminology, four-head MARBERTv2 ONNX classification, deterministic priority scoring, and skill-matched routing.",
        "Four telecom departments (`Network & SIM`, `Billing, Balance & Offers`, `Digital App & Account`, `Customer Care & Retention`), real-time WebSocket queue updates, and bilingual `EN/AR` RTL/LTR UI.",
        "Callback Studio with up to `50 MB` / `600 s` browser audio recording, dual-speaker acoustic diarization, Cohere transcription, and `resolved` / `follow_up` structured reports.",
        "Five-layer agent memory (`pgvector` HNSW cosine search on solution memory), three role-bound conversational assistants, proactive queue observer, workforce scorecards, and Admin-only System Performance monitoring.",
        "Role-based access controls, double-submit CSRF protection, audit logging, and `90`-day configurable retention controls.",
    ]),
    ("h3", "Excluded from Version 4.0"),
    ("bul", [
        "Live SIP/PSTN telephony trunks, automated outbound dialing, SMS/WhatsApp dispatch, and external CRM connectors (planned Phase 2).",
        "Multi-tenant isolation across distinct telecom companies on one shared database (current release is single-organization; planned Phase 3).",
        "Real-time multi-party call streaming and acoustic audio emotion classification (evaluated and formally closed after failing to beat the text baseline).",
        "Non-Egyptian Arabic regional dialects such as Gulf or Levantine (planned Phase 3).",
    ]),
]

CH4 = [
    ("h1", "4. Roles and Operating Hierarchy"),
    ("p", "Telecom customer care requires clear separation between strategic oversight, departmental supervision, and front-line resolution. SVR System enforces this hierarchy across database queries, API routes, frontend screens, and AI agent personas (Figure 4.1)."),
    ("fig", "fig_hierarchy.png", 6.4, "Operating hierarchy and agent alignment: Operations Admin, four Department Supervisors, and five seeded Specialists per department."),
    ("h2", "4.1 Role permissions and separation of duties"),
    ("tbl", "Three-tier RBAC permissions and strict restrictions", ["Role", "Primary mandate", "Authorized capabilities", "Enforced restrictions (`403` blocked)"], [
        ["Operations Admin", "Cross-department governance and system configuration", "View all departments, employee scorecards, and tickets; manage specialists, skills, script templates, confidence/retention/sampling settings; access System Performance (`/system-performance`); correct labels and reassign tickets", "Cannot start, finish, or cancel callbacks; cannot transition tickets to `in_progress`, `follow_up`, or `resolved`; zero ticket side chats"],
        ["Department Supervisor", "Department queue execution and team coaching", "View own department tickets, team dashboard, and employee scorecards; reassign within department; preview and confirm label corrections; toggle auto-routing kill switch; trigger observer sweeps", "Blocked from System Performance (`/system-performance`), modifying global thresholds/retention/sampling/skills/templates, editing agent roster, handling callbacks, and opening ticket side chats (cross-dept audit/monitoring exposure disclosed in Chapter 12)"],
        ["Care Specialist", "Front-line subscriber resolution", "View own assigned cases (`My Cases`); start, record, cancel, and finish callbacks (`resolved` / `follow_up`); update active case status; use Care Colleague on own tickets", "Blocked from viewing peers' cases, correcting classification labels, reassigning tickets, editing system settings, viewing audit logs, or accessing monitoring/evaluation"],
    ], [2.6, 3.0, 5.8, 5.0], {"first_col_bold": True}),
    ("note", "Manager callback block.", "API route guards on callback endpoints and ticket status updates explicitly block Operations Admins and Department Supervisors from handling cases directly (`403`), directing managers to assign the case to a Care Specialist."),
    ("h2", "4.2 Department structure and skill routing"),
    ("p", "Tickets route to four seeded departments matching telecom operations (Table 4.2). Each seeded department includes one supervisor and five specialists (`capacity = 5` concurrent open cases per specialist across morning, evening, and night shifts)."),
    ("tbl", "Departments and category routing assignments", ["Department", "Classification", "Mapped complaint categories"], [
        ["Network & SIM", "Technical", "`network_and_connectivity`, `sim_services`"],
        ["Billing, Balance & Offers", "Technical", "`billing_and_charges`, `balance_and_data`, `offers_and_packages`"],
        ["Digital App & Account", "Technical", "`app_and_account`"],
        ["Customer Care & Retention", "Non-technical", "`cancellation_request`, `branch_and_staff`, `no_reply_or_long_wait`, `thanks_or_praise`, `other`"],
    ], [5.0, 3.0, 8.4], {"first_col_bold": True}),
    ("p", "Technical departments score candidate specialists using domain technical skills (`exact category +10`, `department skill +5`). When a caller is classified as `mad`, `frustrated`, or `at_risk`, the router adds a weighted soft-skill boost (`x20` for `angry_customer_handling`, `de_escalation`, or `churn_retention`). Non-technical Customer Care routing intentionally ignores hardware technical skills so retention specialists match on department and soft skills, breaking ties by lowest active workload."),
    ("h2", "4.3 Logical multi-agent alignment"),
    ("p", "Rather than loading four separate weights into limited GPU memory, SVR System orchestrates four specialized AI personas over a single shared `gemma3:4b` runtime, isolating each persona by system prompt, UI view, and role-filtered read-only tools (Table 4.3)."),
    ("tbl", "Role-aligned AI agents (personas, UI titles, and operational boundaries)", ["Agent (Code / UI Title)", "Serves", "Core assistance", "Boundary constraint"], [
        ["Domain Specialist Copilot (`Care Colleague`)", "Care Specialist (one ticket per side chat)", "Pre-warmed discovery brief (opening greeting, diagnostic questions, resolution steps, cautions); multimodal image diagnosis; call history trace and farewell summary", "Strictly read-only; cannot alter status, assignments, or labels"],
        ["Dept Supervisor Assistant (`Team Lead AI`)", "Department Supervisor (department Main chat)", "Monitors the 5 team specialists, daily assigned vs resolved counts, SLA countdown delays, follow-up backlogs, and ratings", "Department-scoped prompt context; zero ticket side chats"],
        ["Admin Executive Agent (`Exec Analyst`)", "Operations Admin (executive Main chat)", "Cross-department productivity, SLA delay hotspots, employee rankings, and global queue health", "Never troubleshoots individual subscriber tickets; zero ticket side chats"],
        ["Proactive Observer (`proactive_observer`)", "Admin, Department Supervisors, and Specialists", "Autonomous 60 s background sweep surfacing high-signal alerts with route deep-links", "Raises deduplicated notifications only; never mutates tickets"],
    ], [3.6, 3.0, 6.2, 3.6], {"first_col_bold": True}),
    ("p", "Care Specialists start with a clean `Main` workspace focused strictly on notifications and general queries. Ticket side chats instantiate lazily only when the specialist requests AI guidance on a specific case (`is_activated = True`), eliminating unrequested queue clutter. Admin and Supervisor assistants remain strictly single-channel (`Main` only)."),
]
