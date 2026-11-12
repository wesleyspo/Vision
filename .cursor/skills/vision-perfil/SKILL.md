---
name: vision-perfil
description: Calcula a hipótese de possível cliente a partir de sinais já gravados. Usar na fase 5 ou ao falar de salgados, pontuação ou perfil de negócio.
---

Depende do evento com sinais brutos (`vision-registro`). Não observa a pessoa: combina regras. Destrava o indicador de potencial.

Não reabrir o escopo.

- Código: `src/vision/scoring/perfil.py`. Primeiro perfil: `config/perfis/salgados.yaml`. Pedestre, passo lento, horário de refeição ou lanche, fluxo no mesmo horário, parada na zona.
- Os sinais ficam no evento. Trocar o perfil recalcula a nota sem reprocessar o vídeo.
- "Possível cliente" é hipótese até haver venda real. A tela tem de dizer isso.
- Sem reconhecimento, sem vetor, sem ligar a mesma pessoa em dias diferentes.
