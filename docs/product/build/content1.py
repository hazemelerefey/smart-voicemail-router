"""Content, part 1: executive summary and chapters 1 to 4."""

from pathlib import Path

SADA_AVATAR = Path(__file__).resolve().parents[1] / "avatars" / "sada-avatar.png"

EXEC = [
    ("h1", "Executive Summary"),
    ("p", "SadaOps is a self-hosted multi-agent AI platform for telecom customer care. It manages cases from Egyptian Arabic voicemail intake through triage, department routing, specialist callbacks and resolution tracking. It starts the response clock after triage and gives the assigned specialist the transcript, a case brief and the routing rationale. Supervisors track queue and team performance, and administrators monitor how cases move through the system across departments."),
    ("h2", "System performance"),
    ("stats", [
        ("89.2%", "Straight-Through End-to-End Success Rate"),
        ("0 errors", "pipeline failures across all 37 cases"),
        ("21.24 s", "p95 processing time in the seeded audit"),
    ]),
    ("p", "In the 5 December seeded audit, 33 of 37 cases passed through automated voicemail intake and triage without manual correction, reassignment or escalation for review. Four cases went to review. Section 9.4 reports the audit conditions. A fresh controlled run on the Gemma configuration remains a pilot requirement."),
    ("h2", "Operating model"),
    ("p", "The release is designed for a single operator. The Operations Admin manages platform settings and sees performance across departments. Department Supervisors manage queues and assignments, and Care Specialists handle callbacks. Speech recognition, classification, embeddings and Copilot inference run within the deployment perimeter. When callback audio is available, an asynchronous job can turn the recorded outcome into a searchable reference for similar cases."),
    ("h2", "Pilot acceptance"),
    ("p", "The project is submitted for technical assessment of a controlled operator pilot. Before subscriber traffic is introduced, the operator must approve the updated privacy assessment and confirm the access, retention and recovery controls. Engineering acceptance also requires an independent Egyptian Arabic speech-recognition check, an approved release-evaluation protocol and verification of the callback SLA counter. Chapter 13 specifies the acceptance evidence."),
]

CH1 = [
    ("h1", "1. About This Document"),
    ("h2", "1.1 Purpose"),
    ("p", "This specification records the architecture, operating responsibilities and validation evidence for SadaOps. The repository and technical artifacts use the original project name, Smart Voicemail Router (SVR). The implementation baseline is commit 1fb01b8 on master. Appendix D identifies the sources used for verification."),
    ("h2", "1.2 Audience guide"),
    ("tbl", "Reader groups and priority chapters", ["Reviewer group", "Primary focus", "Priority chapters"], [
        ["Operations leadership", "Operational value, differentiation, risk, pilot gates", "Executive Summary, Chapters 2, 3, 12, 13"],
        ["Customer care management", "Role hierarchy, daily workflow, SLA targets, scorecards", "Chapters 4, 5, 8"],
        ["Security, privacy, legal", "Law 151/2020 posture, local AI controls, RBAC boundaries", "Chapters 10, 12, Appendix D"],
        ["Engineering and AI leads", "Pipeline stages, ONNX/LLM runtime, memory, test evidence", "Chapters 6, 7, 9, Appendices B, C"],
    ], [4.6, 6.4, 5.4]),
    ("h2", "1.3 Evidence discipline"),
    ("p", "Source and configuration establish implementation. Test results retain the dataset, runtime and date of the original run. The SVR Voicemail Corpus contains acted Egyptian Arabic calls. Live telephone audio and complaint prevalence may differ."),
    ("h2", "1.4 Evolution from earlier routing specifications"),
    ("p", "Table 1.2 records the major changes from the routing prototype to the release reviewed here."),
    ("tbl", "Architectural evolution from initial routing concept to the implemented system", ["Dimension", "Initial prototype", "Implemented system"], [
        ["Product scope", "Voicemail to routed ticket", "Triage, callback recording, searchable case outcomes and workforce reporting"],
        ["Team topology", "Three generic skills (Network, Billing, General)", "Four specialized departments with distinct technical and soft-skill catalogs"],
        ["Language model", "Qwen 2.5 3B", "Local Gemma 3 4B with image input and role-based tools"],
        ["Memory", "No retrieval store", "Five memory layers, with pgvector for callback references"],
        ["Callback loop", "Out of scope", "Browser audio capture, diarization and post-call analysis"],
        ["Management roles", "Single generic supervisor role", "Operations Admin, Department Supervisor and Care Specialist"],
        ["Headline metric", "Offline classifier macro-F1", "Straight-through processing and six-station telemetry, alongside validation macro-F1"],
    ], [3.0, 5.4, 8.0]),
]

