"""Idempotent bootstrap seed for default telecom organization, agents, mappings, templates, and users."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .auth import hash_password
from .config import Settings
from .models import (
    Agent,
    AgentChatSession,
    Assignment,
    AssistantNotification,
    CallbackCall,
    Department,
    EvalRun,
    Organization,
    ScriptTemplate,
    SkillMapping,
    SystemSetting,
    Ticket,
    User,
    UserSession,
)
from .services.sla import record_first_callback_response, start_ticket_sla
from .taxonomy import DEFAULT_SKILL_MAPPING, DEPARTMENT_SKILL_BY_SLUG, SKILL_TO_DEPARTMENT_SLUG

# Grounded telecom customer-care templates (FR14, FR15, AI6, AI7, zero invented facts)
DEFAULT_TEMPLATES: dict[str, dict[str, str]] = {
    "network_and_connectivity": {
        "customer_request_ar": "المشترك يبلغ عن مشكلة في تغطية الشبكة أو جودة الاتصال ويطلب المتابعة.",
        "customer_request_en": "Subscriber reports a mobile network coverage or connectivity issue and requests technical follow-up.",
        "template_ar": "ممكن توضح المشكلة بتحصل في المكالمات ولا في الإنترنت، وبتظهر في مكان معين؟",
        "template_en": "Hello from Network Care. We received your voicemail regarding network and connectivity and are calling back to review your line status.",
    },
    "billing_and_charges": {
        "customer_request_ar": "المشترك يراجع رسوم أو خصومات على الفاتورة ويطلب توضيحها.",
        "customer_request_en": "Subscriber reports a billing or charge inquiry and requests invoice clarification.",
        "template_ar": "ممكن توضح أنهي بند في الفاتورة أو أنهي رسوم محتاج تستفسر عنها؟",
        "template_en": "Hello from Billing & Bundles Care. We received your voicemail regarding billing and charges and are calling to review the statement details.",
    },
    "balance_and_data": {
        "customer_request_ar": "المشترك يستفسر أو يشتكي من الرصيد أو استهلاك باقة الإنترنت.",
        "customer_request_en": "Subscriber reports an issue with mobile balance or data bundle consumption.",
        "template_ar": "استفسارك عن الرصيد ولا عن استهلاك الإنترنت؟ ممكن توضح إيه اللي لاحظته؟",
        "template_en": "Hello from Billing & Bundles Care. We received your voicemail regarding balance and data usage and are calling to check your account.",
    },
    "app_and_account": {
        "customer_request_ar": "المشترك يواجه مشكلة في التطبيق أو الوصول إلى حساب المشترك.",
        "customer_request_en": "Subscriber reports an issue with the operator app or subscriber account access.",
        "template_ar": "المشكلة في تسجيل الدخول ولا في استخدام خدمة جوه التطبيق؟ ممكن توضح عند أنهي خطوة ظهرت؟",
        "template_en": "Hello from Subscriber Care. We received your voicemail regarding the app and subscriber account and are calling to assist.",
    },
    "branch_and_staff": {
        "customer_request_ar": "المشترك يشارك ملاحظة أو شكوى حول تجربة الفرع أو موظفي الخدمة.",
        "customer_request_en": "Subscriber shares feedback or a complaint regarding a retail branch or care staff interaction.",
        "template_ar": "شكرًا إنك شاركتنا ملاحظتك. ممكن توضح لنا تفاصيل أكتر عن ملاحظتك بخصوص الفرع أو فريق الخدمة؟",
        "template_en": "Hello from Subscriber Care. We received your voicemail regarding branch and staff service and are calling to follow up.",
    },
    "no_reply_or_long_wait": {
        "customer_request_ar": "المشترك يبلغ عن تأخر الرد أو عدم المتابعة على بلاغ سابق.",
        "customer_request_en": "Subscriber reports delayed response or lack of follow-up on a prior care ticket.",
        "template_ar": "ممكن توضح لنا تفاصيل أكتر عن التواصل أو الانتظار، وإيه المساعدة اللي محتاجها دلوقتي؟",
        "template_en": "Hello from Network Care Follow-up. We received your voicemail regarding delayed response and are calling now to follow up.",
    },
    "cancellation_request": {
        "customer_request_ar": "المشترك يطلب إلغاء الخدمة أو إيقاف الخط.",
        "customer_request_en": "Subscriber requests service cancellation or line termination review.",
        "template_ar": "ممكن توضح أنهي خدمة بتسأل عن إلغائها؟ نقدر نوضح لك الخطوات والشروط الخاصة بيها.",
        "template_en": "Hello from Subscriber Retention Care. We received your voicemail regarding line cancellation and are calling to review your request.",
    },
    "thanks_or_praise": {
        "customer_request_ar": "المشترك يوجه شكر أو إشادة بجودة الخدمة.",
        "customer_request_en": "Subscriber shares appreciation or positive feedback for service quality.",
        "template_ar": "شكرًا إنك شاركتنا تجربتك. يسعدنا نعرف إيه اللي عجبك في الخدمة.",
        "template_en": "Hello from Subscriber Care. Thank you for your positive voicemail feedback, we are calling briefly to confirm your satisfaction.",
    },
    "other": {
        "customer_request_ar": "المشترك يطرح استفسار عام يحتاج إلى متابعة من خدمة المشتركين.",
        "customer_request_en": "Subscriber leaves a general telecom care inquiry requiring callback clarification.",
        "template_ar": "ممكن توضح موضوع استفسارك وإيه المساعدة اللي محتاجها؟",
        "template_en": "Hello from Subscriber Care. We received your voicemail and are calling back to review your request.",
    },
    "offers_and_packages": {
        "customer_request_ar": "المشترك يستفسر أو يشتكي بخصوص العروض والباقات المتاحة.",
        "customer_request_en": "Subscriber asks about or reports an issue with telecom rate plans, offers, or packages.",
        "template_ar": "ممكن توضح أنهي عرض أو باقة بتسأل عنها، أو إيه أهم حاجة بتدور عليها في الباقة؟",
        "template_en": "Hello from Billing & Bundles Care. We received your voicemail regarding offers and packages and are calling to assist.",
    },
    "sim_services": {
        "customer_request_ar": "المشترك يطلب مساعدة في خدمات الشريحة أو استبدال الشريحة أو eSIM.",
        "customer_request_en": "Subscriber requests assistance with SIM card, SIM swap, or eSIM provisioning services.",
        "template_ar": "استفسارك عن تفعيل الشريحة، استبدالها، ولا عن استخدامها؟ ممكن توضح إيه اللي محتاجه؟",
        "template_en": "Hello from Network & SIM Care. We received your voicemail regarding SIM services and are calling to assist.",
    },
}


def seed_initial_data(db: Session, settings: Settings) -> Organization:
    """Ensure the default single-tenant organization, agents, skills, templates, and users exist."""
    org = db.scalar(select(Organization).where(Organization.slug == settings.svr_org_slug))
    if org is None:
        org = Organization(name=settings.svr_org_name, slug=settings.svr_org_slug)
        db.add(org)
        db.flush()

    sys_setting = db.get(SystemSetting, org.id)
    if sys_setting is None:
        sys_setting = SystemSetting(
            organization_id=org.id,
            confidence_threshold=0.5,
            auto_routing_enabled=True,
            retention_days=90,
            weekly_sample_rate=0.05,
        )
        db.add(sys_setting)

    for category, skill_name in DEFAULT_SKILL_MAPPING.items():
        existing_map = db.scalar(
            select(SkillMapping).where(
                SkillMapping.organization_id == org.id,
                SkillMapping.category == category,
            )
        )
        if existing_map is None:
            db.add(
                SkillMapping(
                    organization_id=org.id,
                    category=category,
                    skill_name=skill_name,
                )
            )

    for category, tpl in DEFAULT_TEMPLATES.items():
        existing_tpl = db.scalar(
            select(ScriptTemplate).where(
                ScriptTemplate.organization_id == org.id,
                ScriptTemplate.category == category,
            )
        )
        if existing_tpl is None:
            db.add(
                ScriptTemplate(
                    organization_id=org.id,
                    category=category,
                    template_ar=tpl["template_ar"],
                    template_en=tpl["template_en"],
                    customer_request_ar=tpl["customer_request_ar"],
                    customer_request_en=tpl["customer_request_en"],
                    version=1,
                )
            )

    # Migrate legacy "General" skill mappings to "App" / "Care"
    existing_mappings = db.scalars(
        select(SkillMapping).where(SkillMapping.organization_id == org.id)
    ).all()
    for sm in existing_mappings:
        if sm.skill_name == "General" and sm.category in DEFAULT_SKILL_MAPPING:
            sm.skill_name = DEFAULT_SKILL_MAPPING[sm.category]

    # 1. Seed 4 Enterprise Departments
    dept_specs = [
        (
            "network",
            "Network & SIM",
            "الشبكة والشرائح",
            "Signal coverage, 4G/5G connectivity, fiber/home internet, roaming, and SIM/eSIM provisioning.",
            True,
            ["network_and_connectivity", "sim_services"],
            "You are embedded in the Network & SIM department. Focus on RF signal diagnostics, BTS outages, APN/roaming provisioning, SIM/eSIM swaps, and fiber/DSL line health.",
        ),
        (
            "billing",
            "Billing, Balance & Offers",
            "الفواتير والرصيد والعروض",
            "Invoices, unexpected deductions, recharge disputes, bundle pricing, and loyalty/promo offers.",
            True,
            ["billing_and_charges", "balance_and_data", "offers_and_packages"],
            "You are embedded in the Billing, Balance & Offers department. Focus on invoice reconciliation, prepaid balance deductions, bundle quotas, VAS opt-outs, and promo eligibility.",
        ),
        (
            "app",
            "Digital App & Account",
            "التطبيق والحساب الرقمي",
            "MyTelecom mobile app crashes, OTP/login lockouts, digital wallets, and self-service portals.",
            True,
            ["app_and_account"],
            "You are embedded in the Digital App & Account department. Focus on OTP/2FA recovery, app crashes, session lockouts, and digital payment gateway errors.",
        ),
        (
            "care",
            "Customer Care & Retention",
            "خدمة العملاء والاحتفاظ",
            "Escalated complaints, cancellation/retention threats, branch/staff feedback, and non-technical subscriber care.",
            False,
            [
                "cancellation_request",
                "branch_and_staff",
                "no_reply_or_long_wait",
                "thanks_or_praise",
                "other",
            ],
            "You are embedded in Customer Care & Retention. Technical troubleshooting is excluded; prioritize empathy, de-escalation, churn retention, and SLA recovery.",
        ),
    ]
    existing_depts = db.scalars(
        select(Department).where(Department.organization_id == org.id)
    ).all()
    depts_by_slug: dict[str, Department] = {d.slug: d for d in existing_depts}
    for slug, name_en, name_ar, desc, is_tech, cats, prompt in dept_specs:
        dept = depts_by_slug.get(slug)
        if dept is None:
            dept = Department(
                organization_id=org.id,
                slug=slug,
                name_en=name_en,
                name_ar=name_ar,
                description=desc,
                is_technical=is_tech,
                categories_json=cats,
                agent_context_prompt=prompt,
                active=True,
            )
            db.add(dept)
            db.flush()
            depts_by_slug[slug] = dept
        else:
            dept.name_en = name_en
            dept.name_ar = name_ar
            dept.description = desc
            dept.is_technical = is_tech
            dept.categories_json = cats
            if not dept.agent_context_prompt:
                dept.agent_context_prompt = prompt

    # 2. Seed 20 Employee Specialists (5 per department)
    # Format: (dept_slug, code, email, full_name, job_title, shift, level, tech_skills, soft_skills, langs, capacity, order)
    employee_specs: list[tuple[str, str, str, str, str, str, str, list[str], list[str], list[str], int, int]] = [
        ("network", "NET-01", "ahmed.network@telecom.local", "Ahmed El-Masry", "Senior RAN & Connectivity Lead", "morning", "senior", ["Network", "network_and_connectivity", "sim_services"], ["angry_customer_handling", "de_escalation", "arabic_dialect_expert"], ["ar", "en"], 5, 1),
        ("network", "NET-02", "youssef.network@telecom.local", "Youssef Nabil", "SIM & eSIM Provisioning Specialist", "morning", "mid", ["Network", "sim_services"], ["bilingual_support", "arabic_dialect_expert"], ["ar", "en"], 5, 2),
        ("network", "NET-03", "karim.network@telecom.local", "Karim Adel", "Signal & Fiber Reliability Engineer", "evening", "senior", ["Network", "network_and_connectivity"], ["de_escalation", "churn_retention", "vip_empathy"], ["ar", "en"], 5, 3),
        ("network", "NET-04", "mostafa.network@telecom.local", "Mostafa Samir", "Roaming & Carrier Ops Specialist", "evening", "mid", ["Network", "network_and_connectivity", "sim_services"], ["vip_empathy", "bilingual_support"], ["ar", "en"], 5, 4),
        ("network", "NET-05", "tarek.network@telecom.local", "Tarek Mansour", "Night-Shift Escalated Network Specialist", "night", "senior", ["Network", "network_and_connectivity", "sim_services"], ["angry_customer_handling", "churn_retention", "de_escalation"], ["ar"], 5, 5),
        ("billing", "BIL-01", "sara.billing@telecom.local", "Sara Ibrahim", "Senior Billing Disputes Analyst", "morning", "senior", ["Billing", "billing_and_charges", "balance_and_data"], ["angry_customer_handling", "de_escalation", "churn_retention"], ["ar", "en"], 5, 6),
        ("billing", "BIL-02", "nourhan.billing@telecom.local", "Nourhan Khaled", "Balance & Recharge Specialist", "morning", "mid", ["Billing", "balance_and_data", "offers_and_packages"], ["arabic_dialect_expert", "bilingual_support"], ["ar", "en"], 5, 7),
        ("billing", "BIL-03", "omar.billing@telecom.local", "Omar Fathy", "Packages & Loyalty Advisor", "evening", "mid", ["Billing", "offers_and_packages", "balance_and_data"], ["churn_retention", "vip_empathy"], ["ar", "en"], 5, 8),
        ("billing", "BIL-04", "dina.billing@telecom.local", "Dina Sherif", "High-Value Billing & Invoice Specialist", "evening", "senior", ["Billing", "billing_and_charges", "offers_and_packages"], ["vip_empathy", "angry_customer_handling", "de_escalation"], ["ar", "en"], 5, 9),
        ("billing", "BIL-05", "hossam.billing@telecom.local", "Hossam Zaki", "Night-Shift Revenue & Charge Analyst", "night", "mid", ["Billing", "billing_and_charges", "balance_and_data"], ["de_escalation", "arabic_dialect_expert"], ["ar"], 5, 10),
        ("app", "APP-01", "mariam.app@telecom.local", "Mariam Ashraf", "Senior Digital App Support Lead", "morning", "senior", ["App", "app_and_account"], ["angry_customer_handling", "de_escalation", "bilingual_support"], ["ar", "en"], 5, 11),
        ("app", "APP-02", "ziad.app@telecom.local", "Ziad Wagdy", "Account Security & OTP Specialist", "morning", "mid", ["App", "app_and_account"], ["bilingual_support", "vip_empathy"], ["ar", "en"], 5, 12),
        ("app", "APP-03", "rana.app@telecom.local", "Rana Gamal", "Digital Wallet & Login Specialist", "evening", "mid", ["App", "app_and_account"], ["de_escalation", "churn_retention"], ["ar", "en"], 5, 13),
        ("app", "APP-04", "seif.app@telecom.local", "Seif El-Din", "Self-Service Portal Specialist", "evening", "junior", ["App", "app_and_account"], ["arabic_dialect_expert"], ["ar"], 5, 14),
        ("app", "APP-05", "salma.app@telecom.local", "Salma Hany", "Night-Shift App Escalations Specialist", "night", "senior", ["App", "app_and_account"], ["angry_customer_handling", "de_escalation", "churn_retention"], ["ar", "en"], 5, 15),
        ("care", "CAR-01", "farah.care@telecom.local", "Farah Yasser", "Senior Retention & De-escalation Lead", "morning", "senior", [], ["angry_customer_handling", "de_escalation", "churn_retention", "vip_empathy"], ["ar", "en"], 5, 16),
        ("care", "CAR-02", "mina.care@telecom.local", "Mina Hanna", "VIP & Executive Care Specialist", "morning", "senior", [], ["vip_empathy", "de_escalation", "churn_retention", "bilingual_support"], ["ar", "en"], 5, 17),
        ("care", "CAR-03", "aya.care@telecom.local", "Aya Reda", "Subscriber Relations Specialist", "evening", "mid", [], ["arabic_dialect_expert", "bilingual_support"], ["ar", "en"], 5, 18),
        ("care", "CAR-04", "khaled.care@telecom.local", "Khaled Badr", "Retention & Cancellation Prevention Specialist", "evening", "senior", [], ["churn_retention", "angry_customer_handling", "arabic_dialect_expert"], ["ar"], 5, 19),
        ("care", "CAR-05", "hana.care@telecom.local", "Hana Tamer", "After-Hours Care & Escalation Specialist", "night", "mid", [], ["angry_customer_handling", "de_escalation", "arabic_dialect_expert"], ["ar"], 5, 20),
    ]

    existing_agents = db.scalars(
        select(Agent).where(Agent.organization_id == org.id).order_by(Agent.seed_order.asc())
    ).all()
    agents_by_code = {a.employee_code: a for a in existing_agents if a.employee_code}
    agents_by_name = {a.name: a for a in existing_agents}
    employees_by_code: dict[str, Agent] = {}

    for (
        dept_slug,
        code,
        email,
        full_name,
        job_title,
        shift,
        level,
        tech_skills,
        soft_skills,
        langs,
        capacity,
        order,
    ) in employee_specs:
        dept = depts_by_slug[dept_slug]
        dept_skill = DEPARTMENT_SKILL_BY_SLUG[dept_slug]
        combined_skills = list(dict.fromkeys([dept_skill, *tech_skills, *soft_skills]))
        agent = agents_by_code.get(code) or agents_by_name.get(full_name)
        if agent is None:
            agent = Agent(
                organization_id=org.id,
                department_id=dept.id,
                employee_code=code,
                email=email,
                name=full_name,
                job_title=job_title,
                shift=shift,
                experience_level=level,
                skills=combined_skills,
                tech_skills=tech_skills,
                soft_skills=soft_skills,
                languages=langs,
                capacity=capacity,
                current_load=0,
                available=True,
                active=True,
                seed_order=order,
            )
            db.add(agent)
            db.flush()
        else:
            agent.department_id = dept.id
            agent.employee_code = code
            agent.email = email
            agent.job_title = job_title
            agent.shift = shift
            agent.experience_level = level
            if not agent.tech_skills and tech_skills:
                agent.tech_skills = tech_skills
            if not agent.soft_skills and soft_skills:
                agent.soft_skills = soft_skills
            if not agent.languages:
                agent.languages = langs
            agent.skills = list(dict.fromkeys([dept_skill, *agent.tech_skills, *agent.soft_skills]))
            agent.seed_order = order
        employees_by_code[code] = agent

    # 3. Seed Operations Admin + 4 Department Supervisors + 20 Employee Users
    default_pw_hash = hash_password(settings.svr_bootstrap_password)
    seed_users: list[tuple[str, str, str, str | None, str | None]] = [
        ("admin@telecom.local", "Telecom Operations Admin", "admin", None, None),
        (
            "network.supervisor@telecom.local",
            "Network Department Supervisor",
            "supervisor",
            None,
            depts_by_slug["network"].id,
        ),
        (
            "billing.supervisor@telecom.local",
            "Billing Department Supervisor",
            "supervisor",
            None,
            depts_by_slug["billing"].id,
        ),
        (
            "app.supervisor@telecom.local",
            "Digital App Department Supervisor",
            "supervisor",
            None,
            depts_by_slug["app"].id,
        ),
        (
            "care.supervisor@telecom.local",
            "Customer Care Department Supervisor",
            "supervisor",
            None,
            depts_by_slug["care"].id,
        ),
    ]
    for dept_slug, code, email, full_name, *_ in employee_specs:
        emp = employees_by_code[code]
        seed_users.append((email, full_name, "agent", emp.id, depts_by_slug[dept_slug].id))

    users_by_email: dict[str, User] = {}
    for email, full_name, role, agent_id, dept_id in seed_users:
        existing_user = db.scalar(
            select(User).where(User.organization_id == org.id, User.email == email)
        )
        if existing_user is None:
            user = User(
                organization_id=org.id,
                email=email,
                full_name=full_name,
                password_hash=default_pw_hash,
                role=role,
                active=True,
                token_version=1,
                linked_agent_id=agent_id,
                department_id=dept_id,
            )
            db.add(user)
            db.flush()
            users_by_email[email] = user
        else:
            existing_user.role = role
            existing_user.linked_agent_id = agent_id
            existing_user.department_id = dept_id
            users_by_email[email] = existing_user

    # 4. Idempotent migration from legacy generic accounts & agents
    legacy_agent_fallback = {
        "Network Care Specialist": employees_by_code["NET-01"],
        "Billing & Bundles Specialist": employees_by_code["BIL-01"],
        "Subscriber Care Specialist": employees_by_code["CAR-01"],
    }
    legacy_agents = [
        a for a in existing_agents if a.name in legacy_agent_fallback and a.employee_code is None
    ]
    for old_agent in legacy_agents:
        new_agent = legacy_agent_fallback[old_agent.name]
        old_tickets = db.scalars(
            select(Ticket).where(
                Ticket.organization_id == org.id,
                Ticket.assigned_agent_id == old_agent.id,
            )
        ).all()
        for t in old_tickets:
            t.assigned_agent_id = new_agent.id
            t.department_id = new_agent.department_id
        old_assignments = db.scalars(
            select(Assignment).where(
                Assignment.organization_id == org.id,
                Assignment.agent_id == old_agent.id,
            )
        ).all()
        for asgn in old_assignments:
            asgn.agent_id = new_agent.id
        old_calls = db.scalars(
            select(CallbackCall).where(
                CallbackCall.organization_id == org.id,
                CallbackCall.agent_id == old_agent.id,
            )
        ).all()
        for c in old_calls:
            c.agent_id = new_agent.id
        old_sessions = db.scalars(
            select(AgentChatSession).where(
                AgentChatSession.organization_id == org.id,
                AgentChatSession.owner_agent_id == old_agent.id,
            )
        ).all()
        for sess in old_sessions:
            sess.owner_agent_id = new_agent.id
        db.flush()
        db.delete(old_agent)

    legacy_user_fallback = {
        "supervisor@telecom.local": "admin@telecom.local",
        "network.agent@telecom.local": "ahmed.network@telecom.local",
        "billing.agent@telecom.local": "sara.billing@telecom.local",
        "general.agent@telecom.local": "farah.care@telecom.local",
    }
    for old_email, new_email in legacy_user_fallback.items():
        old_user = db.scalar(
            select(User).where(User.organization_id == org.id, User.email == old_email)
        )
        if old_user is None:
            continue
        new_user = users_by_email[new_email]
        # Preserve CallbackCalls and ticket chats before deleting legacy user (CASCADE FKs)
        for call in db.scalars(
            select(CallbackCall).where(CallbackCall.recorded_by_user_id == old_user.id)
        ).all():
            call.recorded_by_user_id = new_user.id
        for sess in db.scalars(
            select(AgentChatSession).where(AgentChatSession.owner_user_id == old_user.id)
        ).all():
            if sess.session_type == "ticket":
                sess.owner_user_id = new_user.id
                sess.owner_agent_id = new_user.linked_agent_id
            else:
                db.delete(sess)
        db.execute(delete(AssistantNotification).where(AssistantNotification.target_user_id == old_user.id))
        db.execute(delete(UserSession).where(UserSession.user_id == old_user.id))
        db.flush()
        db.delete(old_user)

    db.flush()

    # 5. Backfill department_id, SLA windows, first_callback_at, and active load
    agent_dept_map = {a.id: a.department_id for a in employees_by_code.values()}
    all_tickets = db.scalars(select(Ticket).where(Ticket.organization_id == org.id)).all()
    open_loads: dict[str, int] = {a.id: 0 for a in employees_by_code.values()}
    for t in all_tickets:
        if t.department_id is None:
            if t.assigned_agent_id and t.assigned_agent_id in agent_dept_map:
                t.department_id = agent_dept_map[t.assigned_agent_id]
            else:
                skill = DEFAULT_SKILL_MAPPING.get(t.complaint_category or "other", "Care")
                slug = SKILL_TO_DEPARTMENT_SLUG.get(skill, "care")
                t.department_id = depts_by_slug[slug].id
        if t.sla_target_minutes is None or t.sla_due_at is None:
            start_ticket_sla(t, started_at=t.created_at)
        if t.first_callback_at is None and t.callback_attempts_count > 0:
            earliest_call = db.scalar(
                select(CallbackCall)
                .where(CallbackCall.ticket_id == t.id)
                .order_by(CallbackCall.started_at.asc())
            )
            if earliest_call is not None:
                record_first_callback_response(t, callback_at=earliest_call.started_at)
        if t.assigned_agent_id and t.status in ("ready", "in_progress", "follow_up") and t.assigned_agent_id in open_loads:
            open_loads[t.assigned_agent_id] += 1

    for emp_id, count in open_loads.items():
        emp = db.get(Agent, emp_id)
        if emp is not None:
            emp.current_load = count

    db.commit()
    return org


def ensure_verified_val_eval_run(db: Session, organization_id: str) -> bool:
    """Seed verified validation benchmark EvalRun from docs/MODEL-CARD.md if none exist."""
    existing = int(
        db.scalar(select(func.count(EvalRun.id)).where(EvalRun.organization_id == organization_id))
        or 0
    )
    if existing > 0:
        return False

    db.add(
        EvalRun(
            organization_id=organization_id,
            dataset_version="v2",
            split="val",
            model_version="UBC-NLP/MARBERTv2:single-task-lr2e5-seed99-onnx-int8",
            config={
                "base_model": "UBC-NLP/MARBERTv2",
                "seed": 99,
                "backend": "onnx-int8",
                "max_seq_len": 128,
                "source": "docs/MODEL-CARD.md",
            },
            metrics={
                "n_rows": 1003,
                "combined_macro_f1": 0.7888,
                "per_field_macro_f1": {
                    "complaint_category": 0.7847,
                    "complaint_urgency": 0.7055,
                    "customer_state": 0.7487,
                    "churn_risk": 0.9162,
                },
                "ai9_gates": {
                    "all_passed": True,
                    "checks": {
                        "complaint_category": {"actual": 0.7847, "threshold": 0.75, "passed": True},
                        "complaint_urgency": {"actual": 0.7055, "threshold": 0.70, "passed": True},
                        "customer_state": {"actual": 0.7487, "threshold": 0.70, "passed": True},
                        "churn_risk": {"actual": 0.9162, "threshold": 0.80, "passed": True},
                    },
                },
                "churn_at_risk_analysis": {
                    "true_at_risk_count": 7,
                    "validation_rows": 1003,
                },
                "fair_rerun_5seed": {
                    "per_seed": [
                        {
                            "seed": 42,
                            "complaint_category": 0.7835,
                            "complaint_urgency": 0.7305,
                            "customer_state": 0.7415,
                            "churn_risk": 0.7990,
                        },
                        {
                            "seed": 1337,
                            "complaint_category": 0.7987,
                            "complaint_urgency": 0.7212,
                            "customer_state": 0.7428,
                            "churn_risk": 0.9613,
                        },
                        {
                            "seed": 2023,
                            "complaint_category": 0.7815,
                            "complaint_urgency": 0.7133,
                            "customer_state": 0.7466,
                            "churn_risk": 0.9281,
                        },
                        {
                            "seed": 7,
                            "complaint_category": 0.7923,
                            "complaint_urgency": 0.7294,
                            "customer_state": 0.7443,
                            "churn_risk": 0.9162,
                        },
                        {
                            "seed": 99,
                            "complaint_category": 0.7914,
                            "complaint_urgency": 0.7307,
                            "customer_state": 0.7459,
                            "churn_risk": 0.9162,
                        },
                    ]
                },
                "latency_ms": {
                    "marbert_onnx_int8_cpu": {"n": 1003, "p50": 105.3, "p95": 170.8},
                    "marbert_pytorch_cpu": {"n": 1003, "p50": 229.8, "p95": 374.1},
                },
            },
            created_by="system:model-card-val-v2",
        )
    )
    db.commit()
    return True
