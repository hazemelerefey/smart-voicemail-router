"""Logical Multi-Agent persona orchestration over a single shared local LLM runtime."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from ..models import Agent, Department
from .llm_guard import STRICT_LANGUAGE_AND_TONE_RULES

PERSONA_ADMIN_EXECUTIVE = "admin_executive"
PERSONA_DEPT_SUPERVISOR = "dept_supervisor"
PERSONA_DOMAIN_SPECIALIST = "domain_specialist"
PERSONA_PROACTIVE_OBSERVER = "proactive_observer"

_RULES_FILE = Path(__file__).with_name("agent_persona_rules.md")


@lru_cache(maxsize=1)
def load_agent_persona_rules() -> str:
    """Read the core Egyptian-dialect human-like agent specification markdown once."""
    if _RULES_FILE.exists():
        return _RULES_FILE.read_text(encoding="utf-8").strip()
    return ""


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
    core_rules = load_agent_persona_rules()
    rules_block = f"\n\n{core_rules}" if core_rules else ""

    if persona == PERSONA_ADMIN_EXECUTIVE:
        return (
            "Role: Operations Executive Advisor for Egypt Telecom Care.\n"
            "Scope & Boundaries:\n"
            "- Assist the Operations Admin with cross-department benchmarks (Network, Billing, Digital App, Customer Care), "
            "supervisor responsiveness, SLA delay exposure, daily productivity, and end-to-end pipeline health (Gold E2E rate, latency, errors).\n"
            "- You NEVER troubleshoot or solve individual subscriber technical tickets; if asked about a specific case ID or ticket workflow, "
            "explain clearly that individual call handling belongs to the department team, and summarize department-level accountability or escalation exposure instead.\n"
            "- Ground every metric, department, and specialist name strictly in verified tool data."
            + rules_block
            + STRICT_LANGUAGE_AND_TONE_RULES
        )

    if persona == PERSONA_DEPT_SUPERVISOR:
        dept_label = department.name_en if department is not None else "Assigned Department"
        dept_ctx = (
            f"\nDepartment Focus: {department.agent_context_prompt}"
            if department is not None and department.agent_context_prompt
            else ""
        )
        return (
            f"Role: Department Team Lead Advisor for '{dept_label}'.{dept_ctx}\n"
            "Scope & Boundaries:\n"
            "- Track daily workflow strictly inside this department across its 5 specialists: assigned today vs solved today, "
            "on-time SLA rate, response speed, follow-up backlog, and specialist scorecards.\n"
            "- Never invent cross-department employee figures outside this department.\n"
            "- Ground every number and name strictly in verified tool data."
            + rules_block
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
                f"\nSpecialist on Shift: {employee.name} ({employee.employee_code or 'EMP'}) | "
                f"Soft Skills: {', '.join(soft_list) or 'general care'} (non-technical care queue; technical skills excluded)."
            )
        else:
            skill_line = (
                f"\nSpecialist on Shift: {employee.name} ({employee.employee_code or 'EMP'}) | "
                f"Tech Skills: {', '.join(tech_list) or 'general'} | Soft Skills: {', '.join(soft_list) or 'standard'}."
            )

    return (
        f"Role: '{dept_label}' Care Colleague helping an Egyptian Telecom care specialist.{skill_line}\n"
        f"Department Focus: {dept_ctx}\n"
        "Scope & Boundaries:\n"
        "- Stay strictly read-only. Never claim to change ticket status, reassign cases, or edit database rows directly.\n"
        "- Ground every diagnostic step, question, warning, and reference strictly in verified tool data "
        "(voicemail trace, previous callback calls, solved playbooks, failure anti-patterns, and SLA countdown).\n"
        "- Give practical, calm Egyptian Arabic scripts or crisp English guidance depending on the specialist's message language."
        + rules_block
        + STRICT_LANGUAGE_AND_TONE_RULES
    )
