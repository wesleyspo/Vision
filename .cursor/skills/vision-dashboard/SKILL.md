---
name: vision-dashboard
description: Guia para o painel ao vivo. Usar ao trabalhar em streaming para o navegador, interface web ou visualização de depuração.
---

Depende de detecção, rastreio, linha e do borrão. Não reabrir o radar: a prova desta fase já está escolhida. Detalhe em [docs/AGORA.md](../../../docs/AGORA.md).

Critério cumprido no localhost em 2026-11-11: 469 a 513 ms. Evidência em `docs/evals/2026-11-11-fase2.md`. Não refazer essa prova sem mudança de transporte ou de hardware. Celular na rede da casa continua sem medição.

- Comando: `./tools/painel.sh VIDEO --cena config/cenas/diurno.yaml`
- Escuta em `0.0.0.0:8765` (rede da casa) desde 2026-11-12. O teste automático continua em `127.0.0.1`. A página e o WebSocket `/ao-vivo` dividem o porto. Quem abre por `http://IP-DA-CASA:8765` recebe o WebSocket nesse mesmo host.
- Cada mensagem traz o JPEG já borrado e as caixas no mesmo carimbo. O atraso na tela é `Date.now() - parede_captura_ms`. O navegador devolve esse número; `/estado` expõe `atraso_ms`.
- O quadro original não é serializado. Caixas, trilha curta e a linha vêm em pixels do JPEG. As quatro telas ficam em cima: Câmera Entrada e Mapeamento entrada, depois Câmera Saída e Mapeamento saída. A câmera é o vídeo contínuo. O mapeamento é o quadro analisado na posição da barra, e o mapa de baixo usa os objetos dessa mesma posição. Uma linha do tempo, abaixo delas, move as quatro juntas e o mapa. A barra fica no fim no ao vivo. Arrastar para trás pausa as câmeras e o radar no mesmo segundo. A linha da tabela destaca o elemento no vídeo e no radar; mais de uma passagem abre a faixa de horários. O mapa de baixo é 3D. O painel ao vivo usa o par do calçadão: uma rua, os dois passeios e as câmeras nas pontas. O quadro menos movimentado informa faixa e farol quando existem, em `/modelo`. A planta do vídeo de cima não é a tela. Enquanto a leitura não chega, o desenho antigo fica reto. A imagem mapeada não é apagada se a barra se afastar da leitura. O título do mapa é Mapeamento, e a tabela de objetos fica nesse bloco. A imagem não leva retângulo. Com `--volta`, as duas câmeras saem na mesma mensagem. O feed de passagens pode ser ocultado.
- Contadores e a lista de passagens saem do SQLite do dia. Os trechos em `data/recordings/` aparecem na página e tocam no elemento de vídeo. Indicadores e a hipótese ficam na mesma página, fora da prova de atraso.
- Desenhar zona na imagem, gráficos e o perfil são de outras funções. Não misturar nesta prova.
- MediaMTX e H.264 ficam para depois que esta prova passar de 1 s. Não instalar agora.
- Verificar no navegador: o quadro anda, a linha à esquerda acompanha o objeto, o atraso aparece, a página reconecta. Teste sem modelo: `tests/test_fase2.py`.