CH2 = [
    ("h1", "2. Business Context and Operational Problem"),
    ("h2", "2.1 Telecom customer care context in Egypt"),
    ("p", "Telecom customer-care teams receive complaints through hotlines, retail branches and digital channels. When a caller leaves a recording for follow-up, the care team must recover the request, assign an owner and start the response process without the caller on the line."),
    ("p", "SVR uses a 30 s p95 engineering target for automated processing of clips up to 60 s. Callback response targets are tracked separately by ticket priority. Appendix D identifies the source of the engineering target."),
    ("h2", "2.2 Legacy voicemail queue failures"),
    ("p", "The workflow addresses five failure modes identified in the product requirements."),
    ("bul", [
        "**Queue ordering.** Arrival order can delay high-urgency cases behind routine inquiries.",
        "**Preparation time.** Specialists must listen to the message before they can establish the reason for the call.",
        "**Case indexing.** Audio files alone provide no structured complaint category or searchable request.",
        "**Resolution history.** Troubleshooting steps are difficult to recover from a completed call without a report.",
        "**Service measurement.** Supervisors need timestamps and attempt counts to distinguish queue delay from repeat contact.",
    ]),
    ("h2", "2.3 Beyond triage routing"),
    ("p", "At callback start, SVR records the first-response time. The callback outcome is retained with its attempt number. Supervisors can distinguish late first contact from cases that require several attempts, while specialists can retrieve prior outcomes for similar complaints."),
    ("h2", "2.4 Market positioning and alternatives"),
    ("p", "Table 2.1 compares the function served by four common operating approaches. Capabilities vary by product and operator integration."),
    ("tbl", "Existing operational alternatives versus SVR System", ["Alternative", "Strength", "Operational gap addressed by SVR System"], [
        ["Manual agent listening", "Uses existing listening and callback procedures", "Requires a separate process for priority, tracking and case history"],
        ["Generic speech-to-text tools", "Produces searchable raw transcripts", "Requires separate validation for Egyptian Arabic telecom speech and integration with queue and callback records"],
        ["Cloud LLM chatbots", "Fluent conversational drafting", "Requires approval for external processing and integration with ticket permissions"],
        ["Traditional IVR / CCaaS suites", "Mature live telephony and SIP routing", "Voicemail triage, callback reporting and analytics depend on the deployed configuration"],
    ], [3.8, 5.0, 7.6]),
]

CH3 = [
    ("h1", "3. Product Overview"),
    ("h2", "3.1 Platform summary"),
    ("p", "SVR combines a bilingual English and Arabic workspace, a queued intake pipeline and a local Copilot with a distinct role profile for each user tier. Figure 3.1 shows how an incoming voicemail becomes a case and moves through callback and closure."),
    ("fig", "fig_lifecycle.png", 6.4, "Six stations from intake to closure. The worker runs intake through routing. Specialists handle callbacks and record outcomes."),
    ("h2", "3.2 Architectural principles"),
    ("tbl", "Product design rules", ["Principle", "Implementation"], [
        ["Human authority", "Only the assigned Specialist records a callback. The call is placed on operator equipment."],
        ["Traceability", "Foreign keys link the voicemail, ticket, callback attempts, reports and retrieval entries."],
        ["Local inference", "Speech models load from local files. Ollama uses loopback or the internal Docker service."],
        ["Scoped access", "Ticket access follows role, department or assignment. Chapter 12 lists shared-route exceptions."],
        ["Review and intervention", "Uncertain cases enter Human Review. Authorized managers can pause auto-routing."],
    ], [4.4, 12.0], {"first_col_bold": True}),
    ("h2", "3.3 Scope boundaries"),
    ("h3", "Implemented capabilities"),
    ("p", "The release covers voicemail intake, classification and routing across four departments. It includes a bilingual queue, browser callback capture, structured outcomes, local retrieval and role-based Copilot. Supervisor scorecards and the Admin System Performance view use the same case records."),
    ("h3", "System boundaries"),
    ("p", "Live SIP/PSTN integration, automated outbound contact, CRM connectors, shared multi-tenant hosting and additional Arabic dialects are outside this release. The product requirements also exclude multi-party streaming and acoustic emotion classification."),
]

