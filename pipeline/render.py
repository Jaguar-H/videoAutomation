import subprocess
import sys
from pathlib import Path

import config
import llm_client

OUTPUT_FILENAME = "scene.mp4"


def _probe_duration(path: Path) -> float:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(proc.stdout.strip())


def render_scene(
    code: str, class_name: str, output_dir: Path, target_duration: float,
    topic: str, beats: list[dict], max_attempts: int = None,
) -> Path:
    max_attempts = max_attempts or config.MAX_RENDER_ATTEMPTS
    scene_path = output_dir / "scene.py"
    media_dir = output_dir / "media"
    last_stderr = ""

    for attempt in range(1, max_attempts + 1):
        scene_path.write_text(code)
        proc = subprocess.run(
            [
                str(config.MANIM_PY), "-m", "manim", "render",
                config.MANIM_QUALITY_FLAG, "--format", "mp4", "--resolution", config.RENDER_RESOLUTION,
                "--media_dir", str(media_dir), "-o", OUTPUT_FILENAME,
                str(scene_path), class_name,
            ],
            capture_output=True, text=True, timeout=300,
        )
        if proc.returncode == 0:
            matches = list(media_dir.rglob(OUTPUT_FILENAME))
            if matches:
                video_path = matches[0]
                actual = _probe_duration(video_path)
                if actual >= target_duration * config.MIN_DURATION_RATIO:
                    return video_path
                last_stderr = (
                    f"Manim rendered successfully but the video is only {actual:.1f}s long, "
                    f"while the narration audio is {target_duration:.1f}s. The self.wait() calls "
                    f"across beats don't add up to the narration length -- increase wait()/animation "
                    f"time per beat so the total scene duration is close to {target_duration:.1f}s."
                )
            else:
                last_stderr = "manim exited 0 but no output mp4 found under media_dir"
        else:
            last_stderr = proc.stderr[-4000:]

        print(f"[render] attempt {attempt}/{max_attempts} failed", file=sys.stderr)
        if attempt < max_attempts:
            code = llm_client.fix_manim_code(topic, beats, code, last_stderr)

    raise RuntimeError(f"Manim render failed after {max_attempts} attempts.\nLast error:\n{last_stderr}")
