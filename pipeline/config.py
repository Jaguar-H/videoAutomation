from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIM_PY = ROOT / "manim" / ".venv" / "bin" / "python"
QWEN_TTS_PY = ROOT / "Qwen3-TTS" / ".venv" / "bin" / "python"
FFMPEG = "ffmpeg"
OUTPUT_DIR = ROOT / "output"
DONE_MARKER = "uploaded.txt"   # left behind after output/<slug>/ is cleared post-upload, so re-runs skip it
TOPICS_FILE = Path(__file__).resolve().parent / "topics.txt"
NEXT_TOPIC_FILE = Path(__file__).resolve().parent / "next_topic.txt"   # index into topics.txt to resume from

ANTHROPIC_MODEL = "inclusionai/ling-3.0-flash:free"   # via OpenRouter
ANTHROPIC_MAX_TOKENS = 8192            # generous headroom for a full Manim scene file

MAX_RENDER_ATTEMPTS = 3

# Narrator voice: cloned every run from a real recorded reference clip, so the
# narrator sounds the same across every video instead of re-rolling per run.
TTS_CLONE_MODEL = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
TTS_REFERENCE_TEXT = (
    "Lightly lick your left ring finger and slide it against the soft webbing between your "
    "right index and middle finger, lining them up at the same height. Next, straighten out "
    "your ring finger and tuck the rest of your left hand underneath your right. Then, bring "
    "your hands up to your mouth and close your lips into an 'O', lining up the center with "
    "the nail of your left ring finger. After that, press your ring finger into the webbing "
    "to slowly create tension. And when you flick your finger outwards, it pops free from the "
    "webbing, sending the sound into your mouth and letting you do a pop whistle."
)
TTS_REFERENCE_WAV = ROOT / "pipeline" / "zach.wav"
TTS_DEVICE = "mps"
MANIM_QUALITY_FLAG = "-qm"
MIN_DURATION_RATIO = 0.7               # rendered video must be at least this fraction of the narration's length


YOUTUBE_CLIENT_SECRET = ROOT / "pipeline" / "client_secret.json"
YOUTUBE_TOKEN_FILE = ROOT / "pipeline" / "youtube_token.json"
YOUTUBE_CATEGORY_ID = "27"
YOUTUBE_PRIVACY_STATUS = "public"

# Personal Deno server: uploads a video to Cloudinary and returns a fetchable
# URL that auto-expires after 300s -- just long enough to hand off to Instagram.
VIDEO_UPLOAD_SERVER = "https://videoserver.jaguar-h.deno.net"
INSTAGRAM_GRAPH_API = "https://graph.instagram.com"   # Instagram API with Instagram Login (token prefix IGAA...) -- not graph.facebook.com
INSTAGRAM_PROCESS_TIMEOUT_S = 240   # must finish before the Cloudinary link expires at 300s
INSTAGRAM_ACCOUNT_ID = "37418908177723440"   # @edu_guru9, per graph.instagram.com/me
INSTAGRAM_THUMB_OFFSET_MS = 2000   # cover frame offset -- skips the black frame Manim scenes open on
