"""CLI entrypoint. Runs under the root venv.

Usage:
    python run.py                      # next topic per next_topic.txt's counter
    python run.py --topic-index 2      # force a specific line in topics.txt
    python run.py --topic "..."        # bypass the file entirely
"""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

import config
import instagram_client
import llm_client
import mux
import render
import youtube_client


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def is_done(topic_dir: Path) -> bool:
    return (topic_dir / "final.mp4").exists() or (topic_dir / config.DONE_MARKER).exists()


def pick_topic(explicit: str | None, index: int | None) -> tuple[str, int | None]:
    """Returns (topic, counter_index). counter_index is None when --topic/--topic-index
    was used explicitly, since those don't advance the next_topic.txt counter."""
    topics = [line.strip() for line in config.TOPICS_FILE.read_text().splitlines() if line.strip()]
    if explicit:
        return explicit, None
    if index is not None:
        return topics[index], None
    start = int(config.NEXT_TOPIC_FILE.read_text().strip()) if config.NEXT_TOPIC_FILE.exists() else 0
    for i in range(start, len(topics)):
        if not is_done(config.OUTPUT_DIR / slugify(topics[i])):
            return topics[i], i
    raise SystemExit("All topics in topics.txt are already published -- add more topics or pass --topic")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic")
    parser.add_argument("--topic-index", type=int)
    args = parser.parse_args()

    topic, counter_index = pick_topic(args.topic, args.topic_index)
    output_dir = config.OUTPUT_DIR / slugify(topic)
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[run] topic: {topic}")

    beats_path = output_dir / "beats.json"
    if beats_path.exists():
        print("[run] reusing existing beats.json")
        beats_data = json.loads(beats_path.read_text())
    else:
        print("[run] generating beats...")
        beats_data = llm_client.generate_beats(topic)
        beats_path.write_text(json.dumps(beats_data, indent=2))

    audio_dir = output_dir / "audio"
    durations_path = output_dir / "durations.json"
    if durations_path.exists():
        print("[run] reusing existing durations.json")
    else:
        print("[run] generating TTS audio...")
        subprocess.run(
            [
                str(config.QWEN_TTS_PY), str(Path(__file__).parent / "tts_worker.py"),
                str(beats_path), str(audio_dir), str(durations_path),
            ],
            check=True,
        )

    durations = json.loads(durations_path.read_text())
    beats_with_durations = [
        {**beat, "duration": dur["duration"]}
        for beat, dur in zip(beats_data["beats"], durations)
    ]

    print("[run] generating Manim scene code...")
    code = llm_client.generate_manim_code(topic, beats_with_durations)

    total_duration = sum(d["duration"] for d in durations)

    print("[run] rendering (self-correcting loop)...")
    video_path = render.render_scene(code, "GeneratedScene", output_dir, total_duration, topic, beats_with_durations)

    print("[run] muxing final video...")
    final_path = output_dir / "final.mp4"
    mux.mux_final(video_path, audio_dir, final_path)

    print(f"[run] done: {final_path} (~{total_duration:.1f}s)")

    print("[run] uploading to YouTube...")
    title = youtube_client.build_title(topic)
    description = youtube_client.build_description(beats_with_durations)
    video_url = youtube_client.upload_short(final_path, title, description)
    print(f"[run] published: {video_url}")

    print("[run] uploading to Instagram...")
    caption = instagram_client.build_caption(beats_with_durations)
    reel_url = instagram_client.publish_reel(final_path, caption)
    print(f"[run] published: {reel_url}")

    shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)
    (output_dir / config.DONE_MARKER).write_text(f"{video_url}\n{reel_url}\n")
    print(f"[run] cleared {output_dir}")

    if counter_index is not None:
        config.NEXT_TOPIC_FILE.write_text(f"{counter_index + 1}\n")


if __name__ == "__main__":
    main()
