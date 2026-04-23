# yt-dlp wrapper for WatchParty

Cobalt v10 policy-removed xhamster / pornhub / xvideos / redtube / youporn /
spankbang extractors. yt-dlp's core still supports all of them. This is a
~40-line Flask wrapper around yt-dlp that speaks the same API shape as Cobalt,
so the existing Worker code works unchanged — you just swap what `COBALT_URL`
points to.

## API

```
POST /
{ "url": "https://...", "videoQuality": "720" }
```

Returns (on success):
```json
{ "status": "stream", "url": "https://direct-cdn...", "filename": "video title" }
```

Or (on failure):
```json
{ "status": "error", "error": { "code": "error.extraction", "message": "..." } }
```

## Deploying on Render

### Option A: Deploy from a public GitHub repo (recommended)

1. Create a public GitHub repo, e.g. `wp-ytdlp`.
2. Copy these three files into the repo root:
   - `app.py`
   - `requirements.txt`
   - `Dockerfile`
3. Commit and push.
4. In Render: **New +** → **Web Service** → connect your GitHub → pick the repo.
5. Render auto-detects the Dockerfile. Set:
   - **Region:** Singapore
   - **Instance Type:** Free
   - **Port:** `9000`
   - Env vars: (none required — defaults are fine; `DURATION_LIMIT=10800` optional)
6. Click **Create Web Service**. ~3 min for first build (installs yt-dlp + ffmpeg).

### Option B: If you don't want to use GitHub

Render also accepts public Git URLs without GitHub OAuth. On the Web Service form,
pick **"Public Git Repository"** and paste any public repo URL that contains the
three files above.

## Point the Worker at it

```powershell
cd D:\Projects\watchparty\worker
npx wrangler secret put COBALT_URL
# paste: https://wp-ytdlp-XXXX.onrender.com
npx wrangler deploy
```

`/health` on the Worker should still show `cobalt: true`. The Worker's
`cobaltExtract()` already accepts our `status: "stream"` response — no Worker
code changes needed.

## Keeping yt-dlp fresh

yt-dlp ships ~weekly updates as sites change. Because `requirements.txt` uses
`>=`, every Render redeploy (manual "Clear build cache & deploy") picks up the
latest yt-dlp. If you want automatic weekly rebuilds, add a cron ping in Render.

## Local test

```bash
cd worker/ytdlp
docker build -t wp-ytdlp .
docker run --rm -p 9000:9000 wp-ytdlp

# in another terminal:
curl -X POST localhost:9000/ -H "Content-Type: application/json" \
  -d '{"url":"https://xhamster19.com/videos/.../xhHoAhX"}'
```

## Replacing the Render Cobalt service

You have two options:

1. **Replace**: Edit your existing Cobalt Render service — change image from
   `ghcr.io/imputnet/cobalt:10` to a Docker image of this wrapper, or switch
   the service to "Build from repo" mode. Point the same service at this code.
2. **Run both**: Deploy this as a *second* Render service. Worker hits this
   one (which covers everything yt-dlp supports — 1800+ sites). Cobalt's
   tunnel mode (proxy through their server) becomes unused.

Replace is simpler. yt-dlp covers everything Cobalt v10 does, plus the adult
tubes it removed.
