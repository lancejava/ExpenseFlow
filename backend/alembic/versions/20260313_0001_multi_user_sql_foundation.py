"""multi-user sql foundation

Revision ID: 20260313_0001
Revises:
Create Date: 2026-03-13 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20260313_0001"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "app_user",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_app_user_email", "app_user", ["email"], unique=True)

    op.create_table(
        "app_session",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_app_session_token_hash", "app_session", ["token_hash"], unique=True)
    op.create_index("ix_app_session_user_id", "app_session", ["user_id"], unique=False)
    op.create_index("ix_app_session_expires_at", "app_session", ["expires_at"], unique=False)

    op.create_table(
        "document",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("original_file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_status", "document", ["status"], unique=False)
    op.create_index("ix_document_uploaded_at", "document", ["uploaded_at"], unique=False)
    op.create_index("ix_document_user_id", "document", ["user_id"], unique=False)
    op.create_index(
        "ix_document_user_status_uploaded_at",
        "document",
        ["user_id", "status", "uploaded_at"],
        unique=False,
    )

    op.create_table(
        "extraction_draft",
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("merchant_name", sa.String(length=255), nullable=True),
        sa.Column("document_type", sa.String(length=32), nullable=True),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("document_id"),
        sa.UniqueConstraint("user_id", "document_id", name="uq_extraction_draft_user_document"),
    )
    op.create_index("ix_extraction_draft_review_status", "extraction_draft", ["review_status"], unique=False)
    op.create_index("ix_extraction_draft_user_id", "extraction_draft", ["user_id"], unique=False)

    op.create_table(
        "expense_record",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("merchant_name", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=True),
        sa.Column("category_label", sa.String(length=120), nullable=True),
        sa.Column("payment_status", sa.String(length=32), nullable=True),
        sa.Column("document_date", sa.String(length=10), nullable=True),
        sa.Column("total_amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_expense_record_category_label", "expense_record", ["category_label"], unique=False)
    op.create_index("ix_expense_record_document_date", "expense_record", ["document_date"], unique=False)
    op.create_index("ix_expense_record_document_id", "expense_record", ["document_id"], unique=False)
    op.create_index("ix_expense_record_merchant_name", "expense_record", ["merchant_name"], unique=False)
    op.create_index("ix_expense_record_payment_status", "expense_record", ["payment_status"], unique=False)
    op.create_index("ix_expense_record_saved_at", "expense_record", ["saved_at"], unique=False)
    op.create_index("ix_expense_record_user_id", "expense_record", ["user_id"], unique=False)
    op.create_index("ix_expense_user_saved_at", "expense_record", ["user_id", "saved_at"], unique=False)

    op.create_table(
        "export_job",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("export_type", sa.String(length=32), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_export_job_export_type", "export_job", ["export_type"], unique=False)
    op.create_index("ix_export_job_requested_at", "export_job", ["requested_at"], unique=False)
    op.create_index("ix_export_job_status", "export_job", ["status"], unique=False)
    op.create_index("ix_export_job_user_id", "export_job", ["user_id"], unique=False)
    op.create_index("ix_export_user_requested_at", "export_job", ["user_id", "requested_at"], unique=False)

    op.create_table(
        "extraction_job",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_extraction_job_document_id", "extraction_job", ["document_id"], unique=False)
    op.create_index("ix_extraction_job_job_type", "extraction_job", ["job_type"], unique=False)
    op.create_index("ix_extraction_job_queued_at", "extraction_job", ["queued_at"], unique=False)
    op.create_index("ix_extraction_job_status", "extraction_job", ["status"], unique=False)
    op.create_index("ix_extraction_job_user_id", "extraction_job", ["user_id"], unique=False)
    op.create_index(
        "ix_job_type_status_queued_at",
        "extraction_job",
        ["job_type", "status", "queued_at"],
        unique=False,
    )

    op.create_table(
        "merchant_profile",
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("canonical_name", sa.String(length=255), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False),
        sa.Column("last_category_label", sa.String(length=120), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("normalized_name", "user_id"),
        sa.UniqueConstraint("user_id", "normalized_name", name="uq_merchant_profile_user_name"),
    )


def downgrade() -> None:
    op.drop_table("merchant_profile")
    op.drop_index("ix_job_type_status_queued_at", table_name="extraction_job")
    op.drop_index("ix_extraction_job_user_id", table_name="extraction_job")
    op.drop_index("ix_extraction_job_status", table_name="extraction_job")
    op.drop_index("ix_extraction_job_queued_at", table_name="extraction_job")
    op.drop_index("ix_extraction_job_job_type", table_name="extraction_job")
    op.drop_index("ix_extraction_job_document_id", table_name="extraction_job")
    op.drop_table("extraction_job")
    op.drop_index("ix_export_user_requested_at", table_name="export_job")
    op.drop_index("ix_export_job_user_id", table_name="export_job")
    op.drop_index("ix_export_job_status", table_name="export_job")
    op.drop_index("ix_export_job_requested_at", table_name="export_job")
    op.drop_index("ix_export_job_export_type", table_name="export_job")
    op.drop_table("export_job")
    op.drop_index("ix_expense_user_saved_at", table_name="expense_record")
    op.drop_index("ix_expense_record_user_id", table_name="expense_record")
    op.drop_index("ix_expense_record_saved_at", table_name="expense_record")
    op.drop_index("ix_expense_record_payment_status", table_name="expense_record")
    op.drop_index("ix_expense_record_merchant_name", table_name="expense_record")
    op.drop_index("ix_expense_record_document_id", table_name="expense_record")
    op.drop_index("ix_expense_record_document_date", table_name="expense_record")
    op.drop_index("ix_expense_record_category_label", table_name="expense_record")
    op.drop_table("expense_record")
    op.drop_index("ix_extraction_draft_user_id", table_name="extraction_draft")
    op.drop_index("ix_extraction_draft_review_status", table_name="extraction_draft")
    op.drop_table("extraction_draft")
    op.drop_index("ix_document_user_status_uploaded_at", table_name="document")
    op.drop_index("ix_document_user_id", table_name="document")
    op.drop_index("ix_document_uploaded_at", table_name="document")
    op.drop_index("ix_document_status", table_name="document")
    op.drop_table("document")
    op.drop_index("ix_app_session_expires_at", table_name="app_session")
    op.drop_index("ix_app_session_user_id", table_name="app_session")
    op.drop_index("ix_app_session_token_hash", table_name="app_session")
    op.drop_table("app_session")
    op.drop_index("ix_app_user_email", table_name="app_user")
    op.drop_table("app_user")
