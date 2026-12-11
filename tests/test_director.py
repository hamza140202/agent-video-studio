"""The pipeline, with every agent replaced by a scripted double."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from avs.director import DefaultDirector
from avs.models import Clip, CritiqueReport, ResearchReport, StyleProfile


class FakeResearcher:
    def __init__(self, clips=None):
        self.clips = clips if clips is not None else [Clip(url="u1", local_path=Path("a.mp4"))]

    async def research(self, brief, **kwargs):
        return ResearchReport(brief=brief, clips=self.clips)


class FakeStyleAnalyst:
    async def analyze(self, reference_path, *, brief):
        return StyleProfile()


class FakeEditor:
    def __init__(self, results=None):
        self.results = results or [(True, "")]
        self.calls = 0

    async def edit(self, clips, style, *, output_path):
        self.calls += 1
        i = min(self.calls - 1, len(self.results) - 1)
        return self.results[i]


class FakeCritic:
    def __init__(self, reports=None):
        self.reports = reports or [CritiqueReport(verdict="pass", score=1.0)]
        self.calls = 0

    async def critique(self, output_path, clips, style, *, round=0):
        self.calls += 1
        i = min(self.calls - 1, len(self.reports) - 1)
        return self.reports[i]


class FakePublisher:
    def __init__(self, result=(True, "", {"size_bytes": 12_345_678, "duration_s": 42.0,
                                          "width": 1920, "height": 1080})):
        self.result = result
        self.calls = 0

    async def publish(self, input_path, output_path, style):
        self.calls += 1
        return self.result


def build(researcher=None, editor=None, critic=None, publisher=None) -> DefaultDirector:
    d = DefaultDirector.__new__(DefaultDirector)      # skip real agent construction
    d.researcher = researcher or FakeResearcher()
    d.style_analyst = FakeStyleAnalyst()
    d.editor = editor or FakeEditor()
    d.critic = critic or FakeCritic()
    d.publisher = publisher or FakePublisher()
    return d


def produce(d, tmp_path, **kw):
    return asyncio.run(d.produce("best of september", output_dir=tmp_path, **kw))


def test_happy_path_reports_the_final_video(tmp_path):
    result = produce(build(), tmp_path, urls=["https://example.test/v/1"])
    assert result.status == "ok"
    assert result.final_video_path == tmp_path / "final.mp4"
    assert result.final_video_resolution == "1920x1080"
    assert result.final_video_size_bytes == 12_345_678
    assert result.clips_used == 1
    assert result.finished_at is not None


def test_no_clips_from_research_fails_before_editing(tmp_path):
    editor = FakeEditor()
    d = build(researcher=FakeResearcher(clips=[]), editor=editor)
    result = produce(d, tmp_path, urls=["https://example.test/v/1"])
    assert result.status == "failed"
    assert "research produced no clips" in result.error
    assert editor.calls == 0


def test_edit_failure_stops_before_publishing(tmp_path):
    publisher = FakePublisher()
    d = build(editor=FakeEditor(results=[(False, "ffmpeg died")]), publisher=publisher)
    result = produce(d, tmp_path, urls=["https://example.test/v/1"])
    assert result.status == "failed"
    assert result.error == "edit failed: ffmpeg died"
    assert publisher.calls == 0


def test_publish_failure_is_reported_with_the_critique(tmp_path):
    d = build(publisher=FakePublisher(result=(False, "disk full", {})))
    result = produce(d, tmp_path, urls=["https://example.test/v/1"])
    assert result.status == "failed"
    assert result.error == "publish failed: disk full"
    assert result.critique_report is not None


def test_a_retry_verdict_re_edits_once_and_shrinks_the_clip_cap(tmp_path):
    editor = FakeEditor(results=[(True, ""), (True, "")])
    critic = FakeCritic(reports=[
        CritiqueReport(verdict="retry", issues=["E_DURATION_MISMATCH"],
                       suggestions=["re-edit with a smaller max_clip_duration"]),
        CritiqueReport(verdict="pass", score=1.0),
    ])
    result = produce(build(editor=editor, critic=critic), tmp_path, urls=["https://example.test/v/1"])
    assert result.status == "ok"
    assert editor.calls == 2
    assert critic.calls == 2
    assert result.style_profile.max_clip_duration_s == pytest.approx(22.5)  # 30 * 0.75


def test_retry_never_lowers_the_clip_cap_below_ten_seconds(tmp_path):
    style_cap = []

    class WatchingEditor(FakeEditor):
        async def edit(self, clips, style, *, output_path):
            style_cap.append(style.max_clip_duration_s)
            return await super().edit(clips, style, output_path=output_path)

    critic = FakeCritic(reports=[
        CritiqueReport(verdict="retry", suggestions=["max_clip_duration too high"]),
        CritiqueReport(verdict="pass"),
    ])
    d = build(editor=WatchingEditor(results=[(True, ""), (True, "")]), critic=critic)
    d.style_analyst = FakeStyleAnalyst()
    produce(d, tmp_path, urls=["https://example.test/v/1"])
    assert all(cap >= 10 for cap in style_cap)
