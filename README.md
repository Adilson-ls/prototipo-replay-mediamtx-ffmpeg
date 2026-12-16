# Protótipo de replay — MediaMTX + FFmpeg

Prova de conceito do sistema de replay de quadra com peças open-source
(MediaMTX MIT + FFmpeg), montado e testado em 16/12/2026.

![Frame do clipe gerado no teste, com overlay de arena e patrocinador](frame-teste.jpg)

## O que ele faz

```
câmera IP (RTSP) ──► MediaMTX grava buffer circular (2h) ──► live HLS/WebRTC
                              │
botoeira ESP32 ──POST /replay──► servidor pede os últimos 15s ao MediaMTX
                              ──► FFmpeg aplica overlay (arena + patrocinador)
                              ──► clipe horizontal + vertical no portal (QR Code)
```

## Rodar (com câmera simulada)

Requisitos: `ffmpeg`, `python3` e o binário do MediaMTX em `bin/`
(baixe em https://github.com/bluenviron/mediamtx/releases — arquivo
`mediamtx_<versão>_linux_amd64.tar.gz`).

```bash
chmod +x start.sh camera-sim.sh
./start.sh
# Portal:   http://localhost:8091
# Live HLS: http://localhost:8888/quadra1
# Botão:    curl -X POST 'http://localhost:8091/replay?seconds=15'
```

Espere ~20 segundos de gravação antes do primeiro clique.

## Trocar a câmera simulada pela real

1. No `mediamtx.yml`, configure o path com a fonte RTSP da câmera
   (exemplo comentado no topo do arquivo) — câmera PoE com H.264,
   keyframe a cada 1–2s para corte preciso.
2. Não rode o `camera-sim.sh`.
3. Uma quadra = um path (`quadra1`, `quadra2`, ...), cada um com seu
   `recordPath`. O servidor aceita `COURT=quadra2` por variável de ambiente
   (na versão final, a quadra vem no corpo do POST da botoeira).

## Botoeira ESP32 (trecho essencial)

```cpp
HTTPClient http;
http.begin("http://192.168.1.10:8091/replay?seconds=15");
int code = http.POST("");
http.end();
```

Na versão final: token por dispositivo, fila offline se o servidor não
responder e LED de confirmação — como no firmware já desenhado na Etapa 4.

## Variáveis do servidor

| Variável | Padrão | Uso |
|---|---|---|
| `ARENA_NAME` | Arena Exemplo | texto do overlay |
| `SPONSOR_NAME` | Patrocinador | texto do overlay |
| `COURT` | quadra1 | path no MediaMTX |
| `PORT` | 8091 | portal/botão |
| `MEDIAMTX_PLAYBACK` | http://localhost:9996 | API de playback |

## O que falta para virar produto

- Upload do clipe para nuvem (R2/S3) com fila offline e expiração (retenção).
- Portal público por arena/quadra com QR Code, busca e compartilhar.
- Painel da arena (status de câmera/botoeira, overlay, patrocinadores).
- Multi-quadra e multi-arena (o SaaS das Etapas 1–5).
- Autenticação da botoeira e do painel, HTTPS, backup e monitoramento.
- Live com placar (MediaMTX já entrega HLS/WebRTC; falta o placar/overlay).
