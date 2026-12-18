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
