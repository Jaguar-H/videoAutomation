"""Self-check for instagram_client's HTTP flow. Run: python test_instagram_client.py"""
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("INSTAGRAM_API_KEY", "test-token")

import instagram_client as ic


def _resp(json_body, status=200):
    r = MagicMock()
    r.json.return_value = json_body
    r.status_code = status
    r.raise_for_status.side_effect = None
    return r


def test_publish_reel_happy_path():
    responses = {
        "post": [
            _resp({"signature": "sig-1", "link": "https://videoserver/video/sig-1"}),   # /upload
            _resp({"id": "creation-1"}),                            # /media
            _resp({"id": "media-1"}),                                # /media_publish
        ],
        "get": [
            _resp({"url": "https://res.cloudinary.com/x/video.mp4"}),   # /video/:sig
            _resp({"status_code": "IN_PROGRESS"}),                       # poll 1
            _resp({"status_code": "FINISHED"}),                          # poll 2
            _resp({"permalink": "https://instagram.com/reel/abc"}),      # permalink
        ],
    }

    def fake_post(url, **kwargs):
        if url.endswith("/media"):
            assert kwargs["data"]["thumb_offset"] == ic.config.INSTAGRAM_THUMB_OFFSET_MS
        return responses["post"].pop(0)

    def fake_get(url, **kwargs):
        return responses["get"].pop(0)

    def fake_delete(url, **kwargs):
        assert url == f"{ic.config.VIDEO_UPLOAD_SERVER}/video/sig-1", url
        return _resp({})

    with patch("instagram_client.requests.post", side_effect=fake_post), \
         patch("instagram_client.requests.get", side_effect=fake_get), \
         patch("instagram_client.requests.delete", side_effect=fake_delete) as mock_delete, \
         patch("instagram_client.time.sleep", return_value=None), \
         patch("builtins.open", MagicMock()):
        result = ic.publish_reel(Path("/tmp/final.mp4"), "caption text")

    assert result == "https://instagram.com/reel/abc", result
    assert not responses["post"] and not responses["get"], "not all mocked calls were consumed"
    mock_delete.assert_called_once()


def test_wait_until_ready_raises_on_error_status():
    with patch("instagram_client.requests.get", return_value=_resp({"status_code": "ERROR"})):
        try:
            ic._wait_until_ready("creation-1")
        except RuntimeError:
            pass
        else:
            raise AssertionError("expected RuntimeError on ERROR status_code")


def test_build_caption_includes_narration_and_hashtags():
    caption = ic.build_caption([{"narration_text": "Pascal's triangle rocks."}])
    assert "Pascal's triangle rocks." in caption
    assert "#Reels" in caption


if __name__ == "__main__":
    test_publish_reel_happy_path()
    test_wait_until_ready_raises_on_error_status()
    test_build_caption_includes_narration_and_hashtags()
    print("ok")
