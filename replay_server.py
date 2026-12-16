#!/usr/bin/env python3
"""Protótipo de replay: botão -> corta os últimos N segundos -> overlay -> portal.

Fluxo (igual ao da arena):
  câmera RTSP -> MediaMTX grava buffer circular -> botoeira ESP32 faz POST /replay
  -> servidor pede o trecho ao MediaMTX (playback) -> FFmpeg aplica overlay
  -> clipe horizontal + vertical aparece no portal (QR Code aponta para cá).
"""
import json
import os
import subprocess
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
CLIPS = BASE / "clips"
CLIPS.mkdir(exist_ok=True)
MEDIAMTX_PLAYBACK = os.environ.get("MEDIAMTX_PLAYBACK", "http://localhost:9996")
COURT = os.environ.get("COURT", "quadra1")
ARENA = os.environ.get("ARENA_NAME", "Arena Exemplo")
SPONSOR = os.environ.get("SPONSOR_NAME", "Patrocinador")
PORT = int(os.environ.get("PORT", "8091"))


def fetch_segment(seconds: int) -> Path:
    """Pede ao MediaMTX os últimos `seconds` segundos gravados."""
    start = datetime.now(timezone.utc) - timedelta(seconds=seconds + 2)
    qs = urllib.parse.urlencode(
        {"path": COURT, "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "duration": seconds}
    )
    raw = CLIPS / "_raw.mp4"
    with urllib.request.urlopen(f"{MEDIAMTX_PLAYBACK}/get?{qs}", timeout=30) as resp:
        raw.write_bytes(resp.read())
    if raw.stat().st_size < 10_000:
        raise RuntimeError("MediaMTX devolveu trecho vazio — a câmera está publicando?")
    return raw


def make_clips(seconds: int) -> dict:
    raw = fetch_segment(seconds)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    horizontal = CLIPS / f"replay-{stamp}.mp4"
    vertical = CLIPS / f"replay-{stamp}-vertical.mp4"
    label = f"REPLAY  {ARENA}  |  {SPONSOR}"
    draw = (
        f"drawtext=text='{label}':fontsize=34:fontcolor=white:"
        "box=1:boxcolor=black@0.55:boxborderw=10:x=(w-text_w)/2:y=h-text_h-24"
    )
    common = ["-y", "-hide_banner", "-loglevel", "error", "-i", str(raw)]
    subprocess.run(
        ["ffmpeg", *common, "-vf", draw, "-c:v", "libx264", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(horizontal)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", *common, "-vf",
         f"crop=ih*9/16:ih,scale=720:1280,{draw.replace('fontsize=34', 'fontsize=30')}",
         "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-movflags", "+faststart", str(vertical)],
        check=True,
    )
    raw.unlink(missing_ok=True)
    return {"horizontal": horizontal.name, "vertical": vertical.name, "seconds": seconds}


def portal_html() -> bytes:
    items = sorted(CLIPS.glob("replay-*.mp4"), reverse=True)
    cards = "".join(
        f'<div class="card"><video controls preload="metadata" src="/clips/{p.name}"></video>'
        f'<p>{p.name}</p><a href="/clips/{p.name}" download>Baixar / compartilhar</a></div>'
        for p in items
    ) or "<p>Nenhum replay ainda. Aperte o botão!</p>"
    html = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Replays — {ARENA}</title>
<style>body{{font-family:system-ui;margin:0;background:#0f172a;color:#e2e8f0}}
main{{max-width:720px;margin:auto;padding:20px}}button{{width:100%;padding:18px;font-size:20px;
border:0;border-radius:14px;background:#22c55e;color:#052e16;font-weight:700;cursor:pointer}}
.card{{background:#1e293b;border-radius:14px;padding:12px;margin:16px 0}}
video{{width:100%;border-radius:10px}}a{{color:#38bdf8}}</style></head>
<body><main><h1>Replays — {ARENA}</h1>
<button onclick="fetch('/replay?seconds=15',{{method:'POST'}}).then(()=>location.reload())">
🔘 Apertar botão da quadra (últimos 15s)</button>
{cards}</main></body></html>"""
    return html.encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            body = portal_html()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith("/clips/"):
            name = Path(urllib.parse.unquote(self.path[7:])).name
            file = CLIPS / name
            if not file.exists():
                self.send_error(404)
                return
            data = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif self.path == "/health":
            self._json({"ok": True, "court": COURT})
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/replay":
            self.send_error(404)
            return
        seconds = int(urllib.parse.parse_qs(parsed.query).get("seconds", ["15"])[0])
        seconds = max(5, min(seconds, 120))
        try:
            self._json({"ok": True, **make_clips(seconds)})
        except Exception as exc:  # devolve o erro para a botoeira/painel
            self._json({"ok": False, "error": str(exc)}, status=500)

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(fmt % args)


if __name__ == "__main__":
    print(f"Portal de replays em http://localhost:{PORT}  (POST /replay?seconds=15)")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
