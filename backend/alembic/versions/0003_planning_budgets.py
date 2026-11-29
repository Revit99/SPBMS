"""Add the budget assigned by the Head before the Coordinator proposes hours."""

from alembic import op
from app.models import PlanningBudget

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    PlanningBudget.__table__.create(op.get_bind())


def downgrade() -> None:
    PlanningBudget.__table__.drop(op.get_bind())
