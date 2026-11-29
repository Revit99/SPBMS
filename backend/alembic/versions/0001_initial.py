"""Initial POC schema."""

from alembic import op

from app import models


revision = "0001"
down_revision = None

tables = (
    models.User, models.Project, models.Member, models.Building,
    models.Floor, models.Activity, models.TimeEntry,
)


def upgrade():
    for model in tables:
        model.__table__.create(op.get_bind())


def downgrade():
    for model in reversed(tables):
        model.__table__.drop(op.get_bind())
