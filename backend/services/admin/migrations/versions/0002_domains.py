"""Keep pre-existing automation and operator rights scoped to structured products."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("api_tokens", sa.Column("domain", sa.Text, nullable=False, server_default="catalog"), schema="auth")
    op.create_check_constraint("ck_token_domain", "api_tokens", "domain IN ('catalog','funds')", schema="auth")
    op.create_table(
        "operator_access",
        sa.Column("user_id", sa.Text, primary_key=True),
        sa.Column("access", sa.Text, nullable=False),
        sa.CheckConstraint("access IN ('catalog','funds','both','none')", name="ck_operator_access"),
        schema="auth",
    )
    # Business services read grants, only admin changes them.
    op.execute("REVOKE UPDATE ON auth.api_tokens FROM spm_catalog, spm_funds")
    op.execute("GRANT UPDATE (last_used_at) ON auth.api_tokens TO spm_catalog, spm_funds")


def downgrade() -> None:
    # A rollback must never turn funds credentials into catalog credentials.
    op.execute("UPDATE auth.api_tokens SET revoked_at = now(), revoked_by = 'migration' "
               "WHERE domain = 'funds' AND revoked_at IS NULL")
    op.drop_table("operator_access", schema="auth")
    op.drop_column("api_tokens", "domain", schema="auth")
