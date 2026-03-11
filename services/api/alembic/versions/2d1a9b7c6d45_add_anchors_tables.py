"""add anchors tables

Revision ID: 2d1a9b7c6d45
Revises: 8f3b2f9b8c01
Create Date: 2026-02-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "2d1a9b7c6d45"
down_revision: Union[str, Sequence[str], None] = "8f3b2f9b8c01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("anchors"):
        op.create_table(
            "anchors",
            sa.Column("anchor_id", sa.String(length=36), nullable=False),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column("synonyms", postgresql.ARRAY(sa.Text()), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("anchor_id"),
            sa.UniqueConstraint("name"),
        )
        inspector = sa.inspect(bind)

    if not inspector.has_table("document_anchors"):
        op.create_table(
            "document_anchors",
            sa.Column("doc_id", sa.String(length=36), nullable=False),
            sa.Column("anchor_id", sa.String(length=36), nullable=False),
            sa.ForeignKeyConstraint(["doc_id"], ["documents.doc_id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["anchor_id"], ["anchors.anchor_id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("doc_id", "anchor_id"),
            sa.UniqueConstraint("doc_id", "anchor_id", name="uq_document_anchor"),
        )


def downgrade() -> None:
    op.drop_table("document_anchors")
    op.drop_table("anchors")
