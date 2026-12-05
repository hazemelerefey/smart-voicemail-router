"""Tests for /api/departments and /api/employees/{id}/performance endpoints and RBAC."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from svr_platform.api.main import create_app
from svr_platform.config import Settings
from svr_platform.database import DatabaseManager
from svr_platform.models import Agent, Organization, Ticket, Voicemail
from svr_platform.services.sla import start_ticket_sla


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("svr_csrf")
    assert csrf
    return {"X-CSRF-Token": csrf}


def test_departments_overview_detail_and_employee_performance_rbac(
    test_settings: Settings,
    db_manager: DatabaseManager,
) -> None:
    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with db_manager.session_factory() as db:
        org = db.scalar(select(Organization))
        assert org is not None
        net01 = db.scalar(select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == "NET-01"))
        bil01 = db.scalar(select(Agent).where(Agent.organization_id == org.id, Agent.employee_code == "BIL-01"))
        assert net01 is not None and bil01 is not None

        def _make_vm(tag: str) -> Voicemail:
            vm = Voicemail(
                organization_id=org.id,
                file_name=f"{tag}.wav",
                file_path=f"/tmp/{tag}.wav",
                format="wav",
                size_bytes=512,
                duration_seconds=2.0,
                idempotency_key=f"dept-api-{tag}",
                content_sha256=(tag.encode().hex() * 16)[:64].ljust(64, "0"),
                encrypted=False,
                created_by="test",
            )
            db.add(vm)
            db.flush()
            return vm

        t1 = Ticket(
            voicemail_id=_make_vm("d1").id,
            organization_id=org.id,
            department_id=net01.department_id,
            assigned_agent_id=net01.id,
            status="resolved",
            complaint_category="network_and_connectivity",
            complaint_urgency="high",
            priority_score=5,
            queue_priority="high",
            callback_attempts_count=1,
            response_time_seconds=180,
            sla_delay_seconds=0,
            resolved_at=now,
            created_at=max(day_start, now - timedelta(minutes=8)),
        )
        start_ticket_sla(t1, started_at=now - timedelta(minutes=8))
        t1.first_callback_at = now - timedelta(minutes=5)

        t2 = Ticket(
            voicemail_id=_make_vm("d2").id,
            organization_id=org.id,
            department_id=net01.department_id,
            assigned_agent_id=net01.id,
            status="ready",
            complaint_category="sim_services",
            complaint_urgency="high",
            priority_score=6,
            queue_priority="urgent",
            created_at=max(day_start, now - timedelta(minutes=30)),
        )
        start_ticket_sla(t2, started_at=now - timedelta(minutes=30))
        db.add_all([t1, t2])
        db.commit()
        net01_id = net01.id
        bil01_id = bil01.id

    app = create_app(settings=test_settings, db_manager=db_manager)
    pw = test_settings.svr_bootstrap_password

    with TestClient(app) as client:
        # 1. Admin sees all 4 departments and 20 employees
        _login(client, "admin@telecom.local", pw)
        org_res = client.get("/api/departments")
        assert org_res.status_code == 200, org_res.text
        org_data = org_res.json()
        assert org_data["scope"] == "organization"
        assert org_data["department_count"] == 4
        assert org_data["employee_count"] == 20
        assert org_data["total_assigned_today"] == 2
        assert org_data["total_resolved_today"] == 1
        assert org_data["total_overdue_open"] == 1
        for dept_row in org_data["departments"]:
            assert 0 <= dept_row["performance_score"] <= 100
            assert dept_row["supervisor_name"]
        assert client.get("/api/departments/network").status_code == 200
        assert client.get("/api/departments/billing").status_code == 200
        assert client.get("/api/departments/nonexistent").status_code == 404

        # Admin views NET-01 employee performance
        perf_admin = client.get(f"/api/employees/{net01_id}/performance")
        assert perf_admin.status_code == 200, perf_admin.text
        p = perf_admin.json()
        assert p["employee_code"] == "NET-01"
        assert p["department_slug"] == "network"
        assert p["assigned_today"] == 2
        assert p["resolved_today"] == 1
        assert p["open_unresolved"] == 1
        assert p["overdue_tickets_count"] == 1
        assert p["delay_rate"] == 0.5
        assert p["sla_compliance_rate"] == 0.5
        assert p["performance_score"] is not None
        assert len(p["ticket_sla_breakdown"]) == 1

        # 2. Network Supervisor scoped strictly to network (403 on billing & billing employee)
        _login(client, "network.supervisor@telecom.local", pw)
        sup_depts = client.get("/api/departments")
        assert sup_depts.status_code == 200
        sup_data = sup_depts.json()
        assert sup_data["scope"] == "department"
        assert sup_data["department_count"] == 1
        assert sup_data["departments"][0]["slug"] == "network"
        assert client.get("/api/departments/network").status_code == 200
        assert client.get("/api/departments/billing").status_code == 403
        assert client.get(f"/api/employees/{net01_id}/performance").status_code == 200
        assert client.get(f"/api/employees/{bil01_id}/performance").status_code == 403

        # 3. Employee may view ONLY own scorecard (403 on /api/departments and on other employees)
        _login(client, "ahmed.network@telecom.local", pw)
        assert client.get("/api/departments").status_code == 403
        assert client.get("/api/departments/network").status_code == 403
        assert client.get(f"/api/employees/{net01_id}/performance").status_code == 200
        assert client.get(f"/api/employees/{bil01_id}/performance").status_code == 403
