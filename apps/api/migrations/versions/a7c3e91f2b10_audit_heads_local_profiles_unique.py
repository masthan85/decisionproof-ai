"""audit heads, local profiles and unique keys

Revision ID: a7c3e91f2b10
Revises: fc48662fca5e
Create Date: 2027-01-01
"""
from alembic import op
import sqlalchemy as sa

revision = "a7c3e91f2b10"
down_revision = "fc48662fca5e"
branch_labels = None
depends_on = None

INDEXES = [("uq_audit_seq", "audit", ["event_id", "seq"]),
           ("uq_decision_version", "decision_versions", ["event_id", "version"]),
           ("uq_supplier_name", "suppliers", ["event_id", "name"])]


def upgrade() -> None:
    existing = sa.inspect(op.get_bind()).get_table_names()
    if "local_profiles" not in existing:  # earlier starts created it outside Alembic
        op.create_table("local_profiles",
                        sa.Column("username", sa.String(48), primary_key=True),
                        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
                        sa.Column("salt", sa.String(32), nullable=False),
                        sa.Column("verifier", sa.String(128), nullable=False))
    elif op.get_bind().dialect.name != "sqlite":  # the hash is 128 characters; SQLite never enforced the old 64
        op.alter_column("local_profiles", "verifier", type_=sa.String(128), existing_nullable=False)
    if "audit_heads" not in existing:
        op.create_table("audit_heads",
                        sa.Column("chain", sa.Integer(), primary_key=True, autoincrement=False),
                        sa.Column("seq", sa.Integer(), nullable=False),
                        sa.Column("mac", sa.String(64), nullable=False))
    for name, table, columns in INDEXES:
        if name not in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(table)}:
            op.create_index(name, table, columns, unique=True)


def downgrade() -> None:
    for name, table, _ in INDEXES:
        op.drop_index(name, table_name=table)
    op.drop_table("audit_heads")
