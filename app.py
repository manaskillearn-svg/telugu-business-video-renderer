import os, re, uuid, subprocess
from pathlib import Path
from typing import Optional, List
import requests
from gtts import gTTS
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl

OUT = Path(os.getenv("OUTPUT_DIR", "/app/videos"))
OUT.mkdir(parents=True, exist_ok=True)
KEY = os.getenv("RENDERER_API_KEY", "")
BASE = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
app = FastAPI(title="Telugu Business Video Renderer")


class Job(BaseModel):
    business_name: str
    business_category: str = ""
    voiceover_text: str
    photo_url: HttpUrl
    logo_url: Optional[str] = ""
    caption: Optional[str] = ""
    on_screen_text: List[str] = []
    visual_direction: str = ""
    format: str = "instagram_reel"
    aspect_ratio: str = "9:16"
    duration_target_seconds: int = 30
    language: str = "te"


def run(args):
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2500:])


@app.get("/health")
def health():
    return {"ok": True, "service": "telugu-business-video-renderer"}


@app.get("/videos/{name}")
def video(name: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.mp4", name):
        raise HTTPException(404)
    p = OUT / name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="video/mp4")


@app.post("/render")
async def render(j: Job, x_renderer_key: str = Header(default="")):
    if not KEY:
        raise HTTPException(503, "Set RENDERER_API_KEY on Railway")
    if x_renderer_key != KEY:
        raise HTTPException(401, "Invalid renderer API key")
    if not BASE:
        raise HTTPException(503, "Set PUBLIC_BASE_URL to this service's public Railway URL")
    if not j.voiceover_text.strip():
        raise HTTPException(400, "voiceover_text required")

    ident = uuid.uuid4().hex
    img = OUT / (ident + ".jpg")
    aud = OUT / (ident + ".mp3")
    mp4 = OUT / (ident + ".mp4")

    try:
        r = requests.get(
            str(j.photo_url),
            timeout=45,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        r.raise_for_status()
        if len(r.content) > 15 * 1024 * 1024:
            raise ValueError("Photo exceeds 15 MB")
        img.write_bytes(r.content)

        # Google Translate TTS through gTTS; language code "te" is Telugu.
        gTTS(text=j.voiceover_text, lang="te").save(str(aud))

        name = re.sub(r"[^\w -]", "", j.business_name)[:45].replace(":", " ")
        cat = re.sub(r"[^\w -]", "", j.business_category)[:35].replace(":", " ")

        vf = (
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            "drawbox=x=0:y=0:w=iw:h=300:color=black@0.55:t=fill,"
            f"drawtext=fontfile=/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf:text='{name}':fontcolor=white:fontsize=58:x=(w-text_w)/2:y=75:borderw=2:bordercolor=black,"
            f"drawtext=fontfile=/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf:text='{cat}':fontcolor=white:fontsize=34:x=(w-text_w)/2:y=180:borderw=2:bordercolor=black,"
            "format=yuv420p"
        )

        run([
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(img),
            "-i", str(aud),
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-tune", "stillimage",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4),
        ])

        return {
            "ok": True,
            "render_id": ident,
            "video_url": f"{BASE}/videos/{ident}.mp4",
        }

    except Exception as e:
        mp4.unlink(missing_ok=True)
        raise HTTPException(500, f"Render failed: {e}")
    finally:
        img.unlink(missing_ok=True)
        aud.unlink(missing_ok=True)
