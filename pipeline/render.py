import subprocess
import sys
from pathlib import Path

import config
import llm_client

OUTPUT_FILENAME = "scene.mp4"


def render_scene(
    code: str, class_name: str, output_dir: Path, topic: str, beats: list[dict], max_attempts: int = None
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
                config.MANIM_QUALITY_FLAG, "--format", "mp4",
                "--media_dir", str(media_dir), "-o", OUTPUT_FILENAME,
                str(scene_path), class_name,
            ],
            capture_output=True, text=True, timeout=300,
        )
        if proc.returncode == 0:
            matches = list(media_dir.rglob(OUTPUT_FILENAME))
            if matches:
                return matches[0]
            last_stderr = "manim exited 0 but no output mp4 found under media_dir"
        else:
            last_stderr = proc.stderr[-4000:]

        print(f"[render] attempt {attempt}/{max_attempts} failed", file=sys.stderr)
        if attempt < max_attempts:
            code = llm_client.fix_manim_code(topic, beats, code, last_stderr)

    raise RuntimeError(f"Manim render failed after {max_attempts} attempts.\nLast error:\n{last_stderr}")
