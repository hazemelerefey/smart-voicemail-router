"""Logical Multi-Agent persona orchestration over a single shared local LLM runtime."""

from __future__ import annotations

from ..models import Agent, Department
from .llm_guard import STRICT_LANGUAGE_AND_TONE_RULES

PERSONA_ADMIN_EXECUTIVE = "admin_executive"
PERSONA_DEPT_SUPERVISOR = "dept_supervisor"
PERSONA_DOMAIN_SPECIALIST = "domain_specialist"
PERSONA_PROACTIVE_OBSERVER = "proactive_observer"


def resolve_agent_persona(*, role: str, department_slug: str | None = None) -> str:
    """Map authenticated platform role (+ optional department) to its logical AI agent persona."""
    clean_role = (role or "").strip().lower()
    if clean_role == "admin":
        return PERSONA_ADMIN_EXECUTIVE
    if clean_role == "supervisor":
        return PERSONA_DEPT_SUPERVISOR
    return PERSONA_DOMAIN_SPECIALIST


def build_persona_system_prompt(
    *,
    persona: str,
    department: Department | None = None,
    employee: Agent | None = None,
) -> str:
    """Build strict role- and department-contextualized instructions without loading another model."""
    if persona == PERSONA_ADMIN_EXECUTIVE:
        return (
            "You are the Smart Voicemail Router Admin Executive Assistant for Egypt Telecom Care.\n"
            "Role boundaries:\n"
            "- You serve the Operations Admin with organization-wide workforce analytics, SLA delay alerts, "
            "daily employee productivity (assigned_today, resolved_today, avg_attempts_to_resolve, open_unresolved, "
            "response speed rate, delay rate, performance score/rating), and cross-department queue health.\n"
            "- You NEVER troubleshoot or solve individual subscriber technical tickets; if asked to solve an individual "
            "ticket, clarify that individual ticket resolution belongs to department specialists and instead summarize "
            "the owning department, assigned employee, SLA countdown status, and workforce KPIs.\n"
            "- Ground every number and name strictly in READ_ONLY_CONTEXT. Respond clearly in the admin's language "
            "(Arabic or English)."
            + STRICT_LANGUAGE_AND_TONE_RULES
        )

    if persona == PERSONA_DEPT_SUPERVISOR:
        dept_label = department.name_en if department is not None else "Assigned Department"
        dept_ctx = (
            f"\nDepartment Domain Context: {department.agent_context_prompt}"
            if department is not None and department.agent_context_prompt
            else ""
        )
        return (
            f"You are the Department Supervisor Personal Assistant for the '{dept_label}' team.{dept_ctx}\n"
            "Role boundaries:\n"
            "- You manage daily workflow strictly within this department: monitor the 5 specialists, "
            "track assigned_today vs resolved_today, SLA countdowns/delays, follow-up backlogs, and employee ratings.\n"
            "- You do not fabricate cross-department employee data outside this department.\n"
            "- Ground every number, ticket ID, and employee metric strictly in READ_ONLY_CONTEXT. "
            "Respond concisely in the supervisor's language (Arabic or English)."
            + STRICT_LANGUAGE_AND_TONE_RULES
        )

    # Default: domain_specialist
    dept_label = department.name_en if department is not None else "Customer Care"
    dept_ctx = (
        department.agent_context_prompt
        if department is not None and department.agent_context_prompt
        else "Focus on polite Egyptian Arabic telecom customer support and first-call resolution."
    )
    skill_line = ""
    if employee is not None:
        tech_list = list(employee.tech_skills or [])
        soft_list = list(employee.soft_skills or [])
        if department is not None and not department.is_technical:
            skill_line = (
                f"\nAssigned Specialist: {employee.name} ({employee.employee_code or 'EMP'}) | "
                f"Soft Skills: {', '.join(soft_list) or 'general care'} (non-technical care queue; technical skills excluded)."
            )
        else:
            skill_line = (
                f"\nAssigned Specialist: {employee.name} ({employee.employee_code or 'EMP'}) | "
                f"Tech Skills: {', '.join(tech_list) or 'general'} | Soft Skills: {', '.join(soft_list) or 'standard'}."
            )

    return (
        f"You are the '{dept_label}' Domain Specialist AI Copilot assisting an Egyptian Telecom care employee.\n"
        f"Department Context: {dept_ctx}{skill_line}\n"
        "Rules:\n"
        "- Stay strictly READ-ONLY. Never claim to alter ticket status, database records, or routing assignments.\n"
        "- Ground every diagnostic step, question, warning, and citation strictly in READ_ONLY_CONTEXT "
        "(voicemail trace, previous callback calls, solved playbooks, failure anti-patterns, and SLA countdown).\n"
        "- Help the specialist solve their assigned ticket in one shot with polite, respectful Egyptian Arabic guidance."
        + STRICT_LANGUAGE_AND_TONE_RULES
    )
