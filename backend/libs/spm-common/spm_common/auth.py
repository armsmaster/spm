"""Authentication for FastAPI: Keycloak access tokens (UI sessions) and personal access tokens (automation).

* ``Authorization: Bearer <JWT>``          — short-lived Keycloak token of an interactive session;
* ``Authorization: Bearer spm_pat_...``    — personal access token created by the user in the UI
  (see ``spm_common.tokens``); its role is capped at "operator" and is fixed in the token row.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Literal

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .logging import user_var

log = logging.getLogger(__name__)


class Role(str, Enum):
    VIEWER = "spm-viewer"
    OPERATOR = "spm-operator"
    ADMIN = "spm-admin"

    @property
    def title(self) -> str:
        return {Role.VIEWER: "Просмотр", Role.OPERATOR: "Оператор", Role.ADMIN: "Администратор"}[self]


# Admin ⊃ Operator ⊃ Viewer (mirrors Keycloak composite roles).
_IMPLIED = {
    Role.ADMIN: {Role.ADMIN, Role.OPERATOR, Role.VIEWER},
    Role.OPERATOR: {Role.OPERATOR, Role.VIEWER},
    Role.VIEWER: {Role.VIEWER},
}

Domain = Literal["catalog", "funds"]
Access = Literal["catalog", "funds", "both"]
DOMAINS = frozenset({"catalog", "funds"})


def writable_domains(role: Role | None, access: str | None = None) -> frozenset[str]:
    if role == Role.ADMIN:
        return DOMAINS
    if role != Role.OPERATOR:
        return frozenset()
    if access == "both":
        return DOMAINS
    # An operator without an explicit grant predates the funds module.
    return DOMAINS.intersection({access or "catalog"})


AUTH_SESSION = "session"
AUTH_TOKEN = "token"


def effective_roles(raw: list[str] | set[str]) -> frozenset[Role]:
    out: set[Role] = set()
    for r in raw:
        try:
            out |= _IMPLIED[Role(r)]
        except ValueError:
            continue
    return frozenset(out)


@dataclass(frozen=True)
class Principal:
    sub: str
    username: str
    name: str = ""
    email: str = ""
    roles: frozenset[Role] = field(default_factory=frozenset)
    auth_method: str = AUTH_SESSION
    token_id: str | None = None
    token_name: str | None = None
    token_domain: str | None = None
    access: str | None = None

    @property
    def write_domains(self) -> frozenset[str]:
        return writable_domains(self.primary_role, self.token_domain or self.access)

    def has(self, role: Role) -> bool:
        return role in self.roles

    @property
    def primary_role(self) -> Role | None:
        for r in (Role.ADMIN, Role.OPERATOR, Role.VIEWER):
            if r in self.roles:
                return r
        return None

    @property
    def via_token(self) -> bool:
        return self.auth_method == AUTH_TOKEN


SYSTEM = Principal(sub="system", username="system", name="Система")


class TokenVerifier:
    def __init__(self, issuer: str, jwks_url: str, audience: str):
        self.issuer = issuer
        self.audience = audience
        self._jwks = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=600, timeout=5)

    def verify(self, token: str) -> Principal:
        signing_key = self._jwks.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            audience=self.audience,
            issuer=self.issuer,
            leeway=30,
            options={"require": ["exp", "iat", "sub"]},
        )
        return Principal(
            sub=claims["sub"],
            username=claims.get("preferred_username", claims["sub"]),
            name=claims.get("name", ""),
            email=claims.get("email", ""),
            roles=effective_roles(claims.get("realm_access", {}).get("roles", [])),
        )


_bearer = HTTPBearer(auto_error=False)


def get_principal(
    request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer)
) -> Principal:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Требуется авторизация")
    from .tokens import TOKEN_PREFIX, verify_access_token  # local import: tokens imports this module

    if creds.credentials.startswith(TOKEN_PREFIX):
        principal = verify_access_token(request.app.state.db, creds.credentials)
        if principal is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Токен доступа недействителен, отозван или истёк")
    else:
        verifier: TokenVerifier = request.app.state.token_verifier
        try:
            principal = verifier.verify(creds.credentials)
        except jwt.PyJWKClientError as exc:
            log.error("Cannot fetch Keycloak signing keys: %s", exc)
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Сервис авторизации недоступен") from None
        except jwt.InvalidTokenError as exc:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Недействительный токен: {exc}") from None
    service = request.app.state.settings.service_name
    if principal.token_domain and service != "admin" and principal.token_domain != service:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Токен выпущен для другого направления")
    if not principal.via_token and principal.primary_role == Role.OPERATOR:
        from .tokens import operator_access
        from sqlalchemy import select

        with request.app.state.db.session() as session:
            access = session.scalar(
                select(operator_access.c.access).where(operator_access.c.user_id == principal.sub)
            )
        principal = replace(principal, access=access)
    user_var.set(principal.username)
    request.state.principal = principal
    return principal


def require_role(role: Role):
    def dependency(request: Request, principal: Principal = Depends(get_principal)) -> Principal:
        service = request.app.state.settings.service_name
        if role == Role.OPERATOR and service != "admin" and service not in principal.write_domains:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Нет прав на изменение данных этого направления")
        if not principal.has(role):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Недостаточно прав: нужна роль «{role.title}»")
        return principal

    return dependency


def require_session(principal: Principal = Depends(get_principal)) -> Principal:
    """Only an interactive UI session: personal access tokens cannot manage tokens or users."""
    if principal.via_token:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Действие доступно только из интерфейса, не по токену доступа")
    return principal


require_viewer = require_role(Role.VIEWER)
require_operator = require_role(Role.OPERATOR)
require_admin = require_role(Role.ADMIN)
