"""Runs under Qwen3-TTS/.venv, not the root venv -- see config.QWEN_TTS_PY.

Usage: Qwen3-TTS/.venv/bin/python tts_worker.py <beats.json> <audio_dir> <durations.json>
"""
import json
import sys
from pathlib import Path

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

import config


def main() -> None:
    beats_path, audio_dir, durations_path = sys.argv[1:4]
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)

    if not config.TTS_REFERENCE_WAV.exists():
        raise FileNotFoundError(f"missing voice reference clip: {config.TTS_REFERENCE_WAV}")

    beats = json.loads(Path(beats_path).read_text())["beats"]

    clone_model = Qwen3TTSModel.from_pretrained(
        config.TTS_CLONE_MODEL, device_map=config.TTS_DEVICE, dtype=torch.bfloat16
    )
    voice_prompt = clone_model.create_voice_clone_prompt(
        ref_audio=str(config.TTS_REFERENCE_WAV), ref_text=config.TTS_REFERENCE_TEXT
    )

    durations = []
    for i, beat in enumerate(beats):
        wavs, sr = clone_model.generate_voice_clone(
            text=beat["narration_text"], language="English", voice_clone_prompt=voice_prompt
        )
        sf.write(str(audio_dir / f"beat_{i:02d}.wav"), wavs[0], sr)
        durations.append({"index": i, "duration": len(wavs[0]) / sr})

    Path(durations_path).write_text(json.dumps(durations, indent=2))


if __name__ == "__main__":
    main()
