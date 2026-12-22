import uuid

import pytest

from funds_service import importer
from funds_service.import_format import EXAMPLE
from funds_service.normalize import card_json, columns
from funds_service.schemas import FundIn, ImportIn


@pytest.fixture
def stored(monkeypatch):
    card = FundIn.model_validate(EXAMPLE["funds"][0])
    row = dict(columns(card), id=uuid.uuid4(), data=card_json(card), deleted_at=None)
    monkeypatch.setattr(importer, "_prefetch", lambda *args, **kwargs: [row])
    return row


def test_merge_by_id_preserves_old_periods_and_metrics(stored):
    patch = {"investfunds_id": stored["investfunds_id"], "periods": {
        "2026": {"flow_mln": 10}, "2026-Q4": {"flow_mln": 1},
    }}
    upload = dict(EXAMPLE, mode="merge", funds=[patch])
    result, = importer.evaluate(None, upload)
    assert result.action == "update" and result.fund_id == stored["id"]
    assert result.public()["removed_periods"] == []
    periods = result.data["periods"]
    assert set(periods) == set(stored["data"]["periods"]) | {"2026-Q4"}
    assert periods["2026"] == dict(stored["data"]["periods"]["2026"], flow_mln=10)
    stored["data"] = result.data
    assert importer.preview(None, ImportIn.model_validate(upload))["unchanged"] == 1


def test_replacement_preview_lists_loss_per_valid_card(stored):
    partial = dict(EXAMPLE["funds"][0], periods={"2026": {"flow_mln": 10}})
    upload = ImportIn.model_validate(dict(EXAMPLE, mode="upsert", funds=[partial, {}]))
    preview = importer.preview(None, upload)
    assert preview["updated"] == preview["errors"] == 1
    valid, invalid = preview["items"]
    assert set(valid["removed_periods"]) == set(stored["data"]["periods"]) - {"2026"}
    assert invalid["removed_periods"] == []


@pytest.mark.parametrize("mode", ["merge", "upsert"])
@pytest.mark.parametrize("change", [
    {"fund_type": "exchange"}, {"investfunds_id": 6073},
    {"investfunds_id": 6073, "fund_type": "exchange"},
])
def test_name_alone_does_not_merge_different_funds(stored, mode, change):
    raw = {k: stored["data"][k] for k in ("name", "management_company", "classification", "fund_type")}
    result, = importer.evaluate(None, {"mode": mode, "funds": [{**raw, **change}]})
    assert result.action == "create" and result.existing is None


def test_matching_name_and_type_still_find_card_without_number(stored):
    raw = {k: stored["data"][k] for k in ("name", "management_company")}
    result, = importer.evaluate(None, {"mode": "merge", "funds": [dict(raw, fund_type="ОПИФ")]})
    assert result.action == "unchanged" and result.fund_id == stored["id"]


def test_ambiguous_name_without_identifier_is_an_error(stored, monkeypatch):
    other = dict(stored, id=uuid.uuid4(), key="investfunds:6073", investfunds_id=6073,
                 data=dict(stored["data"], fund_type="exchange", investfunds_id=6073))
    monkeypatch.setattr(importer, "_prefetch", lambda *args, **kwargs: [stored, other])
    raw = {k: stored["data"][k] for k in ("name", "management_company")}
    a, b = importer.evaluate(None, {"mode": "merge", "funds": [raw, dict(raw, fund_type="БПИФ")]})
    assert a.action == "error" and "несколько фондов" in a.errors[0]["msg"]
    assert b.fund_id == other["id"]


def test_inconsistent_legacy_card_requires_review(stored):
    stored["investfunds_id"] = 6073
    result, = importer.evaluate(None, {"mode": "merge", "funds": [{"key": stored["key"]}]})
    assert result.action == "error" and "историю" in result.errors[0]["msg"]
