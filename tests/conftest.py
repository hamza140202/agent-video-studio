"""Shared fixtures. Everything here is offline: no network, no ffmpeg run."""
from __future__ import annotations

import pytest

from avs.models import Clip, StyleProfile


@pytest.fixture
def style() -> StyleProfile:
    return StyleProfile()


@pytest.fixture
def vertical_clip(tmp_path):
    f = tmp_path / "vertical.mp4"
    f.write_bytes(b"not really a video")
    return Clip(url="https://www.tiktok.com/@a/video/1", local_path=f,
                duration_s=12.0, width=1080, height=1920)


@pytest.fixture
def horizontal_clip(tmp_path):
    f = tmp_path / "horizontal.mp4"
    f.write_bytes(b"not really a video")
    return Clip(url="https://www.tiktok.com/@a/video/2", local_path=f,
                duration_s=90.0, width=1920, height=1080)
