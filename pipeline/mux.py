import subprocess
from pathlib import Path

import config


def mux_final(video_path: Path, audio_dir: Path, out_path: Path) -> Path:
    wavs = sorted(audio_dir.glob("beat_*.wav"))
    filelist = audio_dir / "concat_list.txt"
    filelist.write_text("\n".join(f"file '{w.resolve()}'" for w in wavs))

    concat_wav = audio_dir / "_concat.wav"
    subprocess.run(
        [config.FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(filelist), "-c", "copy", str(concat_wav)],
        check=True, capture_output=True,
    )
    subprocess.run(
        [
            config.FFMPEG, "-y", "-i", str(video_path), "-i", str(concat_wav),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-shortest",
            str(out_path),
        ],
        check=True, capture_output=True,
    )
    return out_path
