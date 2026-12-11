"""The critic decides pass / retry / fail from ffprobe facts."""
from __future__ import annotations

import asyncio

from avs.agents import critic as critic_mod
from avs.agents.critic import FfprobeCritic
from avs.models import Clip, StyleProfile


def _critique(path, clips, style, round=0):
    return asyncio.run(FfprobeCritic().critique(path, clips, style, round=round))


def _good_info(**over):
    info = {"width": 1920, "height": 1080, "duration_s": 30.0,
            "has_video": True, "has_audio": True}
    info.update(over)
    return info


def test_missing_output_fails_immediately(tmp_path):
    report = _critique(tmp_path / "nope.mp4", [], StyleProfile())
    assert report.verdict == "fail"
    assert "E_OUTPUT_MISSING" in report.issues


def test_a_good_render_passes_with_a_perfect_score(tmp_path, monkeypatch):
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 600_000)
    monkeypatch.setattr(critic_mod, "get_video_info", lambda p: _async(_good_info()))
    report = _critique(f, [Clip(url="u", duration_s=30.0)], StyleProfile())
    assert report.verdict == "pass"
    assert report.score == 1.0
    assert report.issues == []


def test_wrong_resolution_is_a_warning_not_a_retry(tmp_path, monkeypatch):
    # A resolution mismatch is the one E_ issue the critic does not retry for:
    # the editor already forces -s, so a mismatch means the source, not the graph.
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 600_000)
    monkeypatch.setattr(critic_mod, "get_video_info",
                        lambda p: _async(_good_info(width=1280, height=720)))
    report = _critique(f, [], StyleProfile(), round=0)
    assert report.verdict == "pass"
    assert any("E_RESOLUTION_MISMATCH" in i for i in report.issues)
    assert any("-s 1920x1080" in s for s in report.suggestions)
    assert report.score < 1.0


def test_a_file_that_is_too_small_asks_for_one_retry_then_accepts(tmp_path, monkeypatch):
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 1000)
    monkeypatch.setattr(critic_mod, "get_video_info", lambda p: _async(_good_info()))
    first = _critique(f, [], StyleProfile(), round=0)
    assert first.verdict == "retry"
    second = _critique(f, [], StyleProfile(), round=1)
    assert second.verdict == "pass", "after one retry the critic accepts with warnings"


def test_tiny_file_is_flagged_but_does_not_fail_the_verdict(tmp_path, monkeypatch):
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 1000)
    monkeypatch.setattr(critic_mod, "get_video_info", lambda p: _async(_good_info()))
    report = _critique(f, [], StyleProfile())
    assert any("E_OUTPUT_TOO_SMALL" in i for i in report.issues)
    assert report.score < 1.0


def test_no_video_stream_is_a_hard_fail(tmp_path, monkeypatch):
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 600_000)
    monkeypatch.setattr(critic_mod, "get_video_info",
                        lambda p: _async(_good_info(has_video=False)))
    assert _critique(f, [], StyleProfile()).verdict == "fail"


def test_missing_audio_is_only_a_suggestion(tmp_path, monkeypatch):
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 600_000)
    monkeypatch.setattr(critic_mod, "get_video_info",
                        lambda p: _async(_good_info(has_audio=False)))
    report = _critique(f, [], StyleProfile())
    assert report.verdict == "pass"
    assert any("no audio" in s for s in report.suggestions)


def test_duration_far_from_the_clip_sum_is_flagged(tmp_path, monkeypatch):
    f = tmp_path / "final.mp4"
    f.write_bytes(b"x" * 600_000)
    monkeypatch.setattr(critic_mod, "get_video_info",
                        lambda p: _async(_good_info(duration_s=5.0)))
    report = _critique(f, [Clip(url="u", duration_s=30.0)], StyleProfile())
    assert any("E_DURATION_MISMATCH" in i for i in report.issues)


async def _async(value):
    return value
