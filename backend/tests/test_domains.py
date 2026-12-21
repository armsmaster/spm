import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from admin_service.tokens_api import TokenCreate, cap_user_tokens
from spm_common import tokens
from spm_common.auth import AUTH_TOKEN, Principal, Role, effective_roles, require_operator, require_viewer


def client(service, role, access=None):
    app = FastAPI()
    app.state.settings = SimpleNamespace(service_name=service)
    app.state.db = MagicMock()
    app.state.db.session.return_value.__enter__.return_value.scalar.return_value = access
    principal = Principal("user", "test", roles=effective_roles([role]))
    app.state.token_verifier = SimpleNamespace(verify=lambda token: principal)

    @app.get("/cards")
    def read(user=Depends(require_viewer)):
        return sorted(user.write_domains)

    @app.post("/cards")
    def write(user=Depends(require_operator)):
        return user.username

    return TestClient(app, headers={"Authorization": "Bearer session"})


@pytest.mark.parametrize("role,access,writes", [
    (Role.VIEWER, None, []),
    (Role.OPERATOR, None, ["catalog"]),
    (Role.OPERATOR, "none", []),
    (Role.OPERATOR, "catalog", ["catalog"]),
    (Role.OPERATOR, "funds", ["funds"]),
    (Role.OPERATOR, "both", ["catalog", "funds"]),
    (Role.ADMIN, None, ["catalog", "funds"]),
])
def test_session_permissions(role, access, writes):
    for service in ["funds", "catalog"]:
        api = client(service, role, access)
        assert api.get("/cards").json() == writes
        assert api.post("/cards").status_code == (200 if service in writes else 403)


@pytest.mark.parametrize("domain", ["funds", "catalog"])
def test_personal_token_restricted_even_on_reads(monkeypatch, domain):
    principal = Principal("user", "test", roles=effective_roles([Role.OPERATOR]),
                          auth_method=AUTH_TOKEN, token_domain=domain)
    monkeypatch.setattr(tokens, "verify_access_token", lambda db, token: principal)
    for service in ["funds", "catalog"]:
        api = client(service, Role.ADMIN)
        api.headers["Authorization"] = "Bearer " + tokens.TOKEN_PREFIX + "test"
        assert api.get("/cards").status_code == (200 if service == domain else 403)
        assert api.post("/cards").status_code == (200 if service == domain else 403)


def test_existing_tokens_only_lose_permissions():
    assert TokenCreate(name="legacy").domain == "catalog"
    engine = create_engine("sqlite://", execution_options={"schema_translate_map": {"auth": None}})
    table = tokens.api_tokens
    table.create(engine)
    with Session(engine) as session:
        for domain in ("catalog", "funds"):
            session.execute(table.insert().values(
                id=uuid.uuid4(), user_id="owner", name=domain, username="operator", prefix="prefix",
                token_hash=domain, domain=domain, role=Role.OPERATOR.value, created_at=datetime.now(timezone.utc),
            ))
        assert cap_user_tokens(session, "owner", Role.OPERATOR, "funds") == 1
        assert cap_user_tokens(session, "owner", Role.ADMIN) == 0
        assert dict(session.execute(select(table.c.domain, table.c.role)).all()) == {
            "catalog": Role.VIEWER.value, "funds": Role.OPERATOR.value,
        }
        assert cap_user_tokens(session, "owner", Role.VIEWER) == 1
