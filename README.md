# agent-video-studio (`avs`)

[![CI](https://github.com/hamza140202/agent-video-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/hamza140202/agent-video-studio/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/agent-video-studio.svg)](https://pypi.org/project/agent-video-studio/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Give it a content brief and a list of TikTok URLs. Get back one finished 16:9 MP4 ready for YouTube.**

Vertical source clips are placed in the centre of a 1920x1080 frame over a blurred copy of themselves, cut hard against each other, with the original audio kept. No timeline, no editor, no LLM in the loop: `avs run` does the whole job and exits with a path.

```bash
pip install agent-video-studio
avs run "best of september" --urls-file urls.txt
# -> ./output/final.mp4
```

---

## What it is for

Turning a pile of vertical clips into one horizontal video is the boring half of publishing a compilation. `avs` is a single command that does exactly that, deterministically, on a machine with no display and no human watching. It is built to be called by an agent or a cron job, not to be clicked through.

It is not an editor. There is no timeline, no transitions to choose, no music track, no captions. One brief in, one MP4 out.

## Requirements

- Python 3.10 or newer.
- `ffmpeg` and `ffprobe` on `PATH`. On Debian/Ubuntu: `sudo apt install ffmpeg`; on macOS: `brew install ffmpeg`.
- Network access for the download step only. Editing and publishing are local.

`agent-video-downloader` (`avd`) is installed automatically as a dependency. That is where the actual downloading happens: `avs` calls `avd` for each source URL, so the same cookies-free, browser-free download path is used here.

## Install

```bash
pip install agent-video-studio
```

That gives you the `avs` command. Check the machine first:

```bash
avs --version
avd agent-setup     # one-time: verifies ffmpeg and the download toolchain
```

`avd agent-setup` comes from `agent-video-downloader`, which `avs` depends on. If that command is missing, the dependency did not install; run `pip install agent-video-downloader` and try again.

From source:

```bash
git clone https://github.com/hamza140202/agent-video-studio.git
cd agent-video-studio
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

## Quickstart

1. Put one TikTok URL per line in `urls.txt`:

   ```
   https://www.tiktok.com/@someone/video/7300000000000000000
   https://www.tiktok.com/@someone/video/7300000000000000001
   ```

2. Check that each URL resolves before a long run:

   ```bash
   avd download 'https://www.tiktok.com/@someone/video/7300000000000000000'
   ```

3. Produce the compilation:

   ```bash
   avs run "best of september" --urls-file urls.txt
   ```

4. The result is at `./output/final.mp4`. `avs run` exits `0` on success and `1` on failure, so a script can branch on it.

For machine-readable output:

```bash
avs run "best of september" --urls-file urls.txt --json
```

That prints the full `StudioResult` object on stdout: status, final path, size, duration, resolution, clips used, the style profile that was applied, and the critic report.

## Commands

### `avs run <brief>`

| Flag | Default | What it does |
|---|---|---|
| `--urls-file`, `-u` | none | File with one URL per line. Skips discovery. |
| `--reference`, `-r` | none | A video whose style is analysed instead of the built-in template. |
| `--output-dir`, `-o` | `./output` | Where `raw/`, `edited.mp4` and `final.mp4` go. |
| `--max-results` | `25` | Cap on clips when discovering URLs automatically. |
| `--no-auto-discover` | off | Refuse to search for URLs; requires `--urls-file`. |
| `--json` | off | Print the result object instead of a panel. |
| `--send-telegram` | off | Send the finished file to Telegram (needs `AVS_TG_BOT_TOKEN` and `AVS_TG_CHAT_ID`). |

With neither `--urls-file` nor discovery, the run fails immediately with `research produced no clips` rather than doing something surprising.

### `avs agents`

Prints the version of each agent in the pipeline. Useful when a bug report needs to say which build produced the file.

### `avs agent-instructions`

Prints a step-by-step guide written for an AI agent that has been handed this tool and needs to know what to run.

## What you get

One file, `output/final.mp4`:

- **1920x1080, 16:9**, H.264, CRF 18, `yuv420p`, AAC audio at 192 kbps.
- **faststart** set, so it starts playing before it is fully downloaded.
- Source clips **scaled to frame height** and centred; the empty sides are filled with a **scaled, blurred, darkened copy** of the same clip.
- **Hard cuts** between clips, each trimmed to at most 30 seconds by default.
- Optional **title bar** across the top (off unless you set it in the style profile).

## How it works

Six plain Python objects, wired by a director. There is no model call anywhere in the pipeline.

```
brief + URLs
   |
   v
Researcher      downloads each URL through avd, probes the result
   |
   v
StyleAnalyst    reference video if given, otherwise the documented template
   |
   v
Editor          ffmpeg: trim, scale, blurred background, overlay, concat
   |
   v
Critic          ffprobe: resolution, duration, streams, file size
   |  retry once if it asks for one
   v
Publisher       final high-quality encode with faststart
```

The critic can send the edit back once. If the duration is far from the sum of the clips it asks for a smaller `max_clip_duration_s`, the director lowers the cap by 25% (never below 10 seconds), re-edits, and re-critiques. After that one retry it accepts the file with warnings instead of looping.

## The style template

The defaults are the documented look of this tool. `StyleProfile` is a pydantic model, so any field can be overridden when you call the library directly:

| Field | Default | Meaning |
|---|---|---|
| `output_width` x `output_height` | 1920x1080 | Frame size |
| `output_fps` | 30 | Frame rate |
| `output_crf` | 18 | H.264 quality (lower is better and larger) |
| `clip_scale` | `fit_height` | How the foreground clip fits the frame |
| `background_mode` | `blurred_source` | `blurred_source`, `solid_color` or `none` |
| `background_blur_sigma` | 20 | Blur strength for the background copy |
| `background_brightness` | 0.5 | Background darkening |
| `cut_mode` | `hard` | Cuts between clips |
| `max_clip_duration_s` | 30.0 | Cap on each source clip |
| `title_overlay` | none | Text for the top bar |
| `audio_mode` | `original` | Keep the source audio |

## Tests

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

The suite runs offline: ffmpeg is never executed and no request leaves the machine. `run_ffmpeg` is replaced with a recorder, so the tests assert the exact filter graph and encode flags the editor would pass, plus the critic verdicts, the director's retry path, and the CLI surface.

CI runs the same suite and the CLI smoke checks on Python 3.10, 3.11, 3.12 and 3.13.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `research produced no clips` | No URLs and discovery turned off, or every URL failed to download | Check one URL with `avd download`, then pass `--urls-file` |
| `edit failed: all clips failed to process` | Source files are missing or unreadable | Look at `output/raw/`; re-download the failing clip |
| Output has no audio | The source clips have no audio track | The critic reports this as a suggestion, not a failure |
| `avd: command not found` | The dependency was skipped | `pip install agent-video-downloader` |
| Everything fails on a server | ffmpeg missing | `apt install ffmpeg` and re-run `avd agent-setup` |

## Limits

- TikTok is the only source format it has been built against. Other vertical video works if `avd` can download it.
- No music, no captions, no transitions beyond hard cuts.
- Auto-discovery searches the web and verifies candidates through a public API; it can legitimately find nothing for a vague brief. Passing `--urls-file` is always more reliable.

## License

MIT. Not affiliated with TikTok or YouTube. Download only content you have the rights to use.

## Links

- **GitHub:** https://github.com/hamza140202/agent-video-studio
- **PyPI:** https://pypi.org/project/agent-video-studio/
- **Issues:** https://github.com/hamza140202/agent-video-studio/issues