CH4 = [
    ("h1", "4. Roles and Operating Hierarchy"),
    ("p", "The three roles divide platform administration, department supervision and case handling. API access checks govern ticket and callback actions independently of which controls appear in the interface."),
    ("fig", "fig_hierarchy.png", 6.4, "Operating hierarchy and agent alignment: Operations Admin, four Department Supervisors, and five seeded Specialists per department."),
    ("h2", "4.1 Role permissions and separation of duties"),
    ("tbl", "Role-based access to cases and administration", ["Role", "Primary mandate", "Authorized capabilities", "Enforced restrictions (`403` blocked)"], [
        ["Operations Admin", "Cross-department governance and system configuration", "View all departments, employee scorecards, and tickets; manage specialists, skills, script templates, confidence/retention/sampling settings; access System Performance (`/system-performance`); correct labels and reassign tickets", "Cannot start, finish, or cancel callbacks; cannot transition tickets to `in_progress`, `follow_up`, or `resolved`; zero ticket side chats"],
        ["Department Supervisor", "Department queue execution and team coaching", "View own department tickets, team dashboard, and employee scorecards; reassign within department; preview and confirm label corrections; toggle auto-routing kill switch; trigger observer sweeps", "Blocked from System Performance (`/system-performance`), modifying global thresholds/retention/sampling/skills/templates, editing agent roster, handling callbacks, and opening ticket side chats (cross-dept audit/monitoring exposure disclosed in Chapter 12)"],
        ["Care Specialist", "Front-line subscriber resolution", "View own assigned cases (`My Cases`); start, record, cancel, and finish callbacks (`resolved` / `follow_up`); update active case status; use Care Colleague on own tickets", "Blocked from viewing peers' cases, correcting classification labels, reassigning tickets, editing system settings, viewing audit logs, or accessing monitoring/evaluation"],
    ], [2.6, 3.0, 5.8, 5.0], {"first_col_bold": True}),
    ("note", "Callback authorization", "Callback start, finish and cancellation require the assigned Specialist. Manager accounts receive HTTP 403 for these actions."),
    ("h2", "4.2 Department structure and skill routing"),
    ("p", "Tickets route to four seeded departments matching telecom operations (Table 4.2). Each seeded department includes one supervisor and five specialists (`capacity = 5` concurrent open cases per specialist across morning, evening, and night shifts)."),
    ("tbl", "Departments and category routing assignments", ["Department", "Classification", "Mapped complaint categories"], [
        ["Network & SIM", "Technical", "`network_and_connectivity`, `sim_services`"],
        ["Billing, Balance & Offers", "Technical", "`billing_and_charges`, `balance_and_data`, `offers_and_packages`"],
        ["Digital App & Account", "Technical", "`app_and_account`"],
        ["Customer Care & Retention", "Non-technical", "`cancellation_request`, `branch_and_staff`, `no_reply_or_long_wait`, `thanks_or_praise`, `other`"],
    ], [5.0, 3.0, 8.4], {"first_col_bold": True}),
    ("p", "For technical departments, an exact category match adds 10 points and a department skill adds 5. The router weights the relevant de-escalation or retention skills when a caller is classified as mad, frustrated or at risk. Customer Care & Retention uses department and soft skills. Active workload breaks score ties."),
    ("h2", "4.3 Logical multi-agent alignment"),
    ("p", "Sada is the AI assistant in SadaOps. Its three conversational modes share one local Gemma model. Each mode receives role-specific prompts and read-only tools. The queue observer runs separately as a periodic service."),
    ("fig", SADA_AVATAR, 1.3, "Sada, the SadaOps AI assistant."),
    ("tbl", "Sada's assistant modes and the queue observer", ["Component", "Users", "Function", "Access boundary"], [
        ["Care Colleague", "Care Specialist", "Shows the case brief, prior callback history and relevant troubleshooting steps. Accepts image attachments.", "Assigned case and read-only tools"],
        ["Team Lead AI", "Department Supervisor", "Summarizes assignments, resolutions, callback delays and follow-up backlog.", "Department context in Main chat"],
        ["Exec Analyst", "Operations Admin", "Summarizes workload and response metrics across departments.", "Organization context in Main chat"],
        ["Proactive Observer", "All three roles", "Scans the queue every 60 s and links alerts to the relevant view.", "Scoped notifications without ticket updates"],
    ], [3.6, 3.0, 6.2, 3.6], {"first_col_bold": True}),
    ("p", "The Specialist workspace opens in Main. A ticket conversation appears when the Specialist requests guidance on an assigned case. Supervisors and Admins use Main."),
]
