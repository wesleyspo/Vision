---
name: vision-privacy-check
description: Verifica as garantias de privacidade. Usar ao mexer em anonimização, armazenamento, gravação ou painel, antes de publicar o repositório e antes de conectar câmeras reais.
---

O mosaico dos 40% de cima da caixa de pessoa já existe em `src/vision/privacy/cabeca.py`. Isso não fecha esta auditoria. Não reabrir o radar; o que falta está em [docs/AGORA.md](../../../docs/AGORA.md).

Garantias:

- Nenhum rosto nítido sai do pipeline.
- Falha fechada: sem detecção de rosto, borra a região da cabeça; se a anonimização der erro, o quadro não é gravado.
- Sem identificação.
- Categorias com confiança.
- Retenção com limpeza automática.
- Segredos e dados fora do git.

Verificação:

- Amostra visual aleatória incluindo casos difíceis (perfil, distante, noite, borda).
- Auditoria com um detector de rosto independente e robusto sobre o que foi gravado, em que qualquer detecção é falha.
- Leitura do caminho do dado no código, com atenção a modos de depuração e logs de erro.
- `git status` e histórico sem dados reais.

Registrar em `docs/evals/`.
