from app.routers.dive_sites import _is_youtube_media_url


def test_youtube_hosts_are_accepted():
    assert _is_youtube_media_url("https://www.youtube.com/watch?v=abc123")
    assert _is_youtube_media_url("https://youtu.be/abc123")
    assert _is_youtube_media_url("https://m.youtube.com/watch?v=abc123")


def test_youtube_substring_in_unrelated_host_is_rejected():
    assert not _is_youtube_media_url("https://evil.example/youtube.com/watch?v=abc123")
    assert not _is_youtube_media_url("https://notyoutu.be/watch?v=abc123")
    assert not _is_youtube_media_url("/relative/youtube.com/thumb.jpg")
