from app.routers.diving_organizations import get_cert_by_slug_or_id, normalize_name


def test_normalize_name_strips_short_acronyms():
    assert normalize_name("Open Water Diver (OWD)") == "open water diver"
    assert normalize_name("Rescue Diver (Rec Pass)") == "rescue diver (rec pass)"


def test_normalize_name_caps_overlong_input():
    overlong = "A" * 250 + " (OWD)"
    result = normalize_name(overlong)
    assert len(result) <= 200
    assert "(owd)" not in result


def test_get_cert_by_slug_or_id_rejects_overlong_identifier():
    assert get_cert_by_slug_or_id(None, 1, "x" * 201) is None
