"""Add project requests, documents, non-billable time, and monthly salaries."""

from alembic import op

from app.models import (
    ActivityDetails, MonthlySalary, NonBillableEntry, ProjectDocument,
    ProjectRequest, ServiceAllocation, TimeEntryDetails,
)

revision = "0002"
down_revision = "0001"
tables = (
    ProjectRequest, ProjectDocument, NonBillableEntry, MonthlySalary,
    ServiceAllocation, ActivityDetails, TimeEntryDetails,
)


def upgrade() -> None:
    for model in tables:
        model.__table__.create(op.get_bind())


def downgrade() -> None:
    for model in reversed(tables):
        model.__table__.drop(op.get_bind())
