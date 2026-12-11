"""Add chat telemetry columns, document_metadata, and student_profiles tables.

Revision ID: 20261211_05
Revises: 20261211_04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261211_05"
down_revision: Union[str, None] = "20261211_04"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("chat_logs") as batch_op:
        batch_op.add_column(sa.Column("abstained", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("retrieved_count", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("response_ms", sa.Integer(), nullable=True))

    op.create_table(
        "document_metadata",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("published_date", sa.String(length=32), nullable=True),
        sa.Column("effective_date", sa.String(length=32), nullable=True),
        sa.Column("expiration_date", sa.String(length=32), nullable=True),
        sa.Column("version", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="current"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("filename", name="uq_document_metadata_filename"),
    )

    op.create_table(
        "student_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("department", sa.String(length=120), nullable=True),
        sa.Column("program", sa.String(length=160), nullable=True),
        sa.Column("current_semester", sa.Integer(), nullable=True),
        sa.Column("completed_credits", sa.Float(), nullable=True),
        sa.Column("completed_courses_json", sa.Text(), nullable=True),
        sa.Column("current_cgpa", sa.Float(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("user_id", name="uq_student_profiles_user_id"),
    )


def downgrade() -> None:
    op.drop_table("student_profiles")
    op.drop_table("document_metadata")
    with op.batch_alter_table("chat_logs") as batch_op:
        batch_op.drop_column("response_ms")
        batch_op.drop_column("retrieved_count")
        batch_op.drop_column("abstained")
