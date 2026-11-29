from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from .models import Activity, Project, ProjectDocument, ProjectRequest, TimeEntry, User
from .project_access import commit_changes, get_accessible_project, person, record, reject_request
from .schemas import Hours
from .security import CurrentUser, DB

router = APIRouter(prefix="/api/projects/{project_id}")
RequestKind = Literal["additional_hours", "change_order", "reestimate", "closure"]


class RequestInput(BaseModel):
    kind: RequestKind
    reason: str = Field(min_length=1, max_length=500)
    hours: Hours | None = None
    end_date: date | None = None
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    hourly_rate: Hours | None = None
    po_number: str | None = Field(default=None, max_length=120)
    po_date: date | None = None


class Decision(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=500)
    feedback_confirmed: bool = False


def project_logged_hours(db: DB, project_id: int) -> Decimal:
    return db.scalar(
        select(func.coalesce(func.sum(TimeEntry.hours), 0))
        .join(Activity).where(Activity.project_id == project_id)
    )


def logging_limit(db: DB, project: Project) -> Decimal:
    additional_hours = db.scalar(
        select(func.coalesce(func.sum(ProjectRequest.hours), 0)).where(
            ProjectRequest.project_id == project.id,
            ProjectRequest.kind == "additional_hours",
            ProjectRequest.status == "approved",
        )
    )
    initial_limit = (project.contract_hours * Decimal("1.20")).quantize(Decimal("0.01"))
    return initial_limit + additional_hours


def project_status(db: DB, project_id: int) -> str:
    closure_status = db.scalar(
        select(ProjectRequest.status).where(
            ProjectRequest.project_id == project_id,
            ProjectRequest.kind == "closure",
            ProjectRequest.status.in_(["pending", "approved"]),
        )
    )
    return {"pending": "Awaiting closure", "approved": "Completed"}.get(closure_status, "Ongoing")


def ensure_project_open(db: DB, project_id: int) -> None:
    if project_status(db, project_id) == "Completed":
        reject_request("This project is closed")


def require_project_manager(db: DB, user: User, project_id: int) -> Project:
    if user.role not in ("head", "pc"):
        reject_request("This action is for the Head or Project Coordinator", 403)
    return get_accessible_project(db, user, project_id)


def get_project_request(db: DB, project_id: int, request_id: int) -> ProjectRequest:
    project_request = db.get(ProjectRequest, request_id)
    if project_request is None or project_request.project_id != project_id:
        reject_request("Request not found", 404)
    return project_request


def documents_for_request(db: DB, request_id: int) -> list[dict]:
    return [
        dict(row)
        for row in db.execute(
            select(ProjectDocument.id, ProjectDocument.kind, ProjectDocument.filename)
            .where(ProjectDocument.request_id == request_id).order_by(ProjectDocument.id)
        ).mappings()
    ]


@router.get("/workflow", response_model=None)
def workflow_overview(project_id: int, db: DB, user: CurrentUser) -> dict:
    project = require_project_manager(db, user, project_id)
    requests = db.scalars(
        select(ProjectRequest).where(ProjectRequest.project_id == project_id)
        .order_by(ProjectRequest.id.desc())
    ).all()
    coordinator = db.get(User, project.pc_id) if project.pc_id is not None else None
    return {
        "status": project_status(db, project_id),
        "logging_limit": logging_limit(db, project),
        "coordinator": person(coordinator) if coordinator else None,
        "head": person(db.get(User, project.head_id)),
        "requests": [
            {
                **record(item, "id", "kind", "status", "reason", "hours", "end_date", "submitted_on",
                         "currency", "hourly_rate", "po_number", "po_date", "reviewed_on", "reviewer_note"),
                "value": item.hours * item.hourly_rate if item.hours and item.hourly_rate else None,
                "documents": documents_for_request(db, item.id),
            }
            for item in requests
        ],
    }


