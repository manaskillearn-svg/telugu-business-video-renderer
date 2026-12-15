Telugu Business VideoRenderer v2.1
CChangesInstalls Noto Telugu fonts and fontconfig in the Docker image.
Resolves the actual Telugu font path at startup and reports it at /health.
Uses FFmpeg text_shaping=1 for Telugu drawtext rendering.
Treats an empty logo_url as no logo (avoids the previous 422 validation error).
Allows a single scene up to 60 seconds and caps total video duration at 60 seconds (fixes the 25-second fallback scene failure).
Keeps the /render, /health, and /videos/{name} endpoints and x-renderer-key header.
Railway environment variables
Keep your existing values:

RENDERER_API_KEY
PUBLIC_BASE_URL = your current Railway public domain, without a trailing slash
Optional: OUTPUT_DIR=/app/videos
Deploy
Upload/replace app.py, Dockerfile, and requirements.txt in the existing GitHub repository. Railway should redeploy from GitHub.

After deploy, check /health. Expected response includes: "version":"2.1.0" and a "telugu_font" filename.

Do not publish automatically until you review a newly generated videoVideoideo
