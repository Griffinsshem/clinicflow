"""mark demo clinics so expired ones can be deleted

Adds clinics.is_demo, false for every existing clinic, then true for:
- clinics whose users have the demo email domain (real sign-ups refuse
  that domain, so only demo clinics have such users);
- clinics with no users at all that carry the demo's fixed name. The app
  never deletes users, so this only happens after manual database work;
  nobody can sign in to such a clinic, and a real clinic always has its
  admin.
Also adds a partial index the clean-up uses to find old demo clinics by
age.

Revision ID: e8b3c6d10a27
Revises: d5a2e7c41f90
"""

import sqlalchemy as sa
from alembic import op

revision = "e8b3c6d10a27"
down_revision = "d5a2e7c41f90"
branch_labels = None
depends_on = None

INDEX = "ix_clinics_demo_created_at"


def upgrade():
    op.add_column(
        "clinics",
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute(
        """
        UPDATE clinics SET is_demo = true
        WHERE EXISTS (
            SELECT 1 FROM users
            WHERE users.clinic_id = clinics.id
              AND users.email LIKE '%@clinicflow.example'
        )
        OR (
            clinics.name = 'Meridian Family Clinic'
            AND NOT EXISTS (SELECT 1 FROM users WHERE users.clinic_id = clinics.id)
        )
        """
    )
    op.create_index(
        INDEX, "clinics", ["created_at"], postgresql_where=sa.text("is_demo")
    )


def downgrade():
    op.drop_index(INDEX, table_name="clinics")
    op.drop_column("clinics", "is_demo")
