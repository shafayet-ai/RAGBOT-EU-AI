"""Add sources_json, grounded, and feedback columns to chat_logs.

Revision ID: 20261211_04
Revises: 20261008_03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261211_04"
down_revision: Union[str, None] = "20261008_03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("chat_logs") as batch_op:
        batch_op.add_column(sa.Column("sources_json", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("grounded", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("feedback", sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("chat_logs") as batch_op:
        batch_op.drop_column("feedback")
        batch_op.drop_column("grounded")
        batch_op.drop_column("sources_json")
