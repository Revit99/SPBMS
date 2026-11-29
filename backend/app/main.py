from datetime import date
from decimal import Decimal

from fastapi import FastAPI
from sqlalchemy import func, select

from .models import Activity, ActivityDetails, Building, Floor, Member, PlanningBudget, Project, ServiceAllocation, TimeEntry, TimeEntryDetails, User
from .schemas import ActivityInput, Allocation, Budget, CoordinatorBudget, Credentials, LogInput, ProjectInput, Team
from .security import CurrentUser, DB, issue_token, password_matches

from .project_access import commit_changes, get_accessible_project, person, record, reject_request, sum_hours
from .project_workflows import ensure_project_open, logging_limit, project_logged_hours, project_status, router as workflow_router
from .reports import router as reports_router

app = FastAPI(title="SPBMS")
app.include_router(workflow_router)
app.include_router(reports_router)


@app.get("/api/health")
def health(db: DB):
    db.execute(select(1))
    return {"status": "ok"}


@app.post("/api/login")
def login(payload: Credentials, db: DB):
    user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if user is None or not password_matches(payload.password, user.password_hash):
        reject_request("Invalid email or password", 401)
    return {"token": issue_token(user), "user": person(user)}


@app.get("/api/projects")
def projects(db: DB, user: CurrentUser):
    query = select(Project)
    if user.role == "head":
        query = query.where(Project.head_id == user.id)
    elif user.role == "pc":
        query = query.where(Project.pc_id == user.id)
    elif user.role == "management":
        return []
    else:
        query = query.join(Member).where(Member.user_id == user.id)
    return [record(row, "id", "name") for row in db.scalars(query.order_by(Project.id))]


@app.post("/api/projects", status_code=201)
def publish_project(payload: ProjectInput, db: DB, user: CurrentUser) -> dict:
    if user.role != "head":
        reject_request("Only the Head can publish projects", 403)
    if payload.ends < payload.starts:
        reject_request("End date cannot be before the start date", 422)
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    existing = db.scalar(select(Project.id).where(
        Project.head_id == user.id, func.lower(Project.name) == payload.name.lower()
    ).limit(1))
    if existing is not None:
        reject_request("A project with that name already exists")
    project = Project(head_id=user.id, **payload.model_dump())
    db.add(project)
    commit_changes(db)
    return record(project, "id", "name")


@app.get("/api/projects/{project_id}")
def details(project_id: int, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id)
    buildings = db.scalars(select(Building).where(Building.project_id == project_id).order_by(Building.id)).all()
    floors = db.scalars(select(Floor).join(Building).where(Building.project_id == project_id).order_by(Floor.id)).all()
    activity_query = select(Activity).where(Activity.project_id == project_id)
    if user.role == "tm":
        activity_query = activity_query.where(Activity.user_id == user.id)
    activities = db.scalars(activity_query.order_by(Activity.id)).all()
    if user.role == "tm":
        visible_floor_ids = {activity.floor_id for activity in activities}
        floors = [floor for floor in floors if floor.id in visible_floor_ids]
        visible_building_ids = {floor.building_id for floor in floors}
        buildings = [building for building in buildings if building.id in visible_building_ids]
    activity_ids = [row.id for row in activities]
    entries = db.scalars(select(TimeEntry).where(TimeEntry.activity_id.in_(activity_ids)).order_by(TimeEntry.work_date.desc(), TimeEntry.id.desc())).all()
    activity_details = {detail.activity_id: detail for detail in db.scalars(
        select(ActivityDetails).where(ActivityDetails.activity_id.in_(activity_ids))
    )}
    sheet_counts = dict(db.execute(select(TimeEntryDetails.time_entry_id, TimeEntryDetails.sheets)
                                  .where(TimeEntryDetails.time_entry_id.in_([entry.id for entry in entries]))).all())
    services = db.scalars(select(ServiceAllocation).where(
        ServiceAllocation.floor_id.in_([floor.id for floor in floors])).order_by(ServiceAllocation.name)).all()
    members = [user] if user.role == "tm" else db.scalars(
        select(User).join(Member).where(Member.project_id == project_id).order_by(User.name)
    ).all()
    directory = db.scalars(select(User).where(User.role.in_(["pc", "tm"])).order_by(User.name)).all() if user.role == "head" else []
    result = record(project, "id", "name", "starts", "ends")
    result["status"] = project_status(db, project_id)
    if user.role != "tm":
        result.update(record(project, "contract_hours", "proposed_hours", "approved_hours", "pc_id"))
        planning_budget = db.get(PlanningBudget, project_id)
        result["planning_budget"] = planning_budget.hours if planning_budget else None
    return {
        "project": result,
        "buildings": [record(row, "id", "name", "hours") for row in buildings],
        "floors": [record(row, "id", "name", "hours", "building_id") for row in floors],
        "services": [record(row, "id", "name", "hours", "floor_id") for row in services],
        "activities": [
            {
                **record(row, "id", "name", "hours", "user_id", "floor_id", "trade", "sub_trade", "work_type", "starts", "ends", "completion"),
                **(record(activity_details[row.id], "service_id", "area", "sub_work_type", "remarks",
                          "deliverable_quantity", "effort_level", "submission_type") if row.id in activity_details else {}),
            }
            for row in activities
        ],
        "entries": [{**record(row, "id", "activity_id", "work_date", "hours", "completion"),
                     "sheets": sheet_counts.get(row.id, 0)} for row in entries],
        "members": [person(row) for row in members],
        "directory": [person(row) for row in directory],
        "assigned_hours": sum((row.hours for row in activities), Decimal(0)),
        "logged_hours": sum((row.hours for row in entries), Decimal(0)),
    }


