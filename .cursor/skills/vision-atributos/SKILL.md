---
name: vision-atributos
description: Estima sexo e faixa etária uma vez por pessoa, fora do laço. Usar na fase 4 ou ao falar de idade, sexo ou atributo. Não adotar modelo nesta fase.
---

Depende de trilha estável. Destrava grupos e o perfil. Não bloqueia o painel nem a contagem.

Não começar enquanto a fase 2 não estiver medida. Não reabrir o radar inteiro.

- MiVOLO v2: código Apache 2.0, pesos sem licença lida. Não baixar.
- MiniCPM-V e OpenPAR também não foram adotados.
- Abaixo do limiar o campo fica `indefinido`, com a confiança ao lado. O banco já tem as colunas.
- A estimativa roda uma vez por pessoa, no melhor recorte, fora do laço principal.
- Medir com `vision-model-eval` em pelo menos 200 pessoas rotuladas à mão antes de chamar a fase de pronta.
