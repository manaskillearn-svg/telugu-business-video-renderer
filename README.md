Telugu Business Video Renderer v2
This upgrade keeps the existing /render endpoint and x-renderer-key authentication. Old requests with photo_url still work. For a customized multi-scene Reel, send scenes with 3–8 public HTTPS photo URLs, plus the business details and optional logo/subtitles.

Railway variables
RENDERER_API_KEY: keep the existing secret private (rotate it if it was exposed).
PUBLIC_BASE_URL: current Railway public domain, no trailing slash.
Optional OUTPUT_DIR: /app/videos.
Optional FONT_FILE: /usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf.
Optional FONT_LATIN_FILE: /usr/share/fonts/truetype/noto/NotoSans-Regular.ttf.
Example request
POST /render, header x-renderer-key: YOUR_SECRET

{
  "business_name": "Mana Skill",
  "business_category": "Digital Learning",
  "voiceover_text": "మీ భవిష్యత్తుకు కొత్త నైపుణ్యాలు నేర్చుకోండి.",
  "brand_color": "#F59E0B",
  "text_color": "#FFFFFF",
  "logo_url": "https://example.com/logo.png",
  "scenes": [
    {
      "photo_url": "https://example.com/scene1.jpg",
      "headline": "మీ భవిష్యత్తును మార్చుకోండి",
      "subtext": "కొత్త నైపుణ్యాలు నేర్చుకోండి",
      "duration_seconds": 5
    },
    {
      "photo_url": "https://example.com/scene2.jpg",
      "headline": "ప్రాక్టికల్ లెర్నింగ్",
      "subtext": "మీ సమయానికి అనుగుణంగా",
      "duration_seconds": 5
    },
    {
      "photo_url": "https://example.com/scene3.jpg",
      "headline": "ఈరోజే ప్రారంభించండి",
      "subtext": "మరింత సమాచారం కోసం సంప్రదించండి",
      "duration_seconds": 5
    }
  ],
  "subtitles": [
    {"start_seconds": 0, "end_seconds": 3.5, "text": "మీ భవిష్యత్తుకు కొత్త నైపుణ్యాలు"},
    {"start_seconds": 3.5, "end_seconds": 7, "text": "ఈరోజే నేర్చుకోవడం ప్రారంభించండి"}
  ],
  "phone_number": "9000000000",
  "whatsapp_number": "9000000000",
  "address": "Karimnagar"
}
Important limitations
The AI/n8n workflow must supply public HTTPS image URLs and timed subtitle segments.
This version uses still photos with subtle motion, not generated cinematic footage.
The current gTTS voice is an online Telugu voice; voice availability/quality can vary.
Add a Railway Volume mounted at /app/videos before relying on old generated URLs after redeploys.
Do not connect Instagram auto-publishing until output has been reviewed and the business owner has approved it.
