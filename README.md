# Telugu Business Video Renderer

## Deploy on Railway
1. Add this GitHub repository as a Railway service.
2. Railway detects the Dockerfile and builds the container.
3. In the service Variables, set:
   - `RENDERER_API_KEY` = a secret you create (keep it private).
   - `PUBLIC_BASE_URL` = the service's public Railway HTTPS domain, without a trailing slash.
   - Optional `OUTPUT_DIR` = `/app/videos`.
4. Generate a public domain in Railway Networking. Copy it into `PUBLIC_BASE_URL`, then redeploy.
5. Test `https://YOUR-DOMAIN/health` and expect `{"ok":true,...}`.

## Render API
POST `/render`
Header: `x-renderer-key: YOUR_SECRET`
JSON:
```json
{
  "business_name": "Example Cafe",
  "business_category": "Cafe",
  "voiceover_text": "మీ వ్యాపారం గురించి తెలుగు వాయిస్ ఓవర్...",
  "photo_url": "https://example.com/public-photo.jpg"
}
```
The photo URL must be publicly accessible. Response contains `video_url`.
This initial version creates a vertical video from one photo with Telugu speech and a business-name/category overlay. It does not yet add animated subtitles, music, or logo compositing.
