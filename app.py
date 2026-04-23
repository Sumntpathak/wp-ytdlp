"""
Minimal yt-dlp HTTP wrapper exposing a Cobalt-v10-compatible API shape.

Why: Cobalt v10 policy-removed xhamster/pornhub/xvideos/redtube/youporn/
spankbang extractors. yt-dlp's core still supports all of them. We wrap
yt-dlp behind a tiny Flask server so the existing CF Worker's cobaltExtract()
can talk to us without code changes.

Response shape (matches Cobalt v10):
  { "status": "stream", "url": "<direct-playable-url>" }  -- success
  { "status": "error",  "error": { "code": "..." } }      -- failure
"""

import os
import traceback
from flask import Flask, request, jsonify
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

app = Flask(__name__)

DURATION_LIMIT = int(os.environ.get("DURATION_LIMIT", "10800"))


def _pick_best(info, quality_cap):
    """Choose a single playable URL a browser <video> can handle natively."""
    formats = info.get("formats") or [info]
    candidates = []
    for f in formats:
        url = f.get("url")
        if not url:
            continue
        vcodec = f.get("vcodec") or ""
        acodec = f.get("acodec") or ""
        candidates.append({
            "url": url,
            "height": f.get("height") or 0,
            "muxed": vcodec and vcodec != "none" and acodec and acodec != "none",
            "ext": (f.get("ext") or "").lower(),
            "proto": (f.get("protocol") or "").lower(),
        })
    if not candidates:
        return None

    def score(c):
        s = 0
        if c["height"] and c["height"] > quality_cap:
            s -= 10000 + c["height"]  # prefer under cap
        else:
            s += c["height"]
        if c["muxed"]:
            s += 5000                 # strongly prefer single-file (A+V muxed)
        if c["ext"] == "mp4":
            s += 100                  # browser codec sweet spot
        if c["proto"].startswith("m3u8"):
            s += 200                  # HLS is usually muxed + proxy-rewriteable
        return s

    candidates.sort(key=score, reverse=True)
    best = candidates[0]
    kind = "hls" if best["proto"].startswith("m3u8") or best["url"].split("?")[0].endswith(".m3u8") else "mp4"
    return best["url"], kind


@app.get("/")
def index():
    return jsonify({
        "service": "yt-dlp-wrapper",
        "cobalt_compat": True,
        "duration_limit": DURATION_LIMIT,
    })


@app.get("/health")
def health():
    return jsonify({"ok": True})


@app.post("/")
def resolve():
    body = request.get_json(silent=True) or {}
    url = body.get("url")
    if not url or not isinstance(url, str):
        return jsonify({"status": "error", "error": {"code": "error.api.link.invalid"}}), 400

    try:
        q = int(str(body.get("videoQuality", "720")).replace("p", ""))
    except (TypeError, ValueError):
        q = 720

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "nocheckcertificate": True,
        "noplaylist": True,
        "format": f"best[height<={q}]/best",
    }

    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except DownloadError as e:
        return jsonify({"status": "error", "error": {"code": "error.extraction", "message": str(e)}}), 502
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "error": {"code": "error.unknown", "message": str(e)}}), 500

    if info.get("duration") and info["duration"] > DURATION_LIMIT:
        return jsonify({"status": "error", "error": {"code": "error.duration"}}), 400

    picked = _pick_best(info, q)
    if not picked:
        return jsonify({"status": "error", "error": {"code": "error.no_formats"}}), 500

    stream_url, _kind = picked
    return jsonify({
        "status": "stream",
        "url": stream_url,
        "filename": info.get("title"),
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("API_PORT", "9000")))
