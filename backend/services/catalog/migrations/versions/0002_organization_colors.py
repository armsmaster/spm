"""Persist organization color overrides separately from imported cards."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None
S = "catalog"


def upgrade() -> None:
    op.create_table(
        "organization_colors",
        sa.Column("name", sa.Text, primary_key=True),
        sa.Column("color", sa.Text),
        sa.Column("updated_by", sa.Text, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("color ~ '^#[0-9A-F]{6}$'", name="ck_organization_color_hex"),
        schema=S,
    )


def downgrade() -> None:
    op.drop_table("organization_colors", schema=S)
