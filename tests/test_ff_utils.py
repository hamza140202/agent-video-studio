"""Pure helpers around ffprobe output."""
from __future__ import annotations

import pytest

from avs.utils.ff import extract_probe_summary, is_available, parse_time_to_seconds


@pytest.mark.parametrize("text,seconds", [
    ("01:02:03", 3723.0),
    ("02:03", 123.0),
    ("45.5", 45.5),
    ("0", 0.0),
    ("", 0.0),
])
def test_parse_time_to_seconds(text, seconds):
    assert parse_time_to_seconds(text) == seconds


def test_is_available_returns_a_bool():
    assert isinstance(is_available(), bool)


def _probe(w, h, duration="12.5", audio=True):
    streams = [{"codec_type": "video", "width": w, "height": h, "codec_name": "h264",
                "display_aspect_ratio": "9:16"}]
    if audio:
        streams.append({"codec_type": "audio", "codec_name": "aac"})
    return {"format": {"duration": duration}, "streams": streams}


def test_vertical_source():
    info = extract_probe_summary(_probe(1080, 1920))
    assert info["aspect_orientation"] == "vertical"
    assert info["duration_s"] == 12.5
    assert info["has_video"] and info["has_audio"]
    assert info["codec_video"] == "h264"


def test_horizontal_source():
    assert extract_probe_summary(_probe(1920, 1080))["aspect_orientation"] == "horizontal"


def test_square_source():
    assert extract_probe_summary(_probe(720, 720))["aspect_orientation"] == "square"


def test_no_streams_is_unknown_not_a_crash():
    info = extract_probe_summary({})
    assert info["aspect_orientation"] == "unknown"
    assert info["duration_s"] is None
    assert info["has_video"] is False


def test_bad_duration_string_is_ignored():
    assert extract_probe_summary(_probe(1080, 1920, duration="N/A"))["duration_s"] is None