@app.put("/api/projects/{project_id}/team")
def declare_team(project_id: int, payload: Team, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id, "head")
    ensure_project_open(db, project.id)
    pc = db.get(User, payload.pc_id)
    if pc is None or pc.role != "pc":
        reject_request("Choose a project coordinator", 422)
    requested_member_ids = set(payload.member_ids)
    eligible_member_ids = set(
        db.scalars(select(User.id).where(User.id.in_(requested_member_ids), User.role == "tm"))
    )
    if not requested_member_ids or eligible_member_ids != requested_member_ids:
        reject_request("Select at least one eligible team member", 422)
    assigned_member_ids = set(db.scalars(select(Activity.user_id).where(Activity.project_id == project_id)))
    if not assigned_member_ids.issubset(requested_member_ids):
        reject_request("Team members with existing activities must remain on the project")
    existing_members = db.scalars(select(Member).where(Member.project_id == project_id))
    membership_by_user_id = {member.user_id: member for member in existing_members}
    for user_id in membership_by_user_id.keys() - requested_member_ids:
        db.delete(membership_by_user_id[user_id])
    for user_id in requested_member_ids - membership_by_user_id.keys():
        db.add(Member(project_id=project_id, user_id=user_id))
    project.pc_id = pc.id
    commit_changes(db)
    return {"status": "saved"}


@app.put("/api/projects/{project_id}/planning-budget")
def assign_planning_budget(project_id: int, payload: CoordinatorBudget, db: DB, user: CurrentUser) -> dict:
    project = get_accessible_project(db, user, project_id, "head")
    ensure_project_open(db, project_id)
    if project.approved_hours is not None:
        reject_request("Planning hours have already been approved")
    coordinator = db.get(User, payload.pc_id)
    if coordinator is None or coordinator.role != "pc":
        reject_request("Choose a project coordinator", 422)
    if payload.hours > project.contract_hours:
        reject_request("The Coordinator budget cannot exceed contract hours")
    budget = db.get(PlanningBudget, project_id)
    if budget is None:
        db.add(PlanningBudget(project_id=project_id, hours=payload.hours))
    else:
        budget.hours = payload.hours
    if project.pc_id != coordinator.id or (
        project.proposed_hours is not None and project.proposed_hours > payload.hours
    ):
        project.proposed_hours = None
    project.pc_id = coordinator.id
    commit_changes(db)
    return {"status": "saved"}


