"""initial 0.3.0 schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-21

This migration creates every table via Base.metadata.create_all. Later
migrations should alter in place; this one is the baseline.
"""
from alembic import op

from ghosttraffic.db.models import Base


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
