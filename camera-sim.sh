#!/usr/bin/env bash
# Câmera simulada: publica vídeo de teste com relógio no MediaMTX.
# Na arena, quem publica é a câmera IP real (RTSP) — este script sai de cena.
set -euo pipefail
exec ffmpeg -nostdin -hide_banner -loglevel warning -re \
  -f lavfi -i "testsrc2=size=1280x720:rate=30" \
  -f lavfi -i "sine=frequency=440:sample_rate=48000" \
  -vf "drawtext=text='QUADRA 1 %{localtime\\:%H\\\\\\:%M\\\\\\:%S}':fontsize=48:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=12:x=24:y=24" \
  -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 30 -keyint_min 30 -sc_threshold 0 -b:v 2500k \
  -c:a aac -b:a 96k \
  -f rtsp -rtsp_transport tcp rtsp://localhost:8554/quadra1
