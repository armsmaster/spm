from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy import Column, DateTime, MetaData, Table, Text, create_engine, insert
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from spm_common.audit import AuditLog
from spm_common.auth import Principal, Role, effective_roles, get_principal
from spm_common.db import get_session
from spm_common.errors import AppError
from spm_common.organization_colors import color_router, color_table


@pytest.fixture(params=["catalog", "funds"])
def palette(request, monkeypatch):
    domain = request.param
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {domain: None}},
    )
    metadata = MetaData(schema=domain)
    cards = Table("cards", metadata, Column("org", Text), Column("deleted_at", DateTime))
    colors = color_table(metadata)
    metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(insert(cards), [{"org": name} for name in ("А", "А", "Б")])
        conn.exec_driver_sql("insert into cards values ('Удалена', CURRENT_TIMESTAMP)")

    app = FastAPI()
    app.state.settings = SimpleNamespace(service_name=domain)
    app.include_router(color_router(cards.c.org, colors))
    events = []
    monkeypatch.setattr(AuditLog, "record", lambda self, session, **event: events.append((self.service, event)))

    @app.exception_handler(AppError)
    async def handle_error(_, error):
        return JSONResponse({"detail": error.detail}, status_code=error.status_code)

    def session():
        with Session(engine) as db:
            yield db

    def login(role=Role.OPERATOR, access=domain):
        actor = Principal("1", "test", roles=effective_roles([role]), access=access)
        app.dependency_overrides[get_principal] = lambda: actor

    app.dependency_overrides[get_session] = session
    login()
    with TestClient(app) as client:
        yield client, login, domain, events
    engine.dispose()


URL = "/organization-colors"


def test_save_partial_patch_and_reset(palette):
    client, login, domain, events = palette
    assert client.get(URL).json() == [
        {"name": "А", "count": 2, "color": None}, {"name": "Б", "count": 1, "color": None},
    ]
    assert client.patch(URL, json={"changes": {"А": "#abcdef", "Б": "#123456"}}).status_code == 200
    assert client.patch(URL, json={"changes": {"А": "#ABCDEF"}}).status_code == 200
    assert len(events) == 2
    login(Role.ADMIN)
    assert client.patch(URL, json={"changes": {"А": None}}).status_code == 200
    assert events[-1][0] == domain
    assert events[-1][1]["changes"] == {"color": {"old": "#ABCDEF", "new": None}}
    login(Role.VIEWER)
    assert [r["color"] for r in client.get(URL).json()] == [None, "#123456"]


def test_domain_permissions_and_validation(palette):
    client, login, domain, events = palette
    body = {"changes": {"А": "#112233"}}
    login(Role.VIEWER)
    assert client.patch(URL, json=body).status_code == 403
    login(Role.OPERATOR, "funds" if domain == "catalog" else "catalog")
    assert client.patch(URL, json=body).status_code == 403
    login(Role.OPERATOR, "both")
    for value in ("#fff", "#00000000", "#12345Z", "red", 42):
        assert client.patch(URL, json={"changes": {"А": value}}).status_code == 422
    assert client.patch(URL, json={"changes": {"А": "#112233", "Удалена": None}}).status_code == 400
    assert not events
    assert client.get(URL).json()[0]["color"] is None
    assert client.patch(URL, json=body).status_code == 200
