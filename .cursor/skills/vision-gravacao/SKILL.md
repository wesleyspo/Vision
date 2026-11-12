---
name: vision-gravacao
description: Grava vídeo anotado já anonimizado, em segmentos, dentro da cota de 100 GB. Usar na fase 3 ou ao falar de gravação, segmento ou retenção.
---

A cota está decidida: 100 GB em `cota_bytes`, para evento, foto e vídeo juntos. Código da limpeza: `src/vision/storage/cota.py`, função `liberar`. Apaga a mídia mais antiga. O banco de eventos só sai se, sozinho, passar da cota.

Não reabrir o servidor para escolher prazo. Não perguntar quantos dias.

- Nada é gravado se o borrão falhar.
- Código: `src/vision/storage/gravacao.py`. Segmentos de 30 s, libx264, sem NVENC, em `data/recordings/`. Fotos em `data/snapshots/`.
- Chamar `liberar` depois de cada segmento.
- NVENC existe no driver e não foi medido. A GPU fica com a detecção.
- O ffmpeg do sistema pode codificar. Não distribuir o binário.
