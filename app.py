import os
import re
import uuid
import subprocess
from pathlib import Path
from typing import Optional, List
from urllib.parse import urlparse

import requests
from gtts import gTTS
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl, Field, field_validator

OUT = Path(os.getenv("OUTPUT_DIR", "/app/videos"))
OUT.mkdir(parents=True, exist_ok=True)
KEY = os.getenv("RENDERER_API_KEY", "")
BASE = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_SCENES = 8
MAX_TOTAL_SECONDS = 60

def find_font(telugu=True):
    env_name = "FONT_FILE" if telugu else "FONT_LATIN_FILE"
    configured = os.getenv(env_name)
    if configured and Path(configured).is_file():
        return configured
    family = "Noto Sans Telugu" if telugu else "Noto Sans"
    try:
        found = subprocess.run(
            ["fc-match", "-f", "%{file}", family],
            capture_output=True, text=True, check=True
        ).stdout.strip()
        if found and Path(found).is_file():
            return found
    except Exception:
        pass
    patterns = ["*Telugu*.ttf", "*Telugu*.otf"] if telugu else ["NotoSans-Regular.ttf", "*Sans*.ttf"]
    for pattern in patterns:
        matches = list(Path("/usr/share/fonts").rglob(pattern))
        if matches:
            return str(matches[0])
    raise RuntimeError(f"Required font not found: {family}. Install fonts-noto-core.")

FONT = find_font(True)
FONT_LATIN = find_font(False)

app = FastAPI(title="Telugu Business Video Renderer", version="2.2.0")

class Scene(BaseModel):
    photo_url: HttpUrl
    headline: str = ""
    subtext: str = ""
    duration_seconds: int = Field(default=5, ge=2, le=60)

class Subtitle(BaseModel):
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    text: str

class Job(BaseModel):
    business_name: str
    business_category: str = ""
    voiceover_text: str
    photo_url: Optional[HttpUrl] = None
    scenes: List[Scene] = []
    logo_url: Optional[HttpUrl] = None
    brand_color: str = "#F59E0B"
    text_color: str = "#FFFFFF"
    offer_text: str = ""
    phone_number: str = ""
    whatsapp_number: str = ""
    address: str = ""
    instagram_handle: str = ""
    caption: str = ""
    on_screen_text: List[str] = []
    subtitles: List[Subtitle] = []
    duration_target_seconds: int = Field(default=25, ge=8, le=60)
    language: str = "te"

    @field_validator("logo_url", mode="before")
    @classmethod
    def empty_logo_is_none(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return value

def run(args):
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout)[-3500:])

def safe_text(value: str, limit: int = 100) -> str:
    return (value or "").replace("\n", " ").replace("\r", " ").strip()[:limit]

def ff_escape(value: str) -> str:
    return (value.replace("\\", r"\\").replace(":", r"\:")
                 .replace("'", r"\'").replace("%", r"\%")
                 .replace(",", r"\,").replace("[", r"\[")
                 .replace("]", r"\]"))

def font_escape(path: str) -> str:
    return path.replace("\\", r"\\").replace(":", r"\:")

def contains_telugu(value: str) -> bool:
    return any("\u0C00" <= ch <= "\u0C7F" for ch in (value or ""))

def cta_lines(job: "Job") -> list[str]:
    # Separate each contact item so it never runs off the edge of the frame.
    raw = [
        job.offer_text,
        ("Phone: " + job.phone_number) if job.phone_number else "",
        ("WhatsApp: " + job.whatsapp_number) if job.whatsapp_number else "",
        job.address,
        ("Instagram: " + job.instagram_handle) if job.instagram_handle else "",
    ]
    lines = []
    for item in raw:
        item = safe_text(item, 90)
        if not item:
            continue
        # A conservative character limit keeps Telugu and Latin text inside 1080px.
        limit = 34 if contains_telugu(item) else 42
        words = item.split()
        current = ""
        for word in words:
            candidate = (current + " " + word).strip()
            if len(candidate) > limit and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines[:5]

def valid_color(value: str, fallback: str) -> str:
    return value if re.fullmatch(r"#[0-9A-Fa-f]{6}", value or "") else fallback

