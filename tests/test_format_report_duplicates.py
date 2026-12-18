import pipeline


def test_format_report_fuzzy_duplicate_renders_positive_price_delta():
    result = {
        "status": "duplicate",
        "listing_id": 1,
        "match_type": "fuzzy",
        "identity_score": 80.0,
        "price_observation": {
            "anchored_price": 365000.0,
            "observed_price": 379000.0,
            "delta": 14000.0,
            "delta_pct": 3.84,
            "source": "email",
            "price_updated": False,
        },
    }

    report = pipeline.format_report(result)
    lines = report.splitlines()

    assert lines[0] == "Duplikat erkannt (Listing #1, Match: fuzzy)"
    assert len(lines) == 2
    assert "Zweitpreis via email:" in lines[1]
    assert "379.000 €" in lines[1]
    assert "Anker 365.000 €" in lines[1]
    assert "+14.000 €" in lines[1]
    assert "+3.84%" in lines[1]


def test_format_report_fuzzy_duplicate_computes_negative_delta_without_optional_fields():
    result = {
        "status": "duplicate",
        "listing_id": 7,
        "match_type": "fuzzy",
        "price_observation": {
            "anchored_price": 400000.0,
            "observed_price": 388000.0,
        },
    }

    report = pipeline.format_report(result)
    lines = report.splitlines()

    assert lines[0] == "Duplikat erkannt (Listing #7, Match: fuzzy)"
    assert len(lines) == 2
    assert lines[1].startswith("  Zweitpreis:")
    assert "via " not in lines[1]
    assert "388.000 €" in lines[1]
    assert "Anker 400.000 €" in lines[1]
    assert "-12.000 €" in lines[1]


def test_format_report_duplicate_falls_back_when_price_observation_absent():
    for result in (
        {"status": "duplicate", "listing_id": 1, "match_type": "exact_hash"},
        {"status": "duplicate", "listing_id": 1, "match_type": "fuzzy", "price_observation": None},
        {"status": "duplicate", "listing_id": 1, "match_type": "fuzzy", "price_observation": {}},
    ):
        report = pipeline.format_report(result)
        assert report == f"Duplikat erkannt (Listing #1, Match: {result['match_type']})"
        assert "Zweitpreis" not in report

import pytest


def test_format_report_fuzzy_duplicate_zero_delta():
    result = {
        "status": "duplicate",
        "listing_id": 12,
        "match_type": "fuzzy",
        "price_observation": {
            "anchored_price": 350000.0,
            "observed_price": 350000.0,
            "delta": 0.0,
            "delta_pct": 0.0,
            "source": "portal",
            "price_updated": False,
        },
    }

    report = pipeline.format_report(result)
    lines = report.splitlines()

    assert lines[0] == "Duplikat erkannt (Listing #12, Match: fuzzy)"
    assert len(lines) == 2
    assert "Zweitpreis via portal:" in lines[1]
    assert "350.000 €" in lines[1]
    assert "0,00%" in lines[1] or "0.00%" in lines[1] or "0%" in lines[1]


@pytest.mark.parametrize(
    "price_observation",
    [
        {"observed_price": 379000.0, "source": "email"},
        {"anchored_price": None, "observed_price": 379000.0, "delta": 14000.0},
    ],
)
def test_format_report_fuzzy_duplicate_missing_anchored_price_does_not_crash(price_observation):
    result = {
        "status": "duplicate",
        "listing_id": 4,
        "match_type": "fuzzy",
        "price_observation": price_observation,
    }

    report = pipeline.format_report(result)

    assert report.splitlines()[0] == "Duplikat erkannt (Listing #4, Match: fuzzy)"


@pytest.mark.parametrize(
    "price_observation",
    [
        {
            "anchored_price": "n/a",
            "observed_price": "379000",
            "delta": "bad",
            "delta_pct": "nan-str",
            "source": "email",
        },
        {
            "anchored_price": 365000.0,
            "observed_price": "unbekannt",
            "source": "scraper",
        },
        {
            "anchored_price": 365000.0,
            "observed_price": 379000.0,
            "delta": 14000.0,
            "delta_pct": "invalid",
        },
    ],
)
def test_format_report_fuzzy_duplicate_invalid_numeric_strings_safe(price_observation):
    result = {
        "status": "duplicate",
        "listing_id": 9,
        "match_type": "fuzzy",
        "price_observation": price_observation,
    }

    report = pipeline.format_report(result)

    assert report.splitlines()[0] == "Duplikat erkannt (Listing #9, Match: fuzzy)"
