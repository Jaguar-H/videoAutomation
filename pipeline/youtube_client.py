from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def get_credentials() -> Credentials:
    creds = None
    if config.YOUTUBE_TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(config.YOUTUBE_TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(config.YOUTUBE_CLIENT_SECRET), SCOPES)
            creds = flow.run_local_server(port=0)
        config.YOUTUBE_TOKEN_FILE.write_text(creds.to_json())
    return creds


def build_title(topic: str) -> str:
    return f"{topic[:90]} #Shorts"


def build_description(beats: list[dict]) -> str:
    script = " ".join(b["narration_text"] for b in beats)
    return f"{script}\n\n#STEM #Science #Math #Physics #Coding #ComputerScience #Education #Explained #Shorts #YouTubeShorts #LearnOnYouTube #Learn #Tutorial #HowTo #Programming #Technology #Engineering #Maths #ScienceExplained #ScienceShorts #CodingShorts #PhysicsShorts #ComputerScienceShorts #EducationShorts #ExplainedShorts #LearnOnYouTubeShorts #LearnShorts #TutorialShorts #HowToShorts #ProgrammingShorts #TechnologyShorts #EngineeringShorts #MathsShorts #ScienceExplainedShorts #ScienceShorts #CodingShorts #PhysicsShorts #ComputerScienceShorts #EducationShorts #ExplainedShorts #LearnOnYouTubeShorts #LearnShorts #TutorialShorts #HowToShorts #ProgrammingShorts #TechnologyShorts #EngineeringShorts #MathsShorts #ScienceExplainedShorts"


def upload_short(video_path: Path, title: str, description: str) -> str:
    youtube = build("youtube", "v3", credentials=get_credentials())
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "categoryId": config.YOUTUBE_CATEGORY_ID,
        },
        "status": {
            "privacyStatus": config.YOUTUBE_PRIVACY_STATUS,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    return f"https://youtu.be/{response['id']}"
