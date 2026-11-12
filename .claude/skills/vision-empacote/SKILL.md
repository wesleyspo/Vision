---
name: vision-empacote
description: Empacota a instalação num comando e fecha a documentação pública. Usar na fase 7 ou ao falar de instalar, Docker, licença pública ou README de distribuição.
---

Depende das fases 0 a 5 medidas. Não começar antes.

Não reabrir o radar.

- Um comando de instalação. README e licenças das peças adotadas.
- Docker com GPU só se `nvidia-container-toolkit` entrar. Até lá o processo roda no host, onde a GPU já responde.
- Não publicar vídeo, banco, `.env` nem peso. `vision-privacy-check` antes de tornar o repositório público.
- Licenças do que é distribuído: Apache 2.0, MIT, BSD. O ffmpeg do Ubuntu não entra no pacote.
