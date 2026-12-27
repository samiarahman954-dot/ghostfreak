"""v0.12.109 — new columns for gap-close patches.

Adds:
  profiles.cookie_jar_seeded          — one-shot nursery-warmup flag
  campaign_state.consecutive_block_hits — per-campaign block-page streak

These are also added at runtime by sync_schema_columns() in
db/session.py so chef's existing DB keeps working even if the
Alembic chain was never run. This migration is here for anyone
running Alembic properly.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("profiles") as batch:
        batch.add_column(
            sa.Column("cookie_jar_seeded", sa.Boolean(),
                      nullable=False, server_default=sa.text("0"))
        )
    with op.batch_alter_table("campaign_state") as batch:
        batch.add_column(
            sa.Column("consecutive_block_hits", sa.Integer(),
                      nullable=False, server_default=sa.text("0"))
        )


def downgrade() -> None:
    with op.batch_alter_table("profiles") as batch:
        batch.drop_column("cookie_jar_seeded")
    with op.batch_alter_table("campaign_state") as batch:
        batch.drop_column("consecutive_block_hits")
