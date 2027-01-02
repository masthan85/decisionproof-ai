"""agent jobs and sign-in failures

Revision ID: c5e1a0d4f722
Revises: b2d94c6e7a31
Create Date: 2027-01-02
"""
from alembic import op
import sqlalchemy as sa

revision = "c5e1a0d4f722"
down_revision = "b2d94c6e7a31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = sa.inspect(op.get_bind()).get_table_names()
    if "agent_jobs" not in existing:
        op.create_table("agent_jobs",
                        sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id"), primary_key=True, autoincrement=False),
                        sa.Column("job_id", sa.String(64), primary_key=True),
                        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), nullable=False, unique=True))
    if "sign_in_failures" not in existing:
        op.create_table("sign_in_failures",
                        sa.Column("id", sa.Integer(), primary_key=True),
                        sa.Column("username", sa.String(48), nullable=False),
                        sa.Column("at", sa.Double(), nullable=False))
        op.create_index("ix_sign_in_failures_username", "sign_in_failures", ["username"])


def downgrade() -> None:
    op.drop_table("sign_in_failures")
    op.drop_table("agent_jobs")
