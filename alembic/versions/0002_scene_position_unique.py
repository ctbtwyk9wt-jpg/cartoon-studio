"""Add unique scene positions per project.

Revision ID: 0002_scene_position_unique
Revises: 0001_initial
Create Date: 2026-12-27
"""

from __future__ import annotations

from alembic import op

revision = "0002_scene_position_unique"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("scenes") as batch_op:
        batch_op.create_unique_constraint("uq_scenes_project_position", ["project_id", "position"])


def downgrade() -> None:
    with op.batch_alter_table("scenes") as batch_op:
        batch_op.drop_constraint("uq_scenes_project_position", type_="unique")
