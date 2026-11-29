from decimal import Decimal
from typing import NoReturn

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .models import Member, Project, User
from .security import DB


def reject_request(message: str, status: int = 409) -> NoReturn:
    raise HTTPException(status, message)


def record(row, *fields):
    return {field: getattr(row, field) for field in fields}


def person(user: User):
    return record(user, "id", "name", "role")


def sum_hours(db: DB, model, condition) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(model.hours), 0)).where(condition))


def commit_changes(db: DB) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "That record already exists or references invalid data") from exc


def get_accessible_project(db: DB, user: User, project_id: int, role: str | None = None) -> Project:
    query = select(Project).where(Project.id == project_id)
    # Serialize edits on this project so concurrent requests cannot overspend its budgets.
    project = db.scalar(query.with_for_update() if role else query)
    if project is None:
        reject_request("Project not found", 404)
    allowed = (
        (user.role == "head" and project.head_id == user.id)
        or (user.role == "pc" and project.pc_id == user.id)
        or (user.role == "tm" and db.get(Member, (project.id, user.id)) is not None)
    )
    if not allowed or (role and role != user.role):
        reject_request("You do not have access to this project action", 403)
    return project
