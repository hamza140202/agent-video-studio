"""The ffmpeg composition itself: filter graphs and the concat step.

ffmpeg is never executed. `run_ffmpeg` is replaced with a recorder, so these
tests assert the exact arguments the editor would hand to ffmpeg.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from avs.agents import editor as editor_mod
from avs.agents.editor import FFmpegEditor
from avs.models import Clip, StyleProfile


class Recorder:
    def __init__(self, ok: bool = True, err: str = ""):
        self.calls: list[list[str]] = []
        self.ok = ok
        self.err = err

    async def __call__(self, args, timeout=600):
        self.calls.append(list(args))
        return self.ok, self.err


@pytest.fixture
def rec(monkeypatch):
    r = Recorder()
    monkeypatch.setattr(editor_mod, "run_ffmpeg", r)
    return r


def _args(rec: Recorder) -> list[str]:
    assert rec.calls, "ffmpeg was never called"
    return rec.calls[0]


def _filter(rec: Recorder) -> str:
    a = _args(rec)
    return a[a.index("-filter_complex") + 1]


def _process(clip, style, out: Path):
    return asyncio.run(FFmpegEditor()._process_clip(clip, style, out))


def test_vertical_source_is_scaled_to_frame_height(rec, vertical_clip, style, tmp_path):
    ok, err = _process(vertical_clip, style, tmp_path / "o.mp4")
    assert (ok, err) == (True, "")
    f = _filter(rec)
    assert "scale=-2:1080" in f            # foreground keeps aspect, height 1080
    assert "scale=1920:1080:force_original_aspect_ratio=increase" in f  # background fills
    assert "boxblur=luma_radius=20:luma_power=1" in f
    assert "overlay=(W-w)/2:(H-h)/2" in f
    assert f.endswith("[composed][outv]")


def test_horizontal_source_is_scaled_to_frame_width(rec, horizontal_clip, style, tmp_path):
    _process(horizontal_clip, style, tmp_path / "o.mp4")
    assert "scale=1920:-2" in _filter(rec)


def test_unknown_dimensions_are_treated_as_vertical(rec, style, tmp_path):
    clip = Clip(url="u", local_path=tmp_path / "x.mp4")
    _process(clip, style, tmp_path / "o.mp4")
    assert "scale=-2:1080" in _filter(rec)


def test_long_clip_is_trimmed_before_it_is_read(rec, horizontal_clip, style, tmp_path):
    _process(horizontal_clip, style, tmp_path / "o.mp4")
    a = _args(rec)
    assert a[:2] == ["-t", "30.0"]         # -t comes before -i: input-side trim
    assert a[2] == "-i"


def test_short_clip_is_not_trimmed(rec, vertical_clip, style, tmp_path):
    _process(vertical_clip, style, tmp_path / "o.mp4")
    assert _args(rec)[0] == "-i"


def test_solid_colour_background(rec, vertical_clip, tmp_path):
    style = StyleProfile(background_mode="solid_color", background_solid_color="0x101010")
    _process(vertical_clip, style, tmp_path / "o.mp4")
    f = _filter(rec)
    assert f.startswith("color=c=0x101010:s=1920x1080[bg]")
    assert "boxblur" not in f


def test_no_background_pads_instead_of_compositing(rec, vertical_clip, tmp_path):
    _process(vertical_clip, StyleProfile(background_mode="none"), tmp_path / "o.mp4")
    f = _filter(rec)
    assert "force_original_aspect_ratio=decrease" in f
    assert "pad=1920:1080" in f


def test_title_overlay_adds_a_drawbox_and_drawtext(rec, vertical_clip, tmp_path):
    style = StyleProfile(title_overlay="Best of: September", title_font_size=40)
    _process(vertical_clip, style, tmp_path / "o.mp4")
    f = _filter(rec)
    assert "drawbox=" in f
    assert "drawtext=" in f
    assert r"Best of\: September" in f      # the colon must be escaped for ffmpeg
    assert f.endswith("[outv]")


def test_title_position_none_skips_the_overlay(rec, vertical_clip, tmp_path):
    style = StyleProfile(title_overlay="ignored", title_position="none")
    _process(vertical_clip, style, tmp_path / "o.mp4")
    assert "drawtext" not in _filter(rec)


def test_encode_settings_come_from_the_style_profile(rec, vertical_clip, tmp_path):
    style = StyleProfile(output_crf=23, output_fps=25, output_width=1080, output_height=1920)
    _process(vertical_clip, style, tmp_path / "o.mp4")
    a = _args(rec)
    assert a[a.index("-crf") + 1] == "23"
    assert a[a.index("-r") + 1] == "25"
    assert a[a.index("-s") + 1] == "1080x1920"
    assert a[a.index("-movflags") + 1] == "+faststart"
    assert a[-1].endswith("o.mp4")


def test_concat_writes_an_escaped_list_and_cleans_it_up(rec, style, tmp_path):
    a = tmp_path / "one.mp4"
    b = tmp_path / "it's two.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    out = tmp_path / "final.mp4"
    ok, err = asyncio.run(FFmpegEditor()._concat([a, b], out, style))
    assert (ok, err) == (True, "")
    args = _args(rec)
    assert args[:5] == ["-f", "concat", "-safe", "0", "-i"]
    list_file = Path(args[5])
    assert not list_file.exists(), "the concat list should be removed after the run"
    assert args[-1] == str(out)


def test_edit_refuses_an_empty_clip_list(rec, style, tmp_path):
    ok, err = asyncio.run(FFmpegEditor().edit([], style, output_path=tmp_path / "o.mp4"))
    assert ok is False
    assert "no clips" in err


def test_edit_skips_clips_whose_file_is_missing(rec, style, tmp_path):
    ghost = Clip(url="u", local_path=tmp_path / "gone.mp4")
    ok, err = asyncio.run(FFmpegEditor().edit([ghost], style, output_path=tmp_path / "o.mp4"))
    assert ok is False
    assert "all clips failed" in err
    assert rec.calls == []
