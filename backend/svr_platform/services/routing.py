"""Deterministic telecom agent routing engine and capacity lifecycle (FR10, FR11, FR20, 10.5)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Agent, Assignment, Department, SkillMapping, Ticket
from ..taxonomy import DEFAULT_SKILL_MAPPING, NON_TECHNICAL_CATEGORIES, SKILL_TO_DEPARTMENT_SLUG
from .sla import start_ticket_sla


@dataclass(frozen=True)
class RouteDecision:
    assigned_agent_id: str | None
    assigned_agent_name: str | None
    required_skill: str | None
    route_reason: str
    needs_human_review: bool
    review_reason: str | None = None
    department_id: str | None = None
    matched_soft_skills: tuple[str, ...] = ()


def _resolve_department(
    db: Session,
    organization_id: str,
    required_skill: str | None,
    complaint_category: str | None,
) -> Department | None:
    slug: str | None = None
    if required_skill and required_skill in SKILL_TO_DEPARTMENT_SLUG:
        slug = SKILL_TO_DEPARTMENT_SLUG[required_skill]
    elif complaint_category:
        default_skill = DEFAULT_SKILL_MAPPING.get(complaint_category)
        if default_skill:
            slug = SKILL_TO_DEPARTMENT_SLUG.get(default_skill)
    if not slug:
        return None
    return db.scalar(
        select(Department).where(
            Department.organization_id == organization_id,
            Department.slug == slug,
        )
    )


def _required_soft_skills(customer_state: str | None, churn_risk: str | None) -> list[str]:
    required: list[str] = []
    if customer_state == "mad":
        required.extend(["angry_customer_handling", "de_escalation"])
    elif customer_state == "frustrated":
        required.extend(["de_escalation", "angry_customer_handling"])
    if churn_risk == "at_risk":
        required.append("churn_retention")
    return list(dict.fromkeys(required))


def resolve_required_skill(db: Session, organization_id: str, complaint_category: str | None) -> str | None:
    if not complaint_category:
        return None
    mapping = db.scalar(
        select(SkillMapping).where(
            SkillMapping.organization_id == organization_id,
            SkillMapping.category == complaint_category,
        )
    )
    if mapping is not None:
        return mapping.skill_name
    return DEFAULT_SKILL_MAPPING.get(complaint_category)


def recommend_route(
    db: Session,
    *,
    organization_id: str,
    complaint_category: str | None,
    customer_state: str | None = None,
    churn_risk: str | None = None,
    auto_routing_enabled: bool = True,
    human_review_blocker: str | None = None,
) -> RouteDecision:
    """Select the highest-scoring eligible employee by technical + soft-skill fit.

    - Non-technical categories (`NON_TECHNICAL_CATEGORIES` or departments with `is_technical=False`)
      exclude `tech_skills` from matching and scoring completely, routing purely on department & soft skills.
    - Mad/frustrated callers and at-risk callers prioritize employees with matching soft skills
      (`angry_customer_handling`, `de_escalation`, `churn_retention`).
    """
    required_skill = resolve_required_skill(db, organization_id, complaint_category)
    dept = _resolve_department(db, organization_id, required_skill, complaint_category)
    dept_id = dept.id if dept is not None else None

    if not auto_routing_enabled:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=required_skill,
            route_reason=(
                "UNASSIGNED: automatic routing kill switch is active. "
                "Ticket routed to the Human Review Queue for manual supervisor assignment."
            ),
            needs_human_review=True,
            review_reason="kill_switch_active",
            department_id=dept_id,
        )

    if human_review_blocker is not None:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=required_skill,
            route_reason=(
                f"UNASSIGNED: ticket flagged for Human Review ({human_review_blocker}) "
                "before automatic agent routing."
            ),
            needs_human_review=True,
            review_reason=human_review_blocker,
            department_id=dept_id,
        )

    if not complaint_category:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=None,
            route_reason=(
                "UNASSIGNED: complaint_category is missing, so no telecom skill can be matched. "
                "Entered the Human Routing Queue."
            ),
            needs_human_review=True,
            review_reason="missing_label",
            department_id=None,
        )

    if not required_skill:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=None,
            route_reason=(
                f"UNASSIGNED: complaint category '{complaint_category}' has no approved skill mapping. "
                "Entered the Human Routing Queue."
            ),
            needs_human_review=True,
            review_reason="no_eligible_agent",
            department_id=None,
        )

    agents = db.scalars(
        select(Agent)
        .where(Agent.organization_id == organization_id, Agent.active.is_(True))
        .order_by(Agent.seed_order.asc(), Agent.created_at.asc())
    ).all()

    is_technical = (complaint_category not in NON_TECHNICAL_CATEGORIES) and (
        dept.is_technical if dept is not None else True
    )

    skill_matched: list[Agent] = []
    for a in agents:
        a_skills = list(a.skills or [])
        a_tech = list(a.tech_skills or [])
        if dept_id is not None and a.department_id == dept_id:
            if not is_technical:
                skill_matched.append(a)
                continue
            if (
                required_skill in a_tech
                or required_skill in a_skills
                or complaint_category in a_tech
                or complaint_category in a_skills
            ):
                skill_matched.append(a)
                continue
        if a.department_id is None:
            if required_skill in a_skills or complaint_category in a_skills:
                skill_matched.append(a)

    if not skill_matched:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=required_skill,
            route_reason=(
                f"UNASSIGNED: no active telecom care agent holds skill '{required_skill}' "
                f"for category '{complaint_category}'. Entered the Human Routing Queue."
            ),
            needs_human_review=True,
            review_reason="no_eligible_agent",
            department_id=dept_id,
        )

    available_agents = [a for a in skill_matched if a.available]
    if not available_agents:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=required_skill,
            route_reason=(
                f"UNASSIGNED: {len(skill_matched)} agent(s) hold skill '{required_skill}' "
                f"for '{complaint_category}', but none are currently available. "
                "Entered the Human Routing Queue."
            ),
            needs_human_review=True,
            review_reason="no_eligible_agent",
            department_id=dept_id,
        )

    eligible = [a for a in available_agents if a.current_load < a.capacity]
    if not eligible:
        return RouteDecision(
            assigned_agent_id=None,
            assigned_agent_name=None,
            required_skill=required_skill,
            route_reason=(
                f"UNASSIGNED: {len(available_agents)} available agent(s) hold skill '{required_skill}' "
                f"for '{complaint_category}', but all are at full concurrent ticket capacity. "
                "Entered the Human Routing Queue."
            ),
            needs_human_review=True,
            review_reason="no_eligible_agent",
            department_id=dept_id,
        )

    soft_targets = _required_soft_skills(customer_state, churn_risk)

    def _score_key(agent: Agent) -> tuple[int, int, int, int, object]:
        a_soft = set(agent.soft_skills or [])
        a_tech = set(agent.tech_skills or [])
        a_skills = set(agent.skills or [])
        soft_hits = sum(1 for s in soft_targets if s in a_soft)
        soft_score = soft_hits * 20
        if is_technical:
            cat_exact = 1 if (complaint_category in a_tech or complaint_category in a_skills) else 0
            dept_match = 1 if (required_skill in a_tech or required_skill in a_skills) else 0
            tech_score = cat_exact * 10 + dept_match * 5
        else:
            tech_score = 0
        return (-soft_score, -tech_score, agent.current_load, agent.seed_order, agent.created_at)

    eligible.sort(key=_score_key)
    chosen = eligible[0]
    matched_soft = tuple(s for s in soft_targets if s in (chosen.soft_skills or []))
    next_load = chosen.current_load + 1
    soft_note = (
        f", matched soft skills {', '.join(matched_soft)}"
        if matched_soft
        else ""
    )
    tech_note = "soft-skill priority (non-technical excluded)" if not is_technical else f"skill '{required_skill}'"
    reason = (
        f"Assigned to {chosen.name}: matched {tech_note} for "
        f"'{complaint_category}'{soft_note}, concurrent load {next_load}/{chosen.capacity}."
    )
    return RouteDecision(
        assigned_agent_id=chosen.id,
        assigned_agent_name=chosen.name,
        required_skill=required_skill,
        route_reason=reason,
        needs_human_review=False,
        review_reason=None,
        department_id=chosen.department_id or dept_id,
        matched_soft_skills=matched_soft,
    )


def release_active_assignment(db: Session, ticket: Ticket, *, final_status: str = "released") -> None:
    """Release an active assignment on a ticket and decrement the previous agent's concurrent load."""
    active_assignments = db.scalars(
        select(Assignment).where(
            Assignment.ticket_id == ticket.id,
            Assignment.status == "active",
        )
    ).all()
    for asgn in active_assignments:
        asgn.status = final_status
        prev_agent = db.get(Agent, asgn.agent_id)
        if prev_agent is not None and prev_agent.current_load > 0:
            prev_agent.current_load -= 1


