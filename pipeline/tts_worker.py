"""Runs under kokoro-tts/.venv, not the root venv -- see config.KOKORO_PY.

Usage: kokoro-tts/.venv/bin/python tts_worker.py <beats.json> <audio_dir> <durations.json>
"""
import json
import sys
from pathlib import Path

import soundfile as sf
from kokoro_onnx import Kokoro

import config


def main() -> None:
    beats_path, audio_dir, durations_path = sys.argv[1:4]
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)

    beats = json.loads(Path(beats_path).read_text())["beats"]
    kokoro = Kokoro(str(config.KOKORO_MODEL), str(config.KOKORO_VOICES))

    durations = []
    for i, beat in enumerate(beats):
        samples, sample_rate = kokoro.create(
            beat["narration_text"], voice=config.TTS_VOICE, speed=config.TTS_SPEED, lang="en-us"
        )
        sf.write(str(audio_dir / f"beat_{i:02d}.wav"), samples, sample_rate)
        durations.append({"index": i, "duration": len(samples) / sample_rate})

    Path(durations_path).write_text(json.dumps(durations, indent=2))


if __name__ == "__main__":
    main()
