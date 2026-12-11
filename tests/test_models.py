"""The data contract between agents."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from avs.models import Clip, CritiqueReport, ResearchReport, StudioResult, StyleProfile


def test_style_profile_defaults_are_the_documented_16_9_template():
    s = StyleProfile()
    assert (s.output_width, s.output_height) == (1920, 1080)
    assert s.output_fps == 30
    assert s.output_crf == 18
    assert s.background_mode == "blurred_source"
    assert s.background_brightness == 0.5
    assert s.cut_mode == "hard"
    assert s.max_clip_duration_s == 30.0
    assert s.audio_mode == "original"
    assert s.title_position == "top"


def test_style_profile_rejects_unknown_values_only_where_typed():
    # free-text fields stay open so a caller can extend the template
    s = StyleProfile(background_mode="solid_color", output_crf=23)
    assert s.background_mode == "solid_color"
    assert s.output_crf == 23


def test_clip_defaults():
    c = Clip(url="https://example.test/v/1")
    assert c.aspect == "unknown"
    assert c.local_path is None
    assert c.extra == {}


def test_clip_aspect_is_a_closed_set():
    with pytest.raises(ValidationError):
        Clip(url="u", aspect="sideways")


def test_research_report_defaults_to_avd_batch():
    r = ResearchReport(brief="best of september")
    assert r.source == "avd_batch"
    assert r.clips == []


def test_critique_verdict_must_be_one_of_three():
    assert CritiqueReport(verdict="pass").score == 0.0
    with pytest.raises(ValidationError):
        CritiqueReport(verdict="maybe")


def test_studio_result_carries_the_paths_a_caller_needs():
    r = StudioResult(brief="b", status="ok", final_video_resolution="1920x1080")
    assert r.final_video_resolution == "1920x1080"
    assert r.final_video_path is None
