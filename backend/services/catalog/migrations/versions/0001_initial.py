"""Catalog of structured products: cards, revisions, uploads, documents, valuations.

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
S = "catalog"


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text, nullable=False, unique=True),
        sa.Column("isin", sa.Text),
        sa.Column("issuer_group", sa.Text, nullable=False),
        sa.Column("issuer", sa.Text),
        sa.Column("series", sa.Text, nullable=False),
        sa.Column("name", sa.Text),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("placement_date", sa.Date),
        sa.Column("maturity_date", sa.Date),
        sa.Column("tenor_years", sa.Float),
        sa.Column("product_type", sa.Text, nullable=False),
        sa.Column("subtype", sa.Text),
        sa.Column("asset_class", sa.Text, nullable=False),
        sa.Column("underlying_codes", ARRAY(sa.Text), nullable=False, server_default="{}"),
        sa.Column("protection_type", sa.Text, nullable=False),
        sa.Column("protection_level", sa.Float),
        sa.Column("investor_access", sa.Text, nullable=False),
        sa.Column("currency", sa.Text),
        sa.Column("legal_form", sa.Text),
        sa.Column("risk_rating", sa.Integer),
        sa.Column("target_yield_pa", sa.Float),
        sa.Column("moderate_pa", sa.Float),
        sa.Column("moderate_compound_pa", sa.Float),
        sa.Column("coupon_pa", sa.Float),
        sa.Column("issue_price_pct", sa.Float),
        sa.Column("autocall", sa.Boolean),
        sa.Column("issue_amount", sa.Float),
        sa.Column("placed_amount", sa.Float),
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
    op.create_index("ix_products_isin", "products", ["isin"], schema=S)
    op.create_index("ix_products_issuer_type", "products", ["issuer_group", "product_type"], schema=S)
    op.create_index("ix_products_placement", "products", [sa.text("placement_date DESC NULLS LAST")], schema=S)
    op.create_index("ix_products_underlyings", "products", ["underlying_codes"], schema=S, postgresql_using="gin")
    op.create_index("ix_products_tags", "products", ["tags"], schema=S, postgresql_using="gin")

    op.create_table(
        "product_revisions",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey(f"{S}.products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("action", sa.Text, nullable=False),
        sa.Column("data", JSONB, nullable=False),
        sa.Column("changes", JSONB),
        sa.Column("import_id", UUID(as_uuid=True)),
        sa.Column("changed_by", sa.Text, nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        schema=S,
    )
    op.create_index("ix_revisions_product", "product_revisions", ["product_id", sa.text("version DESC")], schema=S)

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
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey(f"{S}.products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("filename", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("size", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.Text, nullable=False),
        sa.Column("source_url", sa.Text),
        sa.Column("uploaded_by", sa.Text, nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.UniqueConstraint("product_id", "sha256", name="uq_documents_product_file"),
        schema=S,
    )
    op.create_index("ix_documents_product", "documents", ["product_id"], schema=S)

    op.create_table(
        "valuations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey(f"{S}.products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("valued_at", sa.Date, nullable=False),
        sa.Column("fair_value_pct", sa.Float, nullable=False),
        sa.Column("issue_price_pct", sa.Float, nullable=False),
        sa.Column("margin_pct", sa.Float, nullable=False),
        sa.Column("margin_pa", sa.Float),
        sa.Column("model", sa.Text),
        sa.Column("inputs", JSONB, nullable=False, server_default="{}"),
        sa.Column("comment", sa.Text),
        sa.Column("created_by", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        schema=S,
    )
    op.create_index("ix_valuations_product", "valuations", ["product_id", sa.text("valued_at DESC")], schema=S)


def downgrade() -> None:
    for t in ("valuations", "documents", "imports", "product_revisions", "products"):
        op.drop_table(t, schema=S)