@app.post("/api/projects/{project_id}/proposal")
def propose(project_id: int, payload: Budget, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project.id)
    if project.approved_hours is not None:
        reject_request("Planning hours have already been approved")
    budget = db.get(PlanningBudget, project_id)
    if budget is None:
        reject_request("Ask the Head to assign a planning budget before submitting a proposal")
    if payload.hours > min(budget.hours, project.contract_hours):
        reject_request("Proposed hours cannot exceed the assigned planning budget")
    project.proposed_hours = payload.hours
    commit_changes(db)
    return {"status": "submitted"}


@app.post("/api/projects/{project_id}/approval")
def approve(project_id: int, payload: Budget, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id, "head")
    ensure_project_open(db, project.id)
    if project.proposed_hours is None or project.approved_hours is not None:
        reject_request("There is no pending proposal")
    if payload.hours != project.proposed_hours:
        reject_request("The proposal changed. Refresh the project and review the current hours.")
    project.approved_hours = project.proposed_hours
    commit_changes(db)
    return {"status": "approved"}


@app.post("/api/projects/{project_id}/buildings", status_code=201)
def add_building(project_id: int, payload: Allocation, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project.id)
    allocated = sum_hours(db, Building, Building.project_id == project_id)
    if project.approved_hours is None or allocated + payload.hours > project.approved_hours:
        reject_request("Building hours exceed the approved project budget")
    row = Building(project_id=project_id, **payload.model_dump())
    db.add(row)
    commit_changes(db)
    return {"id": row.id}


@app.post("/api/projects/{project_id}/buildings/{building_id}/floors", status_code=201)
def add_floor(project_id: int, building_id: int, payload: Allocation, db: DB, user: CurrentUser):
    get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project_id)
    building = db.get(Building, building_id)
    if building is None or building.project_id != project_id:
        reject_request("Building not found", 404)
    allocated = sum_hours(db, Floor, Floor.building_id == building_id)
    if allocated + payload.hours > building.hours:
        reject_request("Floor hours exceed the building budget")
    row = Floor(building_id=building_id, **payload.model_dump())
    db.add(row)
    commit_changes(db)
    return {"id": row.id}


@app.post("/api/projects/{project_id}/floors/{floor_id}/services", status_code=201)
def add_service(project_id: int, floor_id: int, payload: Allocation, db: DB, user: CurrentUser) -> dict:
    get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project_id)
    floor = db.scalar(select(Floor).join(Building).where(Floor.id == floor_id, Building.project_id == project_id))
    if floor is None:
        reject_request("Floor not found", 404)
    reserved = sum_hours(db, ServiceAllocation, ServiceAllocation.floor_id == floor.id)
    unclassified = db.scalar(select(func.coalesce(func.sum(Activity.hours), 0))
                             .outerjoin(ActivityDetails).where(
                                 Activity.floor_id == floor.id, ActivityDetails.service_id.is_(None)))
    if reserved + unclassified + payload.hours > floor.hours:
        reject_request("Service hours exceed the unallocated floor budget")
    service = ServiceAllocation(floor_id=floor.id, **payload.model_dump())
    db.add(service)
    commit_changes(db)
    return {"id": service.id}


@app.put("/api/projects/{project_id}/buildings/{building_id}")
def edit_building(project_id: int, building_id: int, payload: Allocation, db: DB, user: CurrentUser) -> dict:
    project = get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project_id)
    building = db.get(Building, building_id)
    if building is None or building.project_id != project_id:
        reject_request("Building not found", 404)
    allocated = sum_hours(db, Building, (Building.project_id == project_id) & (Building.id != building_id))
    floor_hours = sum_hours(db, Floor, Floor.building_id == building_id)
    if project.approved_hours is None or allocated + payload.hours > project.approved_hours:
        reject_request("Building hours exceed the approved project budget")
    if payload.hours < floor_hours:
        reject_request("Building hours must cover its floor allocations")
    building.name, building.hours = payload.name, payload.hours
    commit_changes(db)
    return {"status": "saved"}


