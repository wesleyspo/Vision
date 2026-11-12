---
name: vision-model-eval
description: Mede e compara candidatos no vídeo de teste e no hardware real. Usar antes de adotar um modelo, ao trocar de modelo ou hardware, e para os critérios das fases 1 e 4.
---

Critérios e o que já foi medido estão em docs/AGORA.md. Não reconstituir o hardware nem o radar. A fase 1 do diurno já passou. O atraso do painel é `atraso_ms` em `/estado`, lido no navegador, e o limite é 1 s.

Vídeos em `data/videos/` (diurno e noturno); gabarito em `data/labels/`, manual ou pré-rotulado por modelo pesado e revisado por humano. Para atributos, gabarito sempre humano.

Medir:

- Detecção: precisão e revocação, separando objetos pequenos.
- Rastreamento: HOTA, IDF1, trocas de ID, erro de contagem contra contagem manual.
- Atributos: acurácia, matriz de confusão, taxa de "indefinido".
- Anonimização: rostos que escaparam, meta zero.
- Pipeline completo: quadros por segundo e latência até o painel.

Reportar o erro de atributos por grupo (sexo, faixa etária, dia e noite).

Gravar em `docs/evals/AAAA-MM-DD-<etapa>.md` com candidatos, versões, comando, resultados e decisão. Script em `tools/eval/`.

Resultado em vídeo de banco de imagens não vale para a câmera real: dizer isso.
