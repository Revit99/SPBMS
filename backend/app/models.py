from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, LargeBinary, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(128))


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    contract_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    proposed_hours: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    approved_hours: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    starts: Mapped[date] = mapped_column(Date)
    ends: Mapped[date] = mapped_column(Date)
    head_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    pc_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class Member(Base):
    __tablename__ = "members"

    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)


class PlanningBudget(Base):
    __tablename__ = "planning_budgets"

    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class Building(Base):
    __tablename__ = "buildings"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    name: Mapped[str] = mapped_column(String(120))
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class Floor(Base):
    __tablename__ = "floors"
    __table_args__ = (UniqueConstraint("building_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"))
    name: Mapped[str] = mapped_column(String(120))
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    trade: Mapped[str] = mapped_column(String(120))
    sub_trade: Mapped[str] = mapped_column(String(120))
    work_type: Mapped[str] = mapped_column(String(120))
    starts: Mapped[date] = mapped_column(Date)
    ends: Mapped[date] = mapped_column(Date)
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    completion: Mapped[int] = mapped_column(default=0)


class TimeEntry(Base):
    __tablename__ = "time_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"))
    work_date: Mapped[date] = mapped_column(Date)
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    completion: Mapped[int]


class ProjectRequest(Base):
    __tablename__ = "project_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(12), default="pending")
    submitted_on: Mapped[date] = mapped_column(Date, default=date.today)
    reason: Mapped[str] = mapped_column(String(500))
    hours: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    end_date: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str | None] = mapped_column(String(3))
    hourly_rate: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    po_number: Mapped[str | None] = mapped_column(String(120))
    po_date: Mapped[date | None] = mapped_column(Date)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_on: Mapped[date | None] = mapped_column(Date)
    reviewer_note: Mapped[str | None] = mapped_column(String(500))


class ProjectDocument(Base):
    __tablename__ = "project_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("project_requests.id"))
    kind: Mapped[str] = mapped_column(String(24))
    filename: Mapped[str] = mapped_column(String(200))
    contents: Mapped[bytes] = mapped_column(LargeBinary)


class NonBillableEntry(Base):
    __tablename__ = "non_billable_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    work_date: Mapped[date] = mapped_column(Date)
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    category: Mapped[str] = mapped_column(String(24))
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(12), default="pending")


class MonthlySalary(Base):
    __tablename__ = "monthly_salaries"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    month: Mapped[date] = mapped_column(Date, primary_key=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class ServiceAllocation(Base):
    __tablename__ = "service_allocations"
    __table_args__ = (UniqueConstraint("floor_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id"))
    name: Mapped[str] = mapped_column(String(120))
    hours: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class ActivityDetails(Base):
    __tablename__ = "activity_details"

    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), primary_key=True)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("service_allocations.id"))
    area: Mapped[str | None] = mapped_column(String(120))
    sub_work_type: Mapped[str | None] = mapped_column(String(120))
    remarks: Mapped[str | None] = mapped_column(String(120))
    deliverable_quantity: Mapped[int | None]
    effort_level: Mapped[str | None] = mapped_column(String(120))
    submission_type: Mapped[str | None] = mapped_column(String(120))


class TimeEntryDetails(Base):
    __tablename__ = "time_entry_details"

    time_entry_id: Mapped[int] = mapped_column(ForeignKey("time_entries.id"), primary_key=True)
    sheets: Mapped[int]