def assign_ticket_to_agent(
    db: Session,
    ticket: Ticket,
    agent_id: str,
    *,
    assigned_by: str,
    route_reason: str,
) -> Agent:
    """Assign ticket to target agent enforcing organization isolation, active status, and capacity."""
    agent = db.get(Agent, agent_id)
    if agent is None or agent.organization_id != ticket.organization_id:
        raise ValueError("Target agent not found in organization.")
    if not agent.active:
        raise ValueError(f"Agent '{agent.name}' is deactivated and cannot receive tickets.")

    # No-op capacity change if already assigned to the same agent with an active assignment
    if ticket.assigned_agent_id == agent.id:
        existing = db.scalar(
            select(Assignment).where(
                Assignment.ticket_id == ticket.id,
                Assignment.agent_id == agent.id,
                Assignment.status == "active",
            )
        )
        if existing is not None:
            existing.route_reason = route_reason
            ticket.route_reason = route_reason
            if agent.department_id and ticket.department_id is None:
                ticket.department_id = agent.department_id
            start_ticket_sla(ticket)
            return agent

    if agent.current_load >= agent.capacity:
        raise ValueError(
            f"Agent '{agent.name}' is at maximum concurrent capacity ({agent.current_load}/{agent.capacity})."
        )

    release_active_assignment(db, ticket, final_status="released")
    agent.current_load += 1
    ticket.assigned_agent_id = agent.id
    if agent.department_id is not None:
        ticket.department_id = agent.department_id
    ticket.route_reason = route_reason
    start_ticket_sla(ticket)
    db.add(
        Assignment(
            organization_id=ticket.organization_id,
            ticket_id=ticket.id,
            agent_id=agent.id,
            assigned_by=assigned_by,
            route_reason=route_reason,
            status="active",
        )
    )
    return agent
