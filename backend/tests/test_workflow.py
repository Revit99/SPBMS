from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select


def test_option_a(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'workflow.db'}")
    monkeypatch.setenv("SECRET_KEY", "workflow-test-secret-at-least-32-chars")
    monkeypatch.setenv("DEMO_PASSWORD", "test-password-only")

    from app.database import Base, SessionLocal, engine
    from app.main import app
    from app.models import User
    from app.seed import seed

    Base.metadata.create_all(engine)
    seed()
    seed()
    client = TestClient(app)

    def sign_in(role):
        response = client.post("/api/login", json={
            "email": f"{role}@spbms.example", "password": "test-password-only",
        })
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['token']}"}

    head = sign_in("head")
    pc = sign_in("pc")
    member = sign_in("member")
    outsider = sign_in("reviewer")
    projects = client.get("/api/projects", headers=head).json()
    assert len(projects) == 1
    path = f"/api/projects/{projects[0]['id']}"
    with SessionLocal() as db:
        ids = {user.email.split("@")[0]: user.id for user in db.scalars(select(User))}
    assert client.get(path, headers=member).status_code == 403
    budget = {"pc_id": ids["pc"], "hours": 110}
    assert client.post(path + "/proposal", headers=pc, json={"hours": 100}).status_code == 409
    assert client.put(path + "/planning-budget", headers=pc, json=budget).status_code == 403
    assert client.put(path + "/planning-budget", headers=head, json={**budget, "hours": 121}).status_code == 409
    assert client.put(path + "/planning-budget", headers=head, json=budget).status_code == 200
    assert client.post(path + "/proposal", headers=pc, json={"hours": 111}).status_code == 409
    assert client.post(path + "/proposal", headers=pc, json={"hours": 100}).status_code == 200
    assert client.post(path + "/approval", headers=pc, json={"hours": 100}).status_code == 403
    assert client.post(path + "/approval", headers=head, json={"hours": 99}).status_code == 409
    assert client.post(path + "/approval", headers=head, json={"hours": 100}).status_code == 200
    team = {"pc_id": ids["pc"], "member_ids": [ids["member"]]}
    assert client.put(path + "/team", headers=head, json=team).status_code == 200

    assert client.post(path + "/buildings", headers=pc, json={"name": "Too much", "hours": 101}).status_code == 409
    building = client.post(path + "/buildings", headers=pc, json={"name": "Tower A", "hours": 80})
    assert building.status_code == 201
    floors = path + f"/buildings/{building.json()['id']}/floors"
    assert client.post(floors, headers=pc, json={"name": "Over budget", "hours": 81}).status_code == 409
    floor = client.post(floors, headers=pc, json={"name": "Level 01", "hours": 40})
    assert floor.status_code == 201

    today = date.today().isoformat()
    activity = {
        "floor_id": floor.json()["id"], "user_id": ids["reviewer"], "name": "Model review",
        "starts": today, "ends": today, "trade": "MEP", "sub_trade": "Electrical",
        "work_type": "Design validation", "hours": 20,
    }
    assert client.post(path + "/activities", headers=pc, json=activity).status_code == 409
    activity["user_id"] = ids["member"]
    assert client.post(path + "/activities", headers=pc, json={**activity, "hours": 41}).status_code == 409
    assigned = client.post(path + "/activities", headers=pc, json=activity)
    assert assigned.status_code == 201
    logs = path + f"/activities/{assigned.json()['id']}/logs"
    entry = {"work_date": today, "hours": "3.50", "completion": 25}
    assert client.post(logs, headers=outsider, json=entry).status_code == 403
    assert client.post(logs, headers=member, json=entry).status_code == 201

    for account in (head, pc, member):
        result = client.get(path, headers=account).json()
        assert result["assigned_hours"] == 20
        assert result["logged_hours"] == 3.5
        assert result["activities"][0]["completion"] == 25
        assert len(result["entries"]) == 1

    management = sign_in("management")
    assert client.get("/api/reports", headers=head, params={"month": today}).status_code == 200
    assert client.get("/api/reports", headers=member, params={"month": today}).status_code == 403
    assert client.get("/api/reports/efficiency", headers=member).json()["daily"][-1]["logged"] == 3.5

    requests = path + "/requests"

    def submit(kind, **fields):
        response = client.post(requests, headers=pc, json={"kind": kind, "reason": "Test justification", **fields})
        assert response.status_code == 201, response.text
        return requests + f"/{response.json()['id']}"

    def approve_request(request_path, **fields):
        return client.post(request_path + "/decision", headers=head, json={"approve": True, **fields})

    assert client.post(logs, headers=member, json={**entry, "hours": "141"}).status_code == 409
    assert client.post(logs, headers=member, json={**entry, "hours": "140.50", "sheets": 3}).status_code == 201
    assert client.post(logs, headers=member, json=entry).status_code == 409
    additional = submit("additional_hours", hours=10)
    assert client.post(additional + "/decision", headers=pc, json={"approve": True}).status_code == 403
    assert approve_request(additional).status_code == 200
    assert client.post(logs, headers=member, json=entry).status_code == 201

    change = submit("change_order", hours=20, currency="AED", hourly_rate=24, po_number="PO-21")
    attachment = client.post(change + "/documents/supporting", headers=pc, files={"file": ("scope.txt", b"Revised scope")})
    assert attachment.status_code == 201
    assert client.get(change + f"/documents/{attachment.json()['id']}", headers=head).content == b"Revised scope"
    assert approve_request(change).status_code == 200
    assert client.get(path, headers=head).json()["project"]["contract_hours"] == 140
    assert client.get(path, headers=head).json()["project"]["approved_hours"] == 120

    revised_end = (date.today() + timedelta(days=100)).isoformat()
    schedule = submit("reestimate", end_date=revised_end)
    assert approve_request(schedule).status_code == 200
    assert client.get(path, headers=head).json()["project"]["ends"] == revised_end

    non_billable = client.post("/api/non-billable", headers=member, json={
        "work_date": today, "hours": 2, "category": "infrastructure", "reason": "Network downtime",
    })
    assert non_billable.status_code == 201
    decision = f"/api/non-billable/{non_billable.json()['id']}/decision"
    assert client.post(decision, headers=pc, json={"approve": True}).status_code == 403
    assert client.post(decision, headers=head, json={"approve": True}).status_code == 200

    invoice = "/api/reports/invoice"
    assert client.get(invoice, headers=pc, params={"month": today}).status_code == 403
    salary = f"/api/salaries/{ids['member']}"
    assert client.put(salary, headers=management, json={"month": today, "amount": 6000}).status_code == 403
    assert client.put(salary, headers=head, json={"month": today, "amount": 6000}).status_code == 200
    assert client.get(invoice, headers=management, params={"month": today}).json()["invoices"][0]["total"] == 6000

    closure = submit("closure")
    assert approve_request(closure, feedback_confirmed=True).status_code == 409
    for kind in ("closure_document", "project_details"):
        response = client.post(closure + f"/documents/{kind}", headers=head, files={"file": (kind + ".txt", b"Final record")})
        assert response.status_code == 201
    assert approve_request(closure).status_code == 409
    assert approve_request(closure, feedback_confirmed=True).status_code == 200
    assert client.get(path, headers=head).json()["project"]["status"] == "Completed"
    assert client.post(logs, headers=member, json=entry).status_code == 409

    new_project = {"name": "East Campus", "contract_hours": 80, "starts": today, "ends": revised_end}
    assert client.post("/api/projects", headers=pc, json=new_project).status_code == 403
    published = client.post("/api/projects", headers=head, json=new_project)
    assert published.status_code == 201
    new_path = f"/api/projects/{published.json()['id']}"
    assert client.get(new_path, headers=pc).status_code == 403
    assert client.put(new_path + "/planning-budget", headers=head, json={**budget, "hours": 60}).status_code == 200
    assert client.get(new_path, headers=pc).json()["project"]["planning_budget"] == 60