def download_image(url: str, path: Path):
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("Photo/logo URLs must use HTTPS")
    response = requests.get(url, timeout=45, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    if not response.headers.get("content-type", "").lower().startswith("image/"):
        raise ValueError("Photo URL did not return an image")
    if len(response.content) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds 15 MB")
    path.write_bytes(response.content)

def srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def write_srt(items: List[Subtitle], path: Path, total_duration: float):
    lines = []
    for i, item in enumerate(items, 1):
        start = min(float(item.start_seconds), total_duration)
        end = min(float(item.end_seconds), total_duration)
        if end > start:
            lines += [str(i), f"{srt_time(start)} --> {srt_time(end)}", safe_text(item.text, 180), ""]
    path.write_text("\n".join(lines), encoding="utf-8")

def drawtext(font, text, color, size, x, y, extra=""):
    # text_shaping=1 is important for Telugu conjuncts and vowel signs.
    return (f"drawtext=fontfile='{font_escape(font)}':text='{ff_escape(text)}':"
            f"fontcolor={color}:fontsize={size}:x={x}:y={y}:"
            f"text_shaping=1:{extra}")

def make_scene_clip(image_path: Path, clip_path: Path, scene: Scene,
                    index: int, total: int, brand: str, text_color: str,
                    business_name: str, category: str, final_cta: str):
    duration = int(scene.duration_seconds)
    headline = safe_text(scene.headline or business_name, 70)
    subtext = safe_text(scene.subtext or category, 90)
    zoom = "min(zoom+0.0008,1.12)" if index % 2 == 0 else "if(eq(on,1),1.12,max(zoom-0.0008,1.0))"
    accent = "0x" + brand.lstrip("#") + "@0.95"
    filters = [
        "scale=1200:2134:force_original_aspect_ratio=increase",
        "crop=1080:1920",
        f"zoompan=z='{zoom}':d={duration*25}:s=1080x1920:fps=25",
        f"drawbox=x=0:y=0:w=iw:h=18:color={accent}:t=fill",
        "drawbox=x=0:y=0:w=iw:h=420:color=black@0.48:t=fill",
        drawtext(FONT_LATIN, business_name[:42], text_color, 40, "(w-text_w)/2", "72", "borderw=2:bordercolor=black@0.6"),
        drawtext(FONT, headline, text_color, 40, "(w-text_w)/2", "175", "box=1:boxcolor=black@0.25:boxborderw=14"),
    ]
    if subtext:
        filters.append(drawtext(FONT, subtext, text_color, 29, "(w-text_w)/2", "285", "borderw=2:bordercolor=black@0.5"))
    if index == total - 1 and final_cta:
        # Keep the CTA inside a dedicated footer card; render each line separately.
        filters += [
            "drawbox=x=35:y=1430:w=1010:h=440:color=black@0.78:t=fill",
            f"drawbox=x=35:y=1430:w=12:h=440:color={accent}:t=fill",
        ]
        # final_cta is built from business contact fields. Split at separators,
        # then select the correct font for each script (Telugu or Latin).
        footer_items = [safe_text(part, 90) for part in final_cta.split("  |  ") if safe_text(part, 90)]
        y = 1485
        for item in footer_items[:5]:
            use_telugu_font = contains_telugu(item)
            footer_font = FONT if use_telugu_font else FONT_LATIN
            footer_size = 27 if use_telugu_font else 29
            filters.append(drawtext(
                footer_font, item, text_color, footer_size,
                "(w-text_w)/2", str(y),
                "borderw=1:bordercolor=black@0.7"
            ))
            y += 68
    filters.append("format=yuv420p")
    run(["ffmpeg", "-y", "-loop", "1", "-i", str(image_path),
         "-vf", ",".join(filters), "-t", str(duration), "-r", "25",
         "-an", "-c:v", "libx264", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", str(clip_path)])

@app.get("/health")
def health():
    return {"ok": True, "service": "telugu-business-video-renderer",
            "version": "2.2.0", "telugu_font": Path(FONT).name}

@app.get("/videos/{name}")
def video(name: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.mp4", name):
        raise HTTPException(404)
    path = OUT / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="video/mp4", filename=name)

@app.post("/render")
async def render(job: Job, x_renderer_key: str = Header(default="")):
    if not KEY:
        raise HTTPException(503, "Set RENDERER_API_KEY on Railway")
    if x_renderer_key != KEY:
        raise HTTPException(401, "Invalid renderer API key")
    if not BASE:
        raise HTTPException(503, "Set PUBLIC_BASE_URL to this service's public Railway URL")
    if not job.voiceover_text.strip():
        raise HTTPException(400, "voiceover_text is required")
    scenes = job.scenes[:MAX_SCENES]
    if not scenes:
        if not job.photo_url:
            raise HTTPException(400, "Provide either scenes[] or photo_url")
        scenes = [Scene(photo_url=job.photo_url, headline=job.business_name,
                        subtext=job.business_category,
                        duration_seconds=job.duration_target_seconds)]
    total_duration = sum(s.duration_seconds for s in scenes)
    if total_duration > MAX_TOTAL_SECONDS:
        raise HTTPException(422, f"Total scene duration cannot exceed {MAX_TOTAL_SECONDS} seconds")
    ident = uuid.uuid4().hex
    work = OUT / ident
    work.mkdir(parents=True, exist_ok=True)
    final_video = OUT / f"{ident}.mp4"
    audio = work / "voice.mp3"
    concat_file = work / "concat.txt"
    srt_file = work / "captions.srt"
    brand = valid_color(job.brand_color, "#F59E0B")
    text_color = valid_color(job.text_color, "#FFFFFF")
    final_cta = "  |  ".join(x for x in [
        job.offer_text, job.phone_number,
        ("WhatsApp: " + job.whatsapp_number) if job.whatsapp_number else "",
        job.address,
        ("Instagram: " + job.instagram_handle) if job.instagram_handle else ""
    ] if x)
    try:
        clips = []
        for i, scene in enumerate(scenes):
            image_path = work / f"scene_{i}.jpg"
            clip_path = work / f"clip_{i}.mp4"
            download_image(str(scene.photo_url), image_path)
            make_scene_clip(image_path, clip_path, scene, i, len(scenes),
                            brand, text_color, safe_text(job.business_name, 48),
                            safe_text(job.business_category, 40), final_cta)
            clips.append(clip_path)
        gTTS(text=job.voiceover_text, lang="te").save(str(audio))
        concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips), encoding="utf-8")
        slideshow = work / "slideshow.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
             "-c", "copy", str(slideshow)])
        if job.logo_url:
            logo = work / "logo.png"
            download_image(str(job.logo_url), logo)
            with_logo = work / "with_logo.mp4"
            run(["ffmpeg", "-y", "-i", str(slideshow), "-i", str(logo),
                 "-filter_complex", "[1:v]scale=180:-1[logo];[0:v][logo]overlay=W-w-55:55:format=auto",
                 "-c:v", "libx264", "-preset", "veryfast", "-c:a", "copy", str(with_logo)])
            slideshow = with_logo
        inputs = ["-i", str(slideshow), "-i", str(audio)]
        vf = []
        if job.subtitles:
            write_srt(job.subtitles, srt_file, float(total_duration))
            vf = ["-vf", f"subtitles={srt_file.as_posix()}:force_style='FontName=Noto Sans Telugu,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=180'"]
        run(["ffmpeg", "-y", *inputs, *vf, "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
             "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(final_video)])
        return {"ok": True, "render_id": ident,
                "video_url": f"{BASE}/videos/{ident}.mp4",
                "duration_target_seconds": int(total_duration),
                "scene_count": len(scenes), "captions_added": bool(job.subtitles),
                "logo_added": bool(job.logo_url), "version": "2.2.0"}
    except Exception as exc:
        final_video.unlink(missing_ok=True)
        raise HTTPException(500, f"Render failed: {str(exc)}")
    finally:
        for path in work.glob("*"):
            path.unlink(missing_ok=True)
        work.rmdir()
