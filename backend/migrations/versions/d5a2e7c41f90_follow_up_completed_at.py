"""record when and by whom a follow-up was completed

Adds follow_ups.completed_at and follow_ups.completed_by_user_id.

Existing completed follow-ups have no recorded completion time. They are
backfilled with updated_at, the last time the row changed, which for a
completed follow-up is almost always the moment it was completed (a
completed follow-up's date and status can't change afterwards; only its
reason can). completed_by stays NULL for them: who did it was never
recorded and isn't guessed.

A CHECK constraint then keeps completed_at in step with status, so a
completed follow-up always has a completion time and an open one never
does.

Revision ID: d5a2e7c41f90
Revises: c3f8a1e94b72
"""

import sqlalchemy as sa
from alembic import op

revision = "d5a2e7c41f90"
down_revision = "c3f8a1e94b72"
branch_labels = None
depends_on = None

CHECK = "ck_follow_ups_completed_at_matches_status"
FK = "fk_follow_ups_completed_by_user_id_users"


def upgrade():
    op.add_column(
        "follow_ups",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "follow_ups",
        sa.Column("completed_by_user_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        FK, "follow_ups", "users", ["completed_by_user_id"], ["id"], ondelete="SET NULL"
    )
    op.execute(
        "UPDATE follow_ups SET completed_at = updated_at "
        "WHERE status = 'completed' AND completed_at IS NULL"
    )
    op.create_check_constraint(
        CHECK, "follow_ups", "(status = 'completed') = (completed_at IS NOT NULL)"
    )


def downgrade():
    op.drop_constraint(CHECK, "follow_ups", type_="check")
    op.drop_constraint(FK, "follow_ups", type_="foreignkey")
    op.drop_column("follow_ups", "completed_by_user_id")
    op.drop_column("follow_ups", "completed_at")
