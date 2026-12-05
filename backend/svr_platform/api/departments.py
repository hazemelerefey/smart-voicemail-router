"""Department overview and employee performance rating API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_current_auth, get_db_from_app, require_roles
from ..models import Agent, Department
from ..services.workforce_metrics import (
    compute_department_summary,
    compute_employee_performance,
    compute_organization_workforce_overview,
)
from ..taxonomy import UserRole
from .schemas import (
    DepartmentSummaryResponse,
    EmployeePerformanceResponse,
    WorkforceOverviewResponse,
)


def create_departments_router() -> APIRouter:
    """Create departments & employee performance KPI router."""
    router = APIRouter()

    @router.get(
        "/api/departments",
        response_model=WorkforceOverviewResponse,
        tags=["Departments"],
    )
    def list_departments(
        ctx: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
        db: Session = Depends(get_db_from_app),
    ) -> WorkforceOverviewResponse:
        dept_scope = ctx.user.department_id if ctx.role == UserRole.SUPERVISOR else None
        overview = compute_organization_workforce_overview(
            db,
            organization_id=ctx.organization_id,
            department_id=dept_scope,
        )
        overview.pop("employees", None)
        return WorkforceOverviewResponse.model_validate(overview)

    @router.get(
        "/api/departments/{slug_or_id}",
        response_model=DepartmentSummaryResponse,
        tags=["Departments"],
    )
    def get_department_detail(
        slug_or_id: str,
        ctx: AuthContext = Depends(require_roles(UserRole.ADMIN, UserRole.SUPERVISOR)),
        db: Session = Depends(get_db_from_app),
    ) -> DepartmentSummaryResponse:
        dept = db.scalar(
            select(Department).where(
                Department.organization_id == ctx.organization_id,
                or_(Department.slug == slug_or_id, Department.id == slug_or_id),
            )
        )
        if dept is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Department not found.",
            )
        if ctx.role == UserRole.SUPERVISOR and ctx.user.department_id is not None:
            if dept.id != ctx.user.department_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Department supervisors may only view their own department.",
                )
        summary = compute_department_summary(
            db,
            organization_id=ctx.organization_id,
            department=dept,
        )
        return DepartmentSummaryResponse.model_validate(summary)

    @router.get(
        "/api/employees/{agent_id}/performance",
        response_model=EmployeePerformanceResponse,
        tags=["Departments"],
    )
    def get_employee_performance(
        agent_id: str,
        ctx: AuthContext = Depends(get_current_auth),
        db: Session = Depends(get_db_from_app),
    ) -> EmployeePerformanceResponse:
        agent = db.get(Agent, agent_id)
        if agent is None or agent.organization_id != ctx.organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found.",
            )
        if ctx.role == UserRole.AGENT:
            if not ctx.user.linked_agent_id or agent.id != ctx.user.linked_agent_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees may only view their own performance scorecard.",
                )
        elif ctx.role == UserRole.SUPERVISOR and ctx.user.department_id is not None:
            if agent.department_id != ctx.user.department_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Department supervisors may only view employees within their own department.",
                )

        dept = db.get(Department, agent.department_id) if agent.department_id else None
        perf = compute_employee_performance(
            db,
            organization_id=ctx.organization_id,
            agent=agent,
        )
        if dept is not None:
            perf["department_slug"] = dept.slug
            perf["department_name_en"] = dept.name_en
            perf["department_name_ar"] = dept.name_ar
        return EmployeePerformanceResponse.model_validate(perf)

    return router