@app.put("/api/projects/{project_id}/floors/{floor_id}")
def edit_floor(project_id: int, floor_id: int, payload: Allocation, db: DB, user: CurrentUser) -> dict:
    get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project_id)
    floor_and_building = db.execute(select(Floor, Building).join(Building).where(
        Floor.id == floor_id, Building.project_id == project_id
    )).one_or_none()
    if floor_and_building is None:
        reject_request("Floor not found", 404)
    floor, building = floor_and_building
    has_activity = db.scalar(select(Activity.id).where(Activity.floor_id == floor_id).limit(1)) is not None
    if has_activity and payload.hours != floor.hours:
        reject_request("Floor hours cannot be changed after an activity is assigned")
    allocated = sum_hours(db, Floor, (Floor.building_id == building.id) & (Floor.id != floor_id))
    services = sum_hours(db, ServiceAllocation, ServiceAllocation.floor_id == floor_id)
    if allocated + payload.hours > building.hours or payload.hours < services:
        reject_request("Floor hours must cover service allocations and fit within the building budget")
    floor.name, floor.hours = payload.name, payload.hours
    commit_changes(db)
    return {"status": "saved"}


@app.post("/api/projects/{project_id}/activities", status_code=201)
def assign(project_id: int, payload: ActivityInput, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project.id)
    floor = db.scalar(select(Floor).join(Building).where(Floor.id == payload.floor_id, Building.project_id == project_id))
    if floor is None:
        reject_request("Floor not found", 404)
    if db.get(Member, (project_id, payload.user_id)) is None:
        reject_request("Choose a declared team member")
    if not project.starts <= payload.starts <= payload.ends <= project.ends:
        reject_request("Activity dates must fall within the project schedule", 422)
    if sum_hours(db, Activity, Activity.floor_id == floor.id) + payload.hours > floor.hours:
        reject_request("Activity hours exceed the floor budget")
    details_fields = {"service_id", "area", "sub_work_type", "remarks", "deliverable_quantity",
                      "effort_level", "submission_type"}
    if payload.service_id is not None:
        service = db.get(ServiceAllocation, payload.service_id)
        if service is None or service.floor_id != floor.id:
            reject_request("Choose a service allocated to this floor", 422)
        service_hours = db.scalar(select(func.coalesce(func.sum(Activity.hours), 0))
                                  .join(ActivityDetails).where(ActivityDetails.service_id == service.id))
        if service_hours + payload.hours > service.hours:
            reject_request("Activity hours exceed the service budget")
    else:
        reserved = sum_hours(db, ServiceAllocation, ServiceAllocation.floor_id == floor.id)
        unclassified = db.scalar(select(func.coalesce(func.sum(Activity.hours), 0))
                                 .outerjoin(ActivityDetails).where(
                                     Activity.floor_id == floor.id, ActivityDetails.service_id.is_(None)))
        if reserved + unclassified + payload.hours > floor.hours:
            reject_request("Choose a service or reduce the hours to fit the unallocated floor budget")
    row = Activity(project_id=project_id, **payload.model_dump(exclude=details_fields))
    db.add(row)
    db.flush()
    db.add(ActivityDetails(activity_id=row.id, **payload.model_dump(include=details_fields)))
    commit_changes(db)
    return {"id": row.id}


@app.post("/api/projects/{project_id}/activities/{activity_id}/logs", status_code=201)
def log_hours(project_id: int, activity_id: int, payload: LogInput, db: DB, user: CurrentUser):
    project = get_accessible_project(db, user, project_id, "tm")
    ensure_project_open(db, project.id)
    activity = db.get(Activity, activity_id)
    if activity is None or activity.project_id != project_id or activity.user_id != user.id:
        reject_request("Activity not found", 404)
    today = date.today()
    if not today.replace(day=1) <= payload.work_date <= today:
        reject_request("Choose a date in the current month, up to today", 422)
    if project_logged_hours(db, project.id) + payload.hours > logging_limit(db, project):
        reject_request("This entry exceeds the project logging limit. Ask your coordinator to request additional hours.")
    row = TimeEntry(activity_id=activity_id, **payload.model_dump(exclude={"sheets"}))
    db.add(row)
    db.flush()
    db.add(TimeEntryDetails(time_entry_id=row.id, sheets=payload.sheets))
    latest_date = db.scalar(select(func.max(TimeEntry.work_date)).where(TimeEntry.activity_id == activity_id))
    if payload.work_date == latest_date:
        activity.completion = payload.completion
    commit_changes(db)
    return {"id": row.id}
