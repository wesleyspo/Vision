---
name: vision-indicadores
description: Mostra fluxo por hora e dia, sexo, faixa etária, sozinho ou em grupo e potencial. Usar na fase 5 ou ao falar de gráfico, indicador ou relatório.
---

Depende de `vision-registro` e do painel. Sexo, idade, grupo e potencial dependem das fases 4 e 5. Até lá o gráfico não deve inventar esses eixos.

Não reabrir o escopo.

- Código: `src/vision/scoring/indicadores.py`, desenhado no painel. Hora, direção, sozinho ou grupo e potencial.
- Sexo e faixa etária entram com a margem de erro medida, ou ficam de fora.
- Fuso de exibição: `America/Sao_Paulo`. Consulta em UTC.
- O painel de gráficos é desta função, não da prova de atraso da fase 2.
