"""Initial schema: characters, projects, scenes.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-01
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "characters",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("visual_prompt", sa.Text(), nullable=False),
        sa.Column("style_tag", sa.Text(), nullable=False, server_default=""),
        sa.Column("voice_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.Text(), nullable=False),
    )

    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("idea", sa.Text(), nullable=False, server_default=""),
        sa.Column("format", sa.Text(), nullable=False, server_default="shorts"),
        sa.Column("music_path", sa.Text(), nullable=True),
        sa.Column("music_volume", sa.Float(), nullable=False, server_default="0.18"),
        sa.Column("music_ducking", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("subtitles_enabled", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("subtitle_mode", sa.Text(), nullable=False, server_default="auto"),
        sa.Column("keep_video_length", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("transition_type", sa.Text(), nullable=False, server_default="fade"),
        sa.Column("transition_duration", sa.Float(), nullable=False, server_default="0.4"),
        sa.Column("color_preset", sa.Text(), nullable=False, server_default="none"),
        sa.Column("lut_path", sa.Text(), nullable=True),
        sa.Column("logo_path", sa.Text(), nullable=True),
        sa.Column("logo_position", sa.Text(), nullable=False, server_default="top_right"),
        sa.Column("logo_opacity", sa.Float(), nullable=False, server_default="0.85"),
        sa.Column("intro_path", sa.Text(), nullable=True),
        sa.Column("outro_path", sa.Text(), nullable=True),
        sa.Column("output_path", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )

    op.create_table(
        "scenes",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=32),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("character_name", sa.Text(), nullable=False, server_default=""),
        sa.Column("image_prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("motion_prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("dialogue", sa.Text(), nullable=False, server_default=""),
        sa.Column("video_path", sa.Text(), nullable=True),
        sa.Column("audio_path", sa.Text(), nullable=True),
        sa.Column("sfx_path", sa.Text(), nullable=True),
        sa.Column("sfx_volume", sa.Float(), nullable=False, server_default="0.65"),
        sa.Column("trim_start", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("trim_end", sa.Float(), nullable=False, server_default="0.0"),
    )
    op.create_index("ix_scenes_project_id", "scenes", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_scenes_project_id", table_name="scenes")
    op.drop_table("scenes")
    op.drop_table("projects")
    op.drop_table("characters")
