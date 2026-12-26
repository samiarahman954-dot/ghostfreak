"""v0.12.83 Scale Fortress — hot query indexes.

Add indexes for every WHERE clause the hot paths hit: preflight checks,
leak-guard scans, daily cap queries. At 50k+ sessions in the table,
unindexed scans are O(n) and freeze the UI.

Revision ID: 0002
Revises: 0001
"""
from alembic import op


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # started_at: hit by every preflight (last 15min window)
    #             and leak-guard (last hour) query
    op.create_index(
        "ix_profile_sessions_started_at",
        "profile_sessions",
        ["started_at"],
    )
    # outcome: hit by every challenge-rate check
    op.create_index(
        "ix_profile_sessions_outcome",
        "profile_sessions",
        ["outcome"],
    )
    # Composite for the most common query: "last N min for campaign X"
    op.create_index(
        "ix_profile_sessions_campaign_started",
        "profile_sessions",
        ["campaign_id", "started_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_profile_sessions_campaign_started",
                  table_name="profile_sessions")
    op.drop_index("ix_profile_sessions_outcome",
                  table_name="profile_sessions")
    op.drop_index("ix_profile_sessions_started_at",
                  table_name="profile_sessions")
