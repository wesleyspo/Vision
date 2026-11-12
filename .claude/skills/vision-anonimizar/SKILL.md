---
name: vision-anonimizar
description: Borra a cabeça antes de a imagem sair do processo. Usar ao mexer em anonimização, mosaico, rosto ou no quadro que vai ao painel, ao disco ou ao log.
---

Depende da caixa de `pessoa`. Bloqueia painel, foto, gravação e qualquer log com imagem. A auditoria com outro detector é `vision-privacy-check`, não esta skill.

Não reabrir o radar. Decisão em [docs/AGORA.md](../../../docs/AGORA.md).

- Código: `src/vision/privacy/cabeca.py`. Mosaico dos 40% de cima da caixa. Não é detector de rosto. `bloco_para_saida` aumenta o bloco para ele continuar visível na largura do painel.
- Falha fechada: `ErroAnonimizacao`, ou qualquer erro ao montar o JPEG, e o quadro não é publicado.
- Veículo não é borrado. Pessoa sem área na caixa também não sai.
- YuNet ou equivalente, e o EgoBlur só para auditoria, continuam por adotar. Não puxar modelo novo sem `vision-tech-scout` e licença lida.
- Teste: `tests/test_fase2.py`, classe `TestBorrao`.
