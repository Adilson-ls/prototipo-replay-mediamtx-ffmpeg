#!/usr/bin/env bash
# Sobe o protótipo completo: MediaMTX + câmera simulada + portal/botão.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p recordings clips

./bin/mediamtx mediamtx.yml &
MTX=$!
sleep 2
./camera-sim.sh &
CAM=$!
python3 replay_server.py &
SRV=$!
trap 'kill $MTX $CAM $SRV 2>/dev/null || true' EXIT INT TERM

echo "Portal:  http://localhost:8091"
echo "Live HLS: http://localhost:8888/quadra1"
echo "Botão:   curl -X POST 'http://localhost:8091/replay?seconds=15'"
wait
