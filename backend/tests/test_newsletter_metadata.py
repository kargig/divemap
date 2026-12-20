from app.routers.newsletters import (
    add_diving_center_metadata,
    extract_diving_center_from_metadata,
    remove_metadata_from_content,
)


def test_remove_metadata_from_content_strips_marker():
    content = "<!-- DIVEMAP_METADATA: diving_center_id=42 -->\nTrip details"
    assert remove_metadata_from_content(content) == "Trip details"


def test_add_diving_center_metadata_replaces_existing_marker():
    content = "<!-- DIVEMAP_METADATA: diving_center_id=1 -->\nOld body"
    updated = add_diving_center_metadata(content, 99)
    assert extract_diving_center_from_metadata(updated) == 99
    assert "diving_center_id=1" not in updated
    assert updated.endswith("Old body")


def test_metadata_regex_does_not_span_unclosed_comment():
    content = "<!-- DIVEMAP_METADATA: " + ("x" * 2000) + " still open"
    assert remove_metadata_from_content(content) == content.strip()
