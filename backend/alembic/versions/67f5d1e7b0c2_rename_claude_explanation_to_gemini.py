"""Rename the AI explanation column for Gemini.

Revision ID: 67f5d1e7b0c2
Revises: 34b85afa6d91
"""

from alembic import op


revision = "67f5d1e7b0c2"
down_revision = "34b85afa6d91"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("recommendations", "claude_explanation", new_column_name="gemini_explanation")


def downgrade() -> None:
    op.alter_column("recommendations", "gemini_explanation", new_column_name="claude_explanation")
