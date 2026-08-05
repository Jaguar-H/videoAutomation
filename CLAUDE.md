# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A local pipeline that turns a topic string into a finished 20-30s vertical (1080x1920) short-form video and publishes it: an LLM (Claude, via the Anthropic API) writes narration beats and a Manim scene, Qwen3-TTS voices the narration locally, Manim renders the animation, ffmpeg muxes them into a final `.mp4`, and the result is auto-uploaded to both YouTube Shorts and Instagram Reels. No scheduling, no web UI, no database — it's a solo local CLI tool run on demand.

## Running the pipeline

```bash
cd pipeline
python run.py                      # next unprocessed topic from topics.txt
python run.py --topic-index 2      # force a specific line in topics.txt
python run.py --topic "..."        # bypass topics.txt entirely
```

Requires `ANTHROPIC_API_KEY` and `INSTAGRAM_API_KEY` in the environment (the Instagram Business Account ID is hardcoded in `config.INSTAGRAM_ACCOUNT_ID`), plus a `pipeline/client_secret.json` (Google Cloud OAuth client, type "Desktop app", scope `youtube.upload`) for the YouTube publish step. There is no test suite, linter, or build step — this is a script-based tool; the only "test" is running it end to end against a real topic and checking `output/<slug>/final.mp4` and the printed YouTube/Instagram URLs. `pipeline/test_instagram_client.py` is a standalone mocked-HTTP self-check for the Instagram publish flow (`python test_instagram_client.py`), not a full test suite.

## Architecture: three isolated Python environments, glued by subprocess

This repo has **three separate venvs**, each with incompatible native dependencies, and the orchestrator shells out to the other two rather than merging them:

- Root `.venv` — the orchestrator (`pipeline/*.py`). Only third-party dependency: `anthropic`.
- `manim/.venv` — has Manim + its native deps (cairo/pango). **`manim/.venv/bin/manim` has a broken shebang** (a stale path from before this project was moved under `videoAutomation/`) — always invoke it as `manim/.venv/bin/python -m manim ...`, never the `manim` console script directly.
- `Qwen3-TTS/.venv` — has `qwen_tts` (transformers/torch, running on `mps`) + `soundfile` for local TTS.

`pipeline/config.py` holds every cross-venv path (`MANIM_PY`, `QWEN_TTS_PY`, model ids) plus all tunables (retry counts, voice design/clone settings, render quality flag) as plain module constants — no config framework.

## Pipeline flow (`pipeline/run.py`)

Per topic, output lands in `output/<topic-slug>/`. Once the video is published, its output directory is wiped and replaced with a single marker file (`uploaded.txt`, containing the YouTube URL) to keep disk usage low. With no `--topic`/`--topic-index`, `run.py` reads the line index to resume from out of `pipeline/next_topic.txt` (defaulting to 0) and scans `pipeline/topics.txt` forward from there for the first topic whose directory has neither `final.mp4` nor `uploaded.txt` (`run.is_done`); after a successful publish it writes the next index back to `next_topic.txt` so the following bare `python run.py` moves straight to the next line.

1. **Beats** (`llm_client.generate_beats`) — Claude, via forced tool-use against `schemas.BEATS_SCHEMA`, returns 3-6 narration beats (`narration_text` + `visual_description`) for the topic. Written to `beats.json` immediately so a later failure doesn't repeat this call on re-run.
2. **TTS** (`tts_worker.py`) — run as a subprocess *under `Qwen3-TTS/.venv`*, not the root venv. The narrator voice is designed once (`Qwen3-TTS-12Hz-1.7B-VoiceDesign`, from `config.TTS_VOICE_INSTRUCT`) and cached to `pipeline/voice_reference/reference.wav`; every run after that just loads the lighter `Qwen3-TTS-12Hz-0.6B-Base` voice-clone model and clones that cached reference for each beat, so the narrator sounds the same across every video instead of being re-rolled per run. Synthesizes each beat to `audio/beat_NN.wav` and writes `durations.json` (each beat's actual spoken duration in seconds, measured from the generated audio) — this is how narration timing drives animation timing downstream.
3. **Manim code-gen** (`llm_client.generate_manim_code`) — Claude writes a full scene file, prompted with the beats *and* their exact measured durations (so `self.wait()` calls can be paced to match narration), plus `manim/naming_conventions.py` embedded as a style few-shot. The generated class must always be named `GeneratedScene`.
4. **Self-correcting render loop** (`render.render_scene`) — runs `manim/.venv/bin/python -m manim render` on the generated scene. On a non-zero exit, the stderr tail is fed back to `llm_client.fix_manim_code` for a corrected full-file rewrite, retried up to `config.MAX_RENDER_ATTEMPTS` (3) times before raising loudly. This only catches *crashes* (bad API usage, import errors) — it does not verify on-screen layout or timing accuracy, since Manim doesn't error on off-screen content.
5. **Mux** (`mux.mux_final`) — ffmpeg concatenates the beat wavs into one track, then muxes with the rendered silent video into `final.mp4`. The audio is explicitly resampled to 48kHz during this step — Qwen3-TTS outputs 24kHz, which some Apple media frameworks (QuickTime/AVFoundation) will decode but play back silently.
6. **Publish to YouTube** (`youtube_client.upload_short`) — uploads `final.mp4` to YouTube as a public Short, title/description built from the topic and narration text already on hand (no extra LLM call). Auth is OAuth 2.0 tied to your channel (no service-account path exists for personal-channel uploads): first run opens a browser for one-time consent via `InstalledAppFlow`, caching a refresh token to `pipeline/youtube_token.json` so every run after that is fully non-interactive. `pipeline/client_secret.json` and `pipeline/youtube_token.json` both hold live secrets — never commit them (see `.gitignore`).
7. **Publish to Instagram** (`instagram_client.publish_reel`) — the Instagram Graph API can't accept a direct file upload; it needs a public URL it fetches from. `final.mp4` is first POSTed to a small personal Deno server (`config.VIDEO_UPLOAD_SERVER`, `/upload`) that re-hosts it on Cloudinary and hands back a signed link good for 300s (`/video/:signature`). That link is passed as `video_url` when creating a Reels media container via the Graph API, `instagram_client._wait_until_ready` polls the container's `status_code` until `FINISHED` (must happen inside the 300s window, bounded by `config.INSTAGRAM_PROCESS_TIMEOUT_S`), then `media_publish` publishes it. Auth is a long-lived Graph API access token (`INSTAGRAM_API_KEY` env var) for the Business/Creator account hardcoded as `config.INSTAGRAM_ACCOUNT_ID` — no OAuth flow lives in this repo, the token is generated once out-of-band via the Meta developer console.

On successful publish to both platforms, `run.py` deletes everything in `output/<topic-slug>/` and replaces it with `uploaded.txt`, containing both URLs.

## Known constraints baked into the LLM prompts

- The video frame is narrow and tall (`config.frame_width` ≈ 4.5 units, `config.frame_height` = 8.0) — the Manim code-gen and fix-loop prompts explicitly state these bounds and instruct scaling wide objects down (`scale_to_fit_width`) and preferring vertical stacking, because generated content otherwise defaults to landscape-style layouts and overflows the frame horizontally.
- `narration_text` from the beats step is spoken by Qwen3-TTS verbatim — the prompt forbids markdown, timestamps, and stage directions in it, since the LLM will otherwise include them.
