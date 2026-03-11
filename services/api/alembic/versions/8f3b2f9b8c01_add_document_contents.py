"""add document_contents table

Revision ID: 8f3b2f9b8c01
Revises: cc96dff3f6fe
Create Date: 2026-02-11 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8f3b2f9b8c01"
down_revision: Union[str, Sequence[str], None] = "cc96dff3f6fe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("document_contents"):
        op.create_table(
            "document_contents",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("doc_id", sa.String(length=36), nullable=False),
            sa.Column("content_text", sa.Text(), nullable=False),
            sa.Column("extracted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.ForeignKeyConstraint(["doc_id"], ["documents.doc_id"], ondelete="CASCADE"),
        )
        inspector = sa.inspect(bind)

    existing_indexes = {index["name"] for index in inspector.get_indexes("document_contents")}
    if "ix_document_contents_doc_id" not in existing_indexes:
        op.create_index("ix_document_contents_doc_id", "document_contents", ["doc_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_document_contents_doc_id", table_name="document_contents")
    op.drop_table("document_contents")
