"""Personal access tokens (PAT) for automation: ``Authorization: Bearer spm_pat_<random>``.

* tokens are created and revoked in the admin service (UI «Токены доступа»); the table
  ``auth.api_tokens`` belongs to the admin service, business services may read it and update last_used_at;
* only the SHA-256 of a token is stored — the token itself is shown to the user once;
* a token carries a fixed role: «Просмотр» (read) or «Оператор» (read + upload), never «Администратор».
  When an administrator lowers the user's role the token role is lowered too; blocking the user revokes tokens.
"""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import Column, DateTime, MetaData, Table, Text, or_, select, update
from sqlalchemy.dialects.postgresql import UUID

from .auth import AUTH_TOKEN, Principal, effective_roles

log = logging.getLogger(__name__)

TOKEN_PREFIX = "spm_pat_"
# last_used_at is refreshed at most once per this interval (no write on every request)
_TOUCH_INTERVAL = timedelta(minutes=1)

metadata = MetaData(schema="auth")

operator_access = Table(
    "operator_access", metadata,
    Column("user_id", Text, primary_key=True),
    Column("access", Text, nullable=False),
)

api_tokens = Table(
    "api_tokens",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("user_id", Text, nullable=False),
    Column("username", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("prefix", Text, nullable=False),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("role", Text, nullable=False),
    Column("domain", Text, nullable=False, server_default="catalog"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True)),
    Column("last_used_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    Column("revoked_by", Text),
)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def display_prefix(token: str) -> str:
    return token[: len(TOKEN_PREFIX) + 6]


def verify_access_token(db, token: str) -> Principal | None:
    """Principal of a valid token, or None (unknown, revoked or expired)."""
    now = datetime.now(timezone.utc)
    with db.session() as s:
        row = s.execute(
            select(api_tokens).where(
                api_tokens.c.token_hash == hash_token(token),
                api_tokens.c.revoked_at.is_(None),
                or_(api_tokens.c.expires_at.is_(None), api_tokens.c.expires_at > now),
            )
        ).mappings().first()
        if row is None:
            return None
        if row["last_used_at"] is None or row["last_used_at"] < now - _TOUCH_INTERVAL:
            try:
                s.execute(update(api_tokens).where(api_tokens.c.id == row["id"]).values(last_used_at=now))
                s.commit()
            except Exception:  # bookkeeping only: never fail the request because of it
                log.warning("Cannot update last_used_at of token %s", row["id"], exc_info=True)
    return Principal(
        sub=row["user_id"],
        username=row["username"],
        name=row["username"],
        roles=effective_roles([row["role"]]),
        auth_method=AUTH_TOKEN,
        token_id=str(row["id"]),
        token_name=row["name"],
        token_domain=row["domain"],
    )
