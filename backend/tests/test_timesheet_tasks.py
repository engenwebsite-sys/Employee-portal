from datetime import date
from io import BytesIO

import openpyxl
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Employee, Project, User
from tests.conftest import auth, login, make_user


def test_daily_timesheet_preserves_existing_tasks_and_exports_each_task(client):
    email = "timesheet-tasks@nemilink.com"
    make_user(email, "employee")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        db.add(Employee(
            user_id=user.id, employee_code="TASK-01", name="Timesheet Tasks",
            joining_date=date(2026, 1, 1), probation_end_date=date(2026, 3, 1),
        ))
        db.add_all([
            Project(name="Task test project A", division="Nemilink"),
            Project(name="Task test project B", division="Nemilink"),
            Project(name="Task test restricted", division="Maarga"),
        ])
        db.commit()

    headers = auth(login(client, email).json())
    api = "/api/v1/timesheets"
    day = {"work_date": "2026-11-17", "login_time": "09:15", "logout_time": "17:30"}
    legacy = client.post(api, headers=headers, json={
        **day, "project": "Task test project A", "task_description": "Existing task",
    })
    assert legacy.status_code == 201
    existing = legacy.json()
    assert existing["work_location"] is None
    tasks = existing["tasks"] + [{
        "project": "Task test project B", "task_description": "Second project",
        "status": "Completed", "duration_minutes": 90,
    }]
    update = {**day, "entry_id": existing["id"], "expected_updated_at": existing["updated_at"], "tasks": tasks}
    assert client.post(api, headers=headers, json={**day, "tasks": tasks}).status_code == 409
    restricted = {**tasks[1], "project": "Task test restricted"}
    assert client.post(api, headers=headers, json={**update, "tasks": [tasks[0], restricted]}).status_code == 422
    assert client.post(api, headers=headers, json={**update, "work_location": "Unknown"}).status_code == 422
    saved = client.post(api, headers=headers, json={**update, "work_location": "Work From Home"})
    assert saved.status_code == 201
    assert saved.json()["tasks"] == tasks
    assert saved.json()["work_location"] == "Work From Home"
    current = {**update, "expected_updated_at": saved.json()["updated_at"]}
    omitted = client.post(api, headers=headers, json=current)
    assert omitted.json()["work_location"] == "Work From Home"
    assert client.post(api, headers=headers, json=update).status_code == 409
    assert client.post(api, headers=headers, json=day).status_code == 409
    rows = client.get(f"{api}/my?month=2026-11", headers=headers).json()
    assert len(rows) == 1
    assert rows[0]["id"] == existing["id"]
    assert rows[0]["tasks"] == tasks
    assert rows[0]["work_location"] == "Work From Home"

    exported = client.get(f"{api}/export-excel?month=2026-11", headers=headers)
    assert exported.status_code == 200
    workbook = openpyxl.load_workbook(BytesIO(exported.content))
    assert workbook.worksheets[0]["J1"].value == "Work Location"
    assert workbook.worksheets[0]["J18"].value == "Work From Home"
    sheet = workbook["Task Details"]
    assert sheet["C2"].value == "Existing task"
    assert sheet["C3"].value == "Second project"
    assert sheet["E3"].value == 90

    for location in ("Work From Office", "Other", None):
        current = {**update, "expected_updated_at": omitted.json()["updated_at"], "work_location": location}
        omitted = client.post(api, headers=headers, json=current)
        assert omitted.status_code == 201, omitted.text
        assert omitted.json()["work_location"] == location
