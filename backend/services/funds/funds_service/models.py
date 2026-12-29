"""Tables of the ``funds`` schema (SQLAlchemy Core). DDL lives in migrations/versions."""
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

metadata = MetaData(schema="funds")
organization_colors = color_table(metadata)

# One row per fund. Indexed columns are derived from ``data`` (the normalized pfm.funds.v1 card)
# on every write – the card is the single source of truth, the columns are for filters, sorting and charts.
funds = Table(
    "funds",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("key", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("name_key", Text, nullable=False),  # normalized «УК|название» for matching uploads
    Column("management_company", Text, nullable=False),
    Column("fund_type", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("investor_access", Text, nullable=False),
    Column("asset_class", Text, nullable=False),
    Column("management_style", Text),
    Column("specialization", Text),
    Column("geography", Text),
    Column("payout_policy", Text, nullable=False),
    Column("isin", Text),
    Column("ticker", Text),
    Column("reg_number", Text),
    Column("investfunds_id", Integer),
    Column("inception_date", Date),
    Column("currency", Text),
    Column("as_of", Date),
    Column("nav_mln", Float),
    Column("nav_rank", Integer),
    Column("unit_price", Float),
    Column("management_fee_pct", Float),
    Column("infrastructure_fee_pct", Float),
    Column("other_fee_pct", Float),
    Column("ter_pct", Float),
    Column("uk_link_status", Text),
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

# Figures of every period of every fund, derived from ``funds.data -> periods`` on each write
# (deleted and re-inserted with the card): sorting the catalog by a period figure, quarterly charts.
fund_periods = Table(
    "fund_periods",
    metadata,
    Column("fund_id", UUID(as_uuid=True), ForeignKey("funds.funds.id", ondelete="CASCADE"), primary_key=True),
    Column("code", Text, primary_key=True),
    Column("kind", Text, nullable=False),  # quarter | year | month | trailing | inception
    Column("year", Integer),
    Column("quarter", Integer),
    Column("months", Integer),
    Column("start_date", Date),
    Column("end_date", Date),
    Column("partial", Boolean, nullable=False, server_default="false"),
    Column("nav_start_mln", Float),
    Column("nav_end_mln", Float),
    Column("flow_mln", Float),
    Column("return_unit_pct", Float),
    Column("payouts_pct", Float),
    # given figure, or the unit return for a fund without payouts (the two are equal by definition)
    Column("return_total_pct", Float),
    Column("payouts_mln", Float),
    Column("profit_mln", Float),
)

# Full history of every card: what changed, when, by whom and by which upload.
fund_revisions = Table(
    "fund_revisions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("fund_id", UUID(as_uuid=True), ForeignKey("funds.funds.id", ondelete="CASCADE"), nullable=False),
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
    Column("fund_id", UUID(as_uuid=True), ForeignKey("funds.funds.id", ondelete="CASCADE"), nullable=False),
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
