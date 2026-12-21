"""Catalog of mutual funds: cards, period figures, revisions, uploads, documents.

Revision ID: 0001
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

NOW = sa.text("now()")
S = "funds"


def upgrade() -> None:
    op.create_table(
        "funds",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text, nullable=False, unique=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("name_key", sa.Text, nullable=False),
        sa.Column("management_company", sa.Text, nullable=False),
        sa.Column("fund_type", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("investor_access", sa.Text, nullable=False),
        sa.Column("asset_class", sa.Text, nullable=False),
        sa.Column("management_style", sa.Text),
        sa.Column("specialization", sa.Text),
        sa.Column("geography", sa.Text),
        sa.Column("payout_policy", sa.Text, nullable=False),
        sa.Column("isin", sa.Text),
        sa.Column("ticker", sa.Text),
        sa.Column("reg_number", sa.Text),
        sa.Column("investfunds_id", sa.Integer),
        sa.Column("inception_date", sa.Date),
        sa.Column("currency", sa.Text),
        sa.Column("as_of", sa.Date),
        sa.Column("nav_mln", sa.Float),
        sa.Column("nav_rank", sa.Integer),
        sa.Column("unit_price", sa.Float),
        sa.Column("management_fee_pct", sa.Float),
        sa.Column("infrastructure_fee_pct", sa.Float),
        sa.Column("other_fee_pct", sa.Float),
        sa.Column("ter_pct", sa.Float),
        sa.Column("uk_link_status", sa.Text),
        sa.Column("tags", ARRAY(sa.Text), nullable=False, server_default="{}"),
        sa.Column("data", JSONB, nullable=False),
        sa.Column("search_text", sa.Text, nullable=False, server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("last_import_id", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("created_by", sa.Text, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("updated_by", sa.Text, nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", sa.Text),
        schema=S,
    )
    op.create_index("ix_funds_name_key", "funds", ["name_key"], schema=S)
    op.create_index("ix_funds_investfunds", "funds", ["investfunds_id"], schema=S)
    op.create_index("ix_funds_isin", "funds", ["isin"], schema=S)
    op.create_index("ix_funds_company_class", "funds", ["management_company", "asset_class"], schema=S)
    op.create_index("ix_funds_nav", "funds", [sa.text("nav_mln DESC NULLS LAST")], schema=S)
    op.create_index("ix_funds_tags", "funds", ["tags"], schema=S, postgresql_using="gin")

    op.create_table(
        "fund_periods",
        sa.Column("fund_id", UUID(as_uuid=True), sa.ForeignKey(f"{S}.funds.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("code", sa.Text, primary_key=True),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("year", sa.Integer),
        sa.Column("quarter", sa.Integer),
        sa.Column("months", sa.Integer),
        sa.Column("start_date", sa.Date),
        sa.Column("end_date", sa.Date),
        sa.Column("partial", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("nav_start_mln", sa.Float),
        sa.Column("nav_end_mln", sa.Float),
        sa.Column("flow_mln", sa.Float),
        sa.Column("return_unit_pct", sa.Float),
        sa.Column("payouts_pct", sa.Float),
        sa.Column("return_total_pct", sa.Float),
        sa.Column("payouts_mln", sa.Float),
        sa.Column("profit_mln", sa.Float),
        schema=S,
    )
    op.create_index("ix_fund_periods_code", "fund_periods", ["code"], schema=S)

    op.create_table(
        "fund_revisions",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("fund_id", UUID(as_uuid=True), sa.ForeignKey(f"{S}.funds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("action", sa.Text, nullable=False),
        sa.Column("data", JSONB, nullable=False),
        sa.Column("changes", JSONB),
        sa.Column("import_id", UUID(as_uuid=True)),
        sa.Column("changed_by", sa.Text, nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        schema=S,
    )
    op.create_index("ix_revisions_fund", "fund_revisions", ["fund_id", sa.text("version DESC")], schema=S)

    op.create_table(
        "imports",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("created_by", sa.Text, nullable=False),
        sa.Column("created_by_id", sa.Text, nullable=False),
        sa.Column("channel", sa.Text, nullable=False),
        sa.Column("token_name", sa.Text),
        sa.Column("filename", sa.Text),
        sa.Column("source", sa.Text),
        sa.Column("as_of", sa.Date),
        sa.Column("mode", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("task_run_id", UUID(as_uuid=True)),
        sa.Column("total", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created", sa.Integer, nullable=False, server_default="0"),
        sa.Column("updated", sa.Integer, nullable=False, server_default="0"),
        sa.Column("unchanged", sa.Integer, nullable=False, server_default="0"),
        sa.Column("errors", sa.Integer, nullable=False, server_default="0"),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("result", JSONB),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text),
        sa.CheckConstraint("status IN ('queued','running','succeeded','partial','failed')", name="ck_imports_status"),
        schema=S,
    )
    op.create_index("ix_imports_created", "imports", [sa.text("created_at DESC")], schema=S)

    op.create_table(
        "documents",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("fund_id", UUID(as_uuid=True), sa.ForeignKey(f"{S}.funds.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("filename", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("size", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.Text, nullable=False),
        sa.Column("source_url", sa.Text),
        sa.Column("uploaded_by", sa.Text, nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.UniqueConstraint("fund_id", "sha256", name="uq_documents_fund_file"),
        schema=S,
    )
    op.create_index("ix_documents_fund", "documents", ["fund_id"], schema=S)


def downgrade() -> None:
    for t in ("documents", "imports", "fund_revisions", "fund_periods", "funds"):
        op.drop_table(t, schema=S)