@router.post("/requests", status_code=201)
def submit_request(project_id: int, payload: RequestInput, db: DB, user: CurrentUser) -> dict:
    project = get_accessible_project(db, user, project_id, "pc")
    ensure_project_open(db, project_id)
    if not payload.reason.strip():
        reject_request("Enter a justification", 422)
    pending = db.scalar(select(ProjectRequest.id).where(
        ProjectRequest.project_id == project_id,
        ProjectRequest.kind == payload.kind,
        ProjectRequest.status == "pending",
    ))
    if pending is not None:
        reject_request("A request of this type is already awaiting review")
    if payload.kind in ("additional_hours", "change_order") and payload.hours is None:
        reject_request("Enter the requested hours", 422)
    if payload.kind == "additional_hours" and project_logged_hours(db, project_id) < logging_limit(db, project):
        reject_request("Additional hours can be requested when the project reaches its logging limit")
    if payload.kind == "reestimate":
        validate_end_date(db, project, payload.end_date)
    item = ProjectRequest(project_id=project_id, user_id=user.id, **payload.model_dump())
    db.add(item)
    commit_changes(db)
    return {"id": item.id}


def validate_end_date(db: DB, project: Project, proposed_end: date | None) -> None:
    latest_activity = db.scalar(select(func.max(Activity.ends)).where(Activity.project_id == project.id))
    earliest_end = max(project.starts, latest_activity or project.starts)
    if proposed_end is None or proposed_end <= project.ends or proposed_end < earliest_end:
        reject_request("The revised end date must be later than the current end and include all planned activities", 422)


@router.post("/requests/{request_id}/decision")
def review_request(
    project_id: int, request_id: int, payload: Decision, db: DB, user: CurrentUser
) -> dict:
    project = get_accessible_project(db, user, project_id, "head")
    ensure_project_open(db, project_id)
    item = get_project_request(db, project_id, request_id)
    if item.status != "pending":
        reject_request("This request has already been reviewed")
    if payload.approve:
        if item.kind == "change_order":
            if project.approved_hours is None:
                reject_request("Approve the initial plan before approving a change order")
            if project.contract_hours + item.hours > Decimal("99999999.99"):
                reject_request("The revised contract exceeds the supported hours range")
            project.contract_hours += item.hours
            project.approved_hours += item.hours
        elif item.kind == "reestimate":
            validate_end_date(db, project, item.end_date)
            project.ends = item.end_date
        elif item.kind == "closure":
            uploaded = {document["kind"] for document in documents_for_request(db, item.id)}
            if not {"closure_document", "project_details"} <= uploaded:
                reject_request("Upload the closure and project details documents before completing the project")
            if not payload.feedback_confirmed:
                reject_request("Confirm that client feedback was requested or the project is ineligible")
            for pending in db.scalars(select(ProjectRequest).where(
                ProjectRequest.project_id == project_id,
                ProjectRequest.id != item.id,
                ProjectRequest.status == "pending",
            )):
                pending.status = "rejected"
    item.status = "approved" if payload.approve else "rejected"
    item.reviewer_id = user.id
    item.reviewed_on = date.today()
    item.reviewer_note = payload.note
    commit_changes(db)
    return {"status": item.status}


@router.post("/requests/{request_id}/documents/{kind}", status_code=201)
def upload_document(
    project_id: int, request_id: int,
    kind: Literal["closure_document", "project_details", "supporting"],
    db: DB, user: CurrentUser, file: UploadFile = File(),
) -> dict:
    role = "pc" if kind == "supporting" else "head"
    get_accessible_project(db, user, project_id, role)
    item = get_project_request(db, project_id, request_id)
    expected_request = "change_order" if kind == "supporting" else "closure"
    if item.kind != expected_request or item.status != "pending":
        reject_request("This request does not accept that document")
    contents = file.file.read(5 * 1024 * 1024 + 1)
    if not contents or len(contents) > 5 * 1024 * 1024:
        reject_request("Upload a file between 1 byte and 5 MB", 422)
    document = ProjectDocument(
        request_id=item.id, kind=kind, filename=(file.filename or "document")[:200],
        contents=contents,
    )
    db.add(document)
    commit_changes(db)
    return {"id": document.id}


@router.get("/requests/{request_id}/documents/{document_id}")
def download_document(
    project_id: int, request_id: int, document_id: int, db: DB, user: CurrentUser
) -> Response:
    require_project_manager(db, user, project_id)
    get_project_request(db, project_id, request_id)
    document = db.get(ProjectDocument, document_id)
    if document is None or document.request_id != request_id:
        reject_request("Document not found", 404)
    return Response(
        document.contents, media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"},
    )
