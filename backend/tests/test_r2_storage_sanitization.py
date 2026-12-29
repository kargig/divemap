import json
import os
import tempfile
from unittest.mock import patch

import pytest

from app.services.r2_storage_service import (
    R2StorageService,
    _safe_filename,
    _safe_storage_key,
)


def test_safe_filename_strips_path_segments():
    assert _safe_filename("safe.json") == "safe.json"
    assert _safe_filename("../escape.json") == "escape.json"
    assert _safe_filename("..\\escape.json") == "escape.json"
    with pytest.raises(ValueError):
        _safe_filename("..")


def test_safe_storage_key_keeps_directories_and_rejects_traversal():
    assert _safe_storage_key("library/avatars/foo.webp") == "library/avatars/foo.webp"
    with pytest.raises(ValueError):
        _safe_storage_key("../secret.bin")
    with pytest.raises(ValueError):
        _safe_storage_key("library/../../secret.bin")


def test_upload_profile_sanitizes_path_traversal_filename():
    sample_profile = {"samples": [], "calculated_max_depth": 0}
    with patch.dict(os.environ, {}, clear=True):
        with tempfile.TemporaryDirectory() as temp_dir:
            service = R2StorageService()
            service.local_storage_base = temp_dir
            content = json.dumps(sample_profile).encode("utf-8")

            result = service.upload_profile(123, "../escape.json", content)

            assert os.path.basename(result) == "escape.json"
            assert os.path.commonpath(
                [os.path.abspath(result), os.path.abspath(temp_dir)]
            ) == os.path.abspath(temp_dir)
            assert os.path.exists(result)


def test_upload_file_direct_rejects_parent_segments():
    with patch.dict(os.environ, {}, clear=True):
        with tempfile.TemporaryDirectory() as temp_dir:
            service = R2StorageService()
            service.local_storage_base = temp_dir

            result = service.upload_file_direct("library/avatars/foo.webp", b"avatar")
            assert result == os.path.join(temp_dir, "library", "avatars", "foo.webp")
            assert os.path.exists(result)

            with pytest.raises(ValueError):
                service.upload_file_direct("../secret.bin", b"nope")


def test_delete_photo_rejects_traversal():
    with patch.dict(os.environ, {}, clear=True):
        service = R2StorageService()
        service.r2_available = False
        with patch("os.remove") as mock_remove:
            assert service.delete_photo("uploads/../../tmp/nope.txt") is False
            assert service.delete_photo("user_1/photos/../../other.jpg") is False
            mock_remove.assert_not_called()
