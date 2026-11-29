from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from .models import Activity, Member, MonthlySalary, NonBillableEntry, Project, TimeEntry, User
from .project_access import commit_changes, record, reject_request
from .project_workflows import Decision, project_status
from .schemas import Hours
from .security import CurrentUser, DB

router = APIRouter(prefix="/api")


class NonBillableInput(BaseModel):
    work_date: date
    hours: Hours
    category: Literal["unassigned", "infrastructure", "unavoidable"]
    reason: str = Field(min_length=1, max_length=500)


class SalaryInput(BaseModel):
    month: date
    amount: Hours


def managed_projects(db: DB, user: User) -> list[Project]:
    query = select(Project).order_by(Project.name)
    if user.role == "head":
        query = query.where(Project.head_id == user.id)
    elif user.role == "pc":
        query = query.where(Project.pc_id == user.id)
    elif user.role != "management":
        reject_request("This report requires project management access", 403)
    return list(db.scalars(query))


def month_bounds(month: date) -> tuple[date, date]:
    start = month.replace(day=1)
    return start, (start + timedelta(days=32)).replace(day=1)


def percentage(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    return round(numerator * 100 / denominator, 1) if denominator else None


@router.get("/reports", response_model=None)
def project_reports(month: date, db: DB, user: CurrentUser) -> dict:
    if user.role not in ("head", "pc"):
        reject_request("This report is for the Head or Project Coordinator", 403)
    projects = managed_projects(db, user)
    start, end = month_bounds(month)
    today = date.today()
    activities = db.scalars(select(Activity).where(Activity.project_id.in_([p.id for p in projects]))).all()
    activity_by_id = {activity.id: activity for activity in activities}
    entries = db.scalars(select(TimeEntry).where(TimeEntry.activity_id.in_(activity_by_id))
                         .order_by(TimeEntry.work_date.desc(), TimeEntry.id.desc())).all()
    names = dict(db.execute(select(User.id, User.name)).all())
    project_names = {project.id: project.name for project in projects}
    summaries = []
    timesheet = []
    monthly_hours = defaultdict(Decimal)
    last_log = {}
    for entry in entries:
        activity = activity_by_id[entry.activity_id]
        last_log.setdefault(activity.user_id, entry.work_date)
        if start <= entry.work_date < end:
            monthly_hours[activity.user_id] += entry.hours
            timesheet.append({
                **record(entry, "id", "work_date", "hours", "completion"),
                "employee": names[activity.user_id],
                "project": project_names[activity.project_id],
                "activity": activity.name,
            })
    projected = []
    for offset in range(1, 6):
        day = today + timedelta(days=offset)
        scheduled = {a.user_id for a in activities if a.starts <= day <= a.ends
                     and a.completion < 100}
        projected.append({"date": day, "people": len(scheduled)})
    month_index = defaultdict(set)
    for activity in activities:
        if activity.starts < end and activity.ends >= start:
            month_index[activity.user_id].add(project_names[activity.project_id])
    member_ids = set(db.scalars(select(Member.user_id).where(Member.project_id.in_(project_names))))
    for project in projects:
        project_activities = [a for a in activities if a.project_id == project.id]
        planned = sum((a.hours for a in project_activities), Decimal(0))
        consumed = sum((entry.hours for entry in entries
                        if activity_by_id[entry.activity_id].project_id == project.id), Decimal(0))
        month_consumed = sum((entry.hours for entry in entries if start <= entry.work_date < end
                              and activity_by_id[entry.activity_id].project_id == project.id), Decimal(0))
        completed = percentage(sum((a.hours * a.completion / 100 for a in project_activities), Decimal(0)), planned)
        budget = project.approved_hours or project.contract_hours
        summaries.append({
            **record(project, "id", "name", "starts", "ends", "contract_hours", "approved_hours"),
            "status": project_status(db, project.id), "assigned": planned, "consumed": consumed,
            "month_consumed": month_consumed, "completion": completed,
            "pending": None if completed is None else 100 - completed,
            "available": percentage(max(budget - consumed, Decimal(0)), budget),
        })
    completed_ids = {p["id"] for p in summaries if p["status"] == "Completed"}
    if completed_ids:
        for row in projected:
            row["people"] = len({a.user_id for a in activities if a.project_id not in completed_ids
                                 and a.starts <= row["date"] <= a.ends and a.completion < 100})
    return {
        "projects": summaries, "timesheet": timesheet, "projection": projected,
        "deployment": [
            {"employee": names[user_id], "projects": sorted(month_index[user_id]),
             "hours": monthly_hours[user_id], "last_log": last_log.get(user_id)}
            for user_id in sorted(member_ids | set(month_index) | set(last_log), key=names.get)
        ],
    }


@router.get("/reports/efficiency", response_model=None)
def efficiency(db: DB, user: CurrentUser) -> dict:
    today = date.today()
    activity_query = select(Activity).where(Activity.user_id == user.id)
    if user.role in ("pc", "head"):
        projects = managed_projects(db, user)
        activity_query = select(Activity).where(Activity.project_id.in_([project.id for project in projects]))
    activities = {activity.id: activity for activity in db.scalars(activity_query)}
    daily_logged = defaultdict(Decimal)
    daily_completed = defaultdict(Decimal)
    previous_completion = defaultdict(int)
    entries = db.scalars(select(TimeEntry).where(TimeEntry.activity_id.in_(activities))
                         .order_by(TimeEntry.work_date, TimeEntry.id))
    for entry in entries:
        activity = activities[entry.activity_id]
        change = entry.completion - previous_completion[activity.id]
        daily_logged[entry.work_date] += entry.hours
        daily_completed[entry.work_date] += activity.hours * change / 100
        previous_completion[activity.id] = entry.completion

    def bucket(label: str, start: date, end: date) -> dict:
        logged = sum((h for day, h in daily_logged.items() if start <= day < end), Decimal(0))
        completed = sum((h for day, h in daily_completed.items() if start <= day < end), Decimal(0))
        assigned = sum((a.hours for a in activities.values() if start <= a.starts < end), Decimal(0))
        return {"label": label, "value": percentage(completed, logged), "assigned": assigned,
                "logged": logged, "completed": round(completed, 2)}

    return {
        "daily": [bucket(day.isoformat(), day, day + timedelta(days=1))
                  for day in (today - timedelta(days=offset) for offset in range(29, -1, -1))],
        "monthly": [bucket(start.strftime("%b %Y"), start, end)
                    for start, end in (month_bounds(date(today.year, month, 1))
                                       for month in range(1, today.month + 1))],
        "yearly": [bucket(str(year), date(year, 1, 1), date(year + 1, 1, 1))
                   for year in (today.year - 1, today.year)],
    }


@router.get("/non-billable", response_model=None)
def non_billable_entries(db: DB, user: CurrentUser) -> list[dict]:
    query = select(NonBillableEntry, User.name).join(User).order_by(NonBillableEntry.work_date.desc())
    if user.role != "head":
        query = query.where(NonBillableEntry.user_id == user.id)
    return [
        {**record(entry, "id", "work_date", "hours", "category", "reason", "status"),
         "employee": name, "own": entry.user_id == user.id}
        for entry, name in db.execute(query)
    ]


@router.post("/non-billable", status_code=201)
def record_non_billable(payload: NonBillableInput, db: DB, user: CurrentUser) -> dict:
    if payload.work_date > date.today() or not payload.reason.strip():
        reject_request("Enter a valid work date and reason", 422)
    entry = NonBillableEntry(user_id=user.id, **payload.model_dump())
    db.add(entry)
    commit_changes(db)
    return {"id": entry.id}


@router.post("/non-billable/{entry_id}/decision")
def decide_non_billable(entry_id: int, payload: Decision, db: DB, user: CurrentUser) -> dict:
    if user.role != "head":
        reject_request("Only the Head can review non-billable time", 403)
    entry = db.get(NonBillableEntry, entry_id, with_for_update=True)
    if entry is None:
        reject_request("Entry not found", 404)
    if entry.user_id == user.id or entry.status != "pending":
        reject_request("This entry cannot be reviewed")
    entry.status = "approved" if payload.approve else "rejected"
    commit_changes(db)
    return {"status": entry.status}


@router.put("/salaries/{employee_id}")
def save_salary(employee_id: int, payload: SalaryInput, db: DB, user: CurrentUser) -> dict:
    if user.role != "head":
        reject_request("Only the Head can enter salaries", 403)
    employee = db.get(User, employee_id, with_for_update=True)
    if employee is None or employee.role not in ("pc", "tm"):
        reject_request("Employee not found", 404)
    month = payload.month.replace(day=1)
    salary = db.get(MonthlySalary, (employee_id, month))
    if salary is None:
        db.add(MonthlySalary(user_id=employee_id, month=month, amount=payload.amount))
    else:
        salary.amount = payload.amount
    commit_changes(db)
    return {"status": "saved"}


@router.get("/reports/invoice", response_model=None)
def monthly_invoice(month: date, db: DB, user: CurrentUser) -> dict:
    if user.role not in ("head", "management"):
        reject_request("Only the Head and Management can view invoices", 403)
    projects = managed_projects(db, user)
    start, end = month_bounds(month)
    employees = db.scalars(select(User).where(User.role.in_(["pc", "tm"])).order_by(User.name)).all()
    salaries = {salary.user_id: salary.amount for salary in db.scalars(
        select(MonthlySalary).where(MonthlySalary.month == start)
    )}
    hours_by_employee = defaultdict(Decimal)
    hours_by_project_employee = defaultdict(Decimal)
    entries = db.execute(
        select(Activity.project_id, Activity.user_id, TimeEntry.hours).join(TimeEntry)
        .where(TimeEntry.work_date >= start, TimeEntry.work_date < end)
    )
    for project_id, employee_id, hours in entries:
        hours_by_employee[employee_id] += hours
        hours_by_project_employee[project_id, employee_id] += hours
    invoices = []
    for project in projects:
        lines = []
        for employee in employees:
            hours = hours_by_project_employee[project.id, employee.id]
            if hours:
                salary = salaries.get(employee.id)
                amount = None if salary is None else round(salary * hours / hours_by_employee[employee.id], 2)
                lines.append({"employee": employee.name, "hours": hours, "amount": amount})
        invoices.append({
            "project": project.name, "lines": lines,
            "total": sum((line["amount"] for line in lines if line["amount"] is not None), Decimal(0)),
            "complete": all(line["amount"] is not None for line in lines),
        })
    return {
        "invoices": invoices,
        "employees": [record(employee, "id", "name") for employee in employees] if user.role == "head" else [],
    }
