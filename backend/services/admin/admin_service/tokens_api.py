"""Personal access tokens: users create them in the UI and use them for automation
(reading products through the API, uploading new issues).

The token is returned ONCE on creation; only its SHA-256 is stored (``auth.api_tokens``).
Management requires an interactive session: a token cannot create or revoke tokens.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Domain, Principal, Role, require_session, writable_domains
from spm_common.db import get_session
from spm_common.errors import Conflict, Forbidden, NotFound
from spm_common.tokens import api_tokens, display_prefix, hash_token, new_token

router = APIRouter(tags=["tokens"])
audit = AuditLog("admin")

SCOPE_ROLES = {"read": Role.VIEWER, "write": Role.OPERATOR}
ROLE_SCOPES = {Role.VIEWER.value: "read", Role.OPERATOR.value: "write"}
MAX_ACTIVE_TOKENS = 20


class TokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    domain: Domain = "catalog"
    scope: str = Field("read", pattern="^(read|write)$", description="read — чтение данных; write — чтение и изменение данных")
    expires_in_days: int | None = Field(90, ge=1, le=730, description="Срок действия, дней; null — бессрочно")


class TokenOut(BaseModel):
    id: uuid.UUID
    name: str
    prefix: str
    scope: str
    domain: Domain
    user_id: str
    username: str
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    revoked_by: str | None
    status: str  # active | expired | revoked


class TokenCreatedOut(BaseModel):
    token: str
    info: TokenOut


def _out(row) -> TokenOut:
    now = datetime.now(timezone.utc)
    status = "revoked" if row["revoked_at"] else ("expired" if row["expires_at"] and row["expires_at"] <= now else "active")
    return TokenOut(
        id=row["id"], domain=row["domain"], name=row["name"], prefix=row["prefix"], scope=ROLE_SCOPES.get(row["role"], "read"),
        user_id=row["user_id"], username=row["username"], created_at=row["created_at"], expires_at=row["expires_at"],
        last_used_at=row["last_used_at"], revoked_at=row["revoked_at"], revoked_by=row["revoked_by"], status=status,
    )


@router.get("/tokens", response_model=list[TokenOut])
def list_tokens(
    all_users: bool = Query(False, alias="all", description="Все пользователи (только администратор)"),
    include_inactive: bool = False,
    session: Session = Depends(get_session),
    user: Principal = Depends(require_session),
):
    conds = []
    if all_users:
        if not user.has(Role.ADMIN):
            raise Forbidden("Токены всех пользователей видит только администратор")
    else:
        conds.append(api_tokens.c.user_id == user.sub)
    if not include_inactive:
        conds.append(api_tokens.c.revoked_at.is_(None))
    rows = session.execute(select(api_tokens).where(*conds).order_by(api_tokens.c.created_at.desc())).mappings()
    return [_out(r) for r in rows]


@router.post("/tokens", response_model=TokenCreatedOut, status_code=201)
def create_token(data: TokenCreate, session: Session = Depends(get_session), user: Principal = Depends(require_session)):
    role = SCOPE_ROLES[data.scope]
    if not user.has(role):
        raise Forbidden("Токен на загрузку данных может выпустить только пользователь с ролью «Оператор» или «Администратор»")
    if data.scope == "write" and data.domain not in user.write_domains:
        raise Forbidden("Нет прав на изменение данных этого направления")
    active = session.scalar(
        select(func.count()).select_from(api_tokens).where(api_tokens.c.user_id == user.sub, api_tokens.c.revoked_at.is_(None))
    )
    if (active or 0) >= MAX_ACTIVE_TOKENS:
        raise Conflict(f"У вас уже {MAX_ACTIVE_TOKENS} действующих токенов — отзовите ненужные")
    token = new_token()
    now = datetime.now(timezone.utc)
    token_id = uuid.uuid4()
    expires = now + timedelta(days=data.expires_in_days) if data.expires_in_days else None
    session.execute(
        insert(api_tokens).values(
            id=token_id, user_id=user.sub, username=user.username, name=data.name.strip(), prefix=display_prefix(token),
            token_hash=hash_token(token), role=role.value, domain=data.domain, created_at=now, expires_at=expires,
        )
    )
    audit.record(
        session, actor=user, entity_type="api_token", entity_id=str(token_id), action="token_create",
        summary=f"Выпущен токен доступа «{data.name.strip()}» ({'чтение и загрузка' if data.scope == 'write' else 'чтение'}, "
                f"{'до ' + expires.strftime('%Y-%m-%d') if expires else 'бессрочно'})",
        changes={"domain": {"old": None, "new": data.domain}, "name": {"old": None, "new": data.name.strip()}, "scope": {"old": None, "new": data.scope},
                 "expires_at": {"old": None, "new": expires.isoformat() if expires else None}},
    )
    session.commit()
    row = session.execute(select(api_tokens).where(api_tokens.c.id == token_id)).mappings().one()
    return TokenCreatedOut(token=token, info=_out(row))


@router.delete("/tokens/{token_id}", response_model=TokenOut)
def revoke_token(token_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_session)):
    row = session.execute(select(api_tokens).where(api_tokens.c.id == token_id)).mappings().first()
    if not row:
        raise NotFound("Токен не найден")
    if row["user_id"] != user.sub and not user.has(Role.ADMIN):
        raise Forbidden("Можно отозвать только свой токен")
    if row["revoked_at"] is None:
        session.execute(
            update(api_tokens).where(api_tokens.c.id == token_id).values(revoked_at=func.now(), revoked_by=user.username)
        )
        owner = "" if row["user_id"] == user.sub else f" пользователя {row['username']}"
        audit.record(
            session, actor=user, entity_type="api_token", entity_id=str(token_id), action="token_revoke",
            summary=f"Отозван токен доступа «{row['name']}»{owner}",
        )
        session.commit()
    row = session.execute(select(api_tokens).where(api_tokens.c.id == token_id)).mappings().one()
    return _out(row)


# ---- used by user management (same transaction as the user change) ----
def cap_user_tokens(session: Session, user_id: str, role: Role, access: str | None = None) -> int:
    """Downgrade write tokens outside the new grant. Never auto-upgrade them."""
    res = session.execute(
        update(api_tokens)
        .where(api_tokens.c.user_id == user_id, api_tokens.c.revoked_at.is_(None), api_tokens.c.role != Role.VIEWER.value,
               api_tokens.c.domain.not_in(writable_domains(role, access)))
        .values(role=Role.VIEWER.value)
    )
    return res.rowcount or 0


def revoke_user_tokens(session: Session, user_id: str, by: str) -> int:
    res = session.execute(
        update(api_tokens)
        .where(api_tokens.c.user_id == user_id, api_tokens.c.revoked_at.is_(None))
        .values(revoked_at=func.now(), revoked_by=by)
    )
    return res.rowcount or 0
