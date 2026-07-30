from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIM_PY = ROOT / "manim" / ".venv" / "bin" / "python"
KOKORO_PY = ROOT / "kokoro-tts" / ".venv" / "bin" / "python"
KOKORO_MODEL = ROOT / "kokoro-tts" / "kokoro-v1.0.onnx"
KOKORO_VOICES = ROOT / "kokoro-tts" / "voices-v1.0.bin"
FFMPEG = "ffmpeg"
OUTPUT_DIR = ROOT / "output"
DONE_MARKER = "uploaded.txt"   # left behind after output/<slug>/ is cleared post-upload, so re-runs skip it
TOPICS_FILE = Path(__file__).resolve().parent / "topics.txt"
NEXT_TOPIC_FILE = Path(__file__).resolve().parent / "next_topic.txt"   # index into topics.txt to resume from

ANTHROPIC_MODEL = "claude-sonnet-5"   # used for all three LLM calls: beats, code-gen, fix loop
ANTHROPIC_MAX_TOKENS = 8192            # generous headroom for a full Manim scene file

MAX_RENDER_ATTEMPTS = 3
TTS_VOICE = "am_michael"
TTS_SPEED = 1.05
MANIM_QUALITY_FLAG = "-qm"
RENDER_RESOLUTION = "1080,1920"        # forced via CLI so a generated scene can't silently render landscape
MIN_DURATION_RATIO = 0.7               # rendered video must be at least this fraction of the narration's length

YOUTUBE_CLIENT_SECRET = ROOT / "pipeline" / "client_secret.json"
YOUTUBE_TOKEN_FILE = ROOT / "pipeline" / "youtube_token.json"
YOUTUBE_CATEGORY_ID = "27"   
YOUTUBE_PRIVACY_STATUS = "public"
