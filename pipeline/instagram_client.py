import os
import time
from pathlib import Path

import requests

import config

INSTAGRAM_ACCOUNT_ID = config.INSTAGRAM_ACCOUNT_ID
INSTAGRAM_ACCESS_TOKEN = os.environ["INSTAGRAM_API_KEY"]

POLL_INTERVAL_S = 5


def build_caption(beats: list[dict]) -> str:
    script = " ".join(b["narration_text"] for b in beats)
    return f"{script}\n\n#Shorts #Reels #STEM #Science #Math #Physics #Coding #Education #LearnOnInstagram"


def _host_temporarily(video_path: Path) -> tuple[str, str]:
    with open(video_path, "rb") as f:
        resp = requests.post(f"{config.VIDEO_UPLOAD_SERVER}/upload", files={"file": f}, timeout=60)
    resp.raise_for_status()
    upload = resp.json()
    signature = upload["signature"]

    resp = requests.get(upload["link"], timeout=10)
    resp.raise_for_status()
    return resp.json()["url"], signature


def _wait_until_ready(creation_id: str) -> None:
    deadline = time.monotonic() + config.INSTAGRAM_PROCESS_TIMEOUT_S
    while time.monotonic() < deadline:
        resp = requests.get(
            f"{config.INSTAGRAM_GRAPH_API}/{creation_id}",
            params={"fields": "status_code", "access_token": INSTAGRAM_ACCESS_TOKEN},
            timeout=10,
        )
        resp.raise_for_status()
        status = resp.json()["status_code"]
        if status == "FINISHED":
            return
        if status == "ERROR":
            raise RuntimeError(f"Instagram failed to process video (creation_id={creation_id})")
        time.sleep(POLL_INTERVAL_S)
    raise TimeoutError(f"Instagram video processing timed out (creation_id={creation_id})")


def publish_reel(video_path: Path, caption: str) -> str:
    video_url, signature = _host_temporarily(video_path)

    create = requests.post(
        f"{config.INSTAGRAM_GRAPH_API}/{INSTAGRAM_ACCOUNT_ID}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "thumb_offset": config.INSTAGRAM_THUMB_OFFSET_MS,
            "access_token": INSTAGRAM_ACCESS_TOKEN,
        },
        timeout=30,
    )
    create.raise_for_status()
    creation_id = create.json()["id"]

    _wait_until_ready(creation_id)

    publish = requests.post(
        f"{config.INSTAGRAM_GRAPH_API}/{INSTAGRAM_ACCOUNT_ID}/media_publish",
        data={"creation_id": creation_id, "access_token": INSTAGRAM_ACCESS_TOKEN},
        timeout=30,
    )
    publish.raise_for_status()
    media_id = publish.json()["id"]

    permalink = requests.get(
        f"{config.INSTAGRAM_GRAPH_API}/{media_id}",
        params={"fields": "permalink", "access_token": INSTAGRAM_ACCESS_TOKEN},
        timeout=10,
    )
    permalink.raise_for_status()

    requests.delete(f"{config.VIDEO_UPLOAD_SERVER}/video/{signature}", timeout=10).raise_for_status()

    return permalink.json()["permalink"]
