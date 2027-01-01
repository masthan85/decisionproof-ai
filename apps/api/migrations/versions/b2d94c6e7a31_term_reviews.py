"""contract term reviews

Revision ID: b2d94c6e7a31
Revises: a7c3e91f2b10
Create Date: 2027-01-01
"""
from alembic import op
import sqlalchemy as sa

revision = "b2d94c6e7a31"
down_revision = "a7c3e91f2b10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "term_reviews" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table("term_reviews",
                    sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), primary_key=True, autoincrement=False),
                    sa.Column("manifest", sa.String(64), nullable=False),
                    sa.Column("result", sa.JSON(), nullable=False),
                    sa.Column("created_by", sa.String(120), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    op.drop_table("term_reviews")
