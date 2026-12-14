"""Subida a YouTube con la YouTube Data API v3 (OAuth con refresh token)."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def _access_token() -> str:
    client = json.loads(os.environ["GOOGLE_OAUTH_CLIENT_JSON"])
    client = client.get("installed") or client.get("web") or client
    data = urllib.parse.urlencode(
        {
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        }
    ).encode()
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=data)) as r:
        return json.load(r)["access_token"]


def upload_video(video: Path, meta: dict, publish_at: str | None) -> str:
    """Sube el vídeo privado y, si hay fecha, lo programa. Devuelve el id del vídeo."""
    token = _access_token()
    status = {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
    }
    if publish_at:
        status["publishAt"] = publish_at  # ISO 8601 en UTC, p. ej. 2026-12-14T17:00:00Z
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta.get("tags", []),
            "categoryId": meta.get("category_id", "27"),
            "defaultLanguage": meta.get("language", "es"),
            "defaultAudioLanguage": meta.get("language", "es"),
        },
        "status": status,
    }
    size = video.stat().st_size
    init = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
    )
    with urllib.request.urlopen(init) as r:
        location = r.headers["Location"]
    put = urllib.request.Request(
        location, data=video.read_bytes(), method="PUT",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
    )
    with urllib.request.urlopen(put, timeout=1800) as r:
        return json.load(r)["id"]


def set_thumbnail(video_id: str, thumb: Path) -> None:
    token = _access_token()
    req = urllib.request.Request(
        f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
        data=thumb.read_bytes(), method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
    )
    try:
        urllib.request.urlopen(req).read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read()[:600]!r}") from None


def delete_video(video_id: str) -> None:
    req = urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?id={video_id}", method="DELETE",
                                 headers={"Authorization": f"Bearer {_access_token()}"})
    urllib.request.urlopen(req).read()
