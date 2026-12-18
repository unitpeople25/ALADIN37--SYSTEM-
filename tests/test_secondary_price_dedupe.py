import json
from unittest.mock import patch

import pytest

import database.connection as db_connection
import pipeline
from database.models import init_database
from repositories.event_repository import EventRepository
from repositories.inbox_repository import InboxRepository
from repositories.listing_repository import ListingRepository


def _parse_payload(event) -> dict:
    payload = event["payload"]
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        return json.loads(payload)
    return {}


def _secondary_price_events(event_repo: EventRepository, listing_id: int) -> list:
    return [
        e for e in event_repo.history(listing_id)
        if e["event_type"] == "SECONDARY_PRICE_OBSERVED"
    ]


@pytest.fixture
def isolated_repos(monkeypatch, tmp_path):
    monkeypatch.setattr(db_connection, "DB_PATH", tmp_path / "test_aladin37.db")
    init_database()
    return ListingRepository(), EventRepository(), InboxRepository()


def test_fuzzy_duplicate_logs_secondary_price_once_and_suppresses_repeats(isolated_repos):
    listing_repo, event_repo, inbox_repo = isolated_repos

    initial_extraction = {
        "property_type": "Apartment",
        "city": "Santa Ponsa",
        "address": "Calle Ramon de Moncada 15",
        "price": 365000,
        "rooms": 1,
        "bathrooms": 1,
        "living_area": 50,
        "terrace": True,
        "sea_view": True,
        "year_built": None,
        "energy_certificate": None,
        "license": None,
        "features": ["renovated", "elevator", "south orientation"],
        "_source": "idealista",
    }
    email_dup_379k = {
        "property_type": "Apartment",
        "city": "Santa Ponsa",
        "address": "Calle Ramon de Moncada",
        "price": 379000,
        "rooms": 1,
        "bathrooms": 1,
        "living_area": 50,
        "terrace": True,
        "sea_view": True,
        "year_built": None,
        "energy_certificate": None,
        "license": None,
        "features": [],
        "_source": "email",
    }
    whatsapp_dup_379k = {**email_dup_379k, "_source": "whatsapp"}
    email_dup_375k = {**email_dup_379k, "price": 375000, "_source": "email"}

    with patch.object(pipeline.claude_parser, "extract", return_value=initial_extraction):
        res_1 = pipeline.process_raw_input(
            {"source": "idealista", "text": "Apartment Santa Ponsa 365000"},
            listing_repo, event_repo, inbox_repo,
        )

    listing_id = res_1["listing_id"]
    assert listing_id is not None
    assert len(listing_repo.all()) == 1
    assert float(listing_repo.get(listing_id)["price"]) == 365000.0
    assert _secondary_price_events(event_repo, listing_id) == []

    # First fuzzy duplicate (379,000, email) -> logs SECONDARY_PRICE_OBSERVED once
    with patch.object(pipeline.claude_parser, "extract", return_value=email_dup_379k):
        res_2 = pipeline.process_raw_input(
            {"source": "email", "text": "Apartment Santa Ponsa 379000 via email"},
            listing_repo, event_repo, inbox_repo,
        )

    assert res_2["status"] == "duplicate"
    assert res_2["listing_id"] == listing_id
    assert len(listing_repo.all()) == 1
    assert float(listing_repo.get(listing_id)["price"]) == 365000.0

    events_after_first = _secondary_price_events(event_repo, listing_id)
    assert len(events_after_first) == 1
    p1 = _parse_payload(events_after_first[0])
    assert float(p1["observed_price"]) == 379000.0
    assert p1["source"] == "email"

    # Repeat same price + same source -> suppressed
    with patch.object(pipeline.claude_parser, "extract", return_value=email_dup_379k):
        res_3 = pipeline.process_raw_input(
            {"source": "email", "text": "Apartment Santa Ponsa 379000 email repeat"},
            listing_repo, event_repo, inbox_repo,
        )

    assert res_3["status"] == "duplicate"
    assert len(listing_repo.all()) == 1
    assert float(listing_repo.get(listing_id)["price"]) == 365000.0
    assert len(_secondary_price_events(event_repo, listing_id)) == 1

    # Same price, different source -> logs new event
    with patch.object(pipeline.claude_parser, "extract", return_value=whatsapp_dup_379k):
        res_4 = pipeline.process_raw_input(
            {"source": "whatsapp", "text": "Apartment Santa Ponsa 379000 via whatsapp"},
            listing_repo, event_repo, inbox_repo,
        )

    assert res_4["status"] == "duplicate"
    assert len(_secondary_price_events(event_repo, listing_id)) == 2

    # Different price, same source -> logs new event
    with patch.object(pipeline.claude_parser, "extract", return_value=email_dup_375k):
        res_5 = pipeline.process_raw_input(
            {"source": "email", "text": "Apartment Santa Ponsa 375000 via email"},
            listing_repo, event_repo, inbox_repo,
        )

    assert res_5["status"] == "duplicate"
    assert len(listing_repo.all()) == 1
    assert float(listing_repo.get(listing_id)["price"]) == 365000.0
    assert len(_secondary_price_events(event_repo, listing_id)) == 3
