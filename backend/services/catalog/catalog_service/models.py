"""Tables of the ``catalog`` schema (SQLAlchemy Core). DDL lives in migrations/versions."""
from __future__ import annotations

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    Table,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from spm_common.organization_colors import color_table

metadata = MetaData(schema="catalog")
organization_colors = color_table(metadata)

# One row per issue. Indexed columns are derived from ``data`` (the normalized spm.products.v1 card)
# on every write — the card is the single source of truth, the columns are for filters and charts.
products = Table(
    "products",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("key", Text, nullable=False, unique=True),
    Column("isin", Text),
    Column("issuer_group", Text, nullable=False),
    Column("issuer", Text),
    Column("series", Text, nullable=False),
    Column("name", Text),
    Column("status", Text, nullable=False),
    Column("placement_date", Date),
    Column("maturity_date", Date),
    Column("tenor_years", Float),
    Column("product_type", Text, nullable=False),
    Column("subtype", Text),
    Column("asset_class", Text, nullable=False),
    Column("underlying_codes", ARRAY(Text), nullable=False, server_default="{}"),
    Column("protection_type", Text, nullable=False),
    Column("protection_level", Float),
    Column("investor_access", Text, nullable=False),
    Column("currency", Text),
    Column("legal_form", Text),
    Column("risk_rating", Integer),
    Column("target_yield_pa", Float),
    Column("moderate_pa", Float),
    Column("moderate_compound_pa", Float),
    Column("coupon_pa", Float),
    Column("issue_price_pct", Float),
    Column("autocall", Boolean),
    Column("issue_amount", Float),
    Column("placed_amount", Float),
    Column("tags", ARRAY(Text), nullable=False, server_default="{}"),
    Column("data", JSONB, nullable=False),
    Column("search_text", Text, nullable=False, server_default=""),
    Column("version", Integer, nullable=False, server_default="1"),
    Column("last_import_id", UUID(as_uuid=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("created_by", Text, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_by", Text, nullable=False),
    Column("deleted_at", DateTime(timezone=True)),
    Column("deleted_by", Text),
)

# Full history of every card: what changed, when, by whom and by which upload.
product_revisions = Table(
    "product_revisions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("product_id", UUID(as_uuid=True), ForeignKey("catalog.products.id", ondelete="CASCADE"), nullable=False),
    Column("version", Integer, nullable=False),
    Column("action", Text, nullable=False),  # create | update | delete | restore | edit
    Column("data", JSONB, nullable=False),
    Column("changes", JSONB),
    Column("import_id", UUID(as_uuid=True)),
    Column("changed_by", Text, nullable=False),
    Column("changed_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

imports = Table(
    "imports",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("created_by", Text, nullable=False),
    Column("created_by_id", Text, nullable=False),
    Column("channel", Text, nullable=False),  # ui | api
    Column("token_name", Text),
    Column("filename", Text),
    Column("source", Text),
    Column("as_of", Date),
    Column("mode", Text, nullable=False),
    Column("status", Text, nullable=False),  # queued | running | succeeded | partial | failed
    Column("task_run_id", UUID(as_uuid=True)),
    Column("total", Integer, nullable=False, server_default="0"),
    Column("created", Integer, nullable=False, server_default="0"),
    Column("updated", Integer, nullable=False, server_default="0"),
    Column("unchanged", Integer, nullable=False, server_default="0"),
    Column("errors", Integer, nullable=False, server_default="0"),
    Column("payload", JSONB, nullable=False),
    Column("result", JSONB),
    Column("started_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("error", Text),
)

documents = Table(
    "documents",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("product_id", UUID(as_uuid=True), ForeignKey("catalog.products.id", ondelete="CASCADE"), nullable=False),
    Column("kind", Text, nullable=False),
    Column("title", Text, nullable=False),
    Column("filename", Text, nullable=False),
    Column("content_type", Text, nullable=False),
    Column("size", BigInteger, nullable=False),
    Column("sha256", Text, nullable=False),
    Column("source_url", Text),
    Column("uploaded_by", Text, nullable=False),
    Column("uploaded_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

# Our own estimate of a competitor's product: theoretical value vs. the price the client pays.
valuations = Table(
    "valuations",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("product_id", UUID(as_uuid=True), ForeignKey("catalog.products.id", ondelete="CASCADE"), nullable=False),
    Column("valued_at", Date, nullable=False),
    Column("fair_value_pct", Float, nullable=False),
    Column("issue_price_pct", Float, nullable=False),
    Column("margin_pct", Float, nullable=False),
    Column("margin_pa", Float),
    Column("model", Text),
    Column("inputs", JSONB, nullable=False, server_default="{}"),
    Column("comment", Text),
    Column("created_by", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
