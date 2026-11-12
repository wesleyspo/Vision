---
name: vision-pipeline
description: Guia para criar ou alterar etapas do pipeline (fonte, detecção, rastreamento, zonas, atributos, grupos, pontuação, armazenamento, gravação). Usar ao mexer em código que processe quadros ou gere eventos.
---

Contratos, já no código:

- Todo consumidor recebe quadro RGB24 empacotado, carimbo monotônico e câmera (`src/vision/quadro.py`).
- Sem fila. `SlotRecente` e `Lugar` em `src/vision/slot.py`: o novo descarta o que ninguém leu. A fonte também descarta o quadro atrasado.
- A unidade de dado da passagem é o cruzamento, e mais adiante a trajetória encerrada, não o quadro.
- Nada sai do processo sem o borrão de `src/vision/privacy/cabeca.py`.
- Linha, limiar, modelo e perfil ficam em `config/`.
- O modelo fica atrás de uma interface pequena: `detection/rfdetr.py`, `tracking/bytetrack.py`.

Caminhos:

| Etapa | Onde | Situação |
| --- | --- | --- |
| Fonte em laço | `sources/arquivo.py`, `sources/ffmpeg.py` | Fase 0 medida |
| Detecção | `detection/rfdetr.py` | Small, recortes de 960 px |
| Rastreio | `tracking/bytetrack.py` | No `contar`, fps do arquivo. No ao vivo, `painel_fps_rastreador` |
| Linha | `zones/linha.py` | Um cruzamento por mudança de lado |
| Ao vivo | `ao_vivo.py` | Slot da fonte, depois borrão, JPEG e banco |
| Lote | `contar.py` | Não grava imagem |

"Possível cliente" é regra sobre sinais, não algo que a câmera vê. Os sinais ficam no evento.

Ao terminar: teste sem modelo, uma corrida no vídeo de teste se a mudança puder alterar qualidade ou velocidade, e o progresso.

Não reabrir ESCOPO, radar e servidor se [docs/AGORA.md](../../../docs/AGORA.md) já tiver a decisão. Atributos, grupos, perfil e gravação têm skill própria e não entram cedo.
