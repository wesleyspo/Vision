---
name: vision-grupos
description: Junta pessoas próximas, na mesma direção e velocidade, por alguns segundos. Usar na fase 4 ou ao falar de grupo, acompanhante ou sozinho.
---

Depende das trilhas e, para o indicador completo, dos atributos. Não identifica a pessoa entre dias.

Não reabrir o escopo.

- Código: `src/vision/groups/juntos.py`. Limiares em `config/grupos.yaml`.
- Sinal: proximidade, direção e velocidade parecidas por alguns segundos. O `grupo_id` zera quando o dia muda e não identifica a pessoa no dia seguinte.
- O banco grava `grupo_id` e `tamanho_grupo` na passagem. Sozinho fica com tamanho 1 e sem id.
- Teste da lógica sem modelo, no mesmo espírito de `tests/test_fase1.py`, antes de ligar câmera ou modelo.
- Configuração de limiares em YAML, não no código.
