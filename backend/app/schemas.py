from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Hours = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Credentials(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=72)


class Budget(BaseModel):
    hours: Hours


class CoordinatorBudget(Budget):
    pc_id: int


class ProjectInput(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    contract_hours: Hours
    starts: date
    ends: date


class Team(BaseModel):
    pc_id: int
    member_ids: list[int]


class Allocation(Budget):
    name: Name


class ActivityInput(Allocation):
    floor_id: int
    user_id: int
    trade: Name
    sub_trade: Name
    work_type: Name
    starts: date
    ends: date
    service_id: int | None = None
    area: Name | None = None
    sub_work_type: Name | None = None
    remarks: Name | None = None
    deliverable_quantity: int | None = Field(default=None, ge=1, le=1000000)
    effort_level: Name | None = None
    submission_type: Name | None = None


class LogInput(Budget):
    work_date: date
    completion: int = Field(ge=0, le=100)
    sheets: int = Field(default=0, ge=0, le=1000000)
