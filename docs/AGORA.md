# Agora

Ler só este arquivo num chat novo. Ele evita reabrir o escopo, o progresso, o radar e o servidor. Outro documento só para registrar um resultado, ou quando o dado não estiver aqui.

## Estado em 2026-11-12

- Fase 0 concluída. Fase 1: o diurno passou, 3 pessoas para a direita e 2 para a esquerda, desvio 0%. O noturno rodou a 5,40 fps, sem gabarito, e não entra no critério.
- No diurno em 4K o detector fez 2,82 fps no lote. No ao vivo, em 2026-11-12, cerca de 1,85 fps. Não é tempo real. TensorRT não está instalado.
- Fase 2 medida no localhost em 2026-11-11, 23:17 (São Paulo). Atraso na tela entre 469 e 513 ms. O painel escuta em `0.0.0.0:8765`.
- Foto e vídeo já entram. Uma corrida de 80 s do diurno gravou 3 segmentos em `data/recordings/rua/` e JPEG em `data/snapshots/`. A partir de 2026-11-12 a foto nova da passagem é PNG. O GeoJSON dos objetos daquele instante vai cifrado dentro do arquivo; a chave fica em `data/keys/visor.key` e não sai para o navegador. A cota apaga a mídia mais antiga. O codificador do vídeo é o libx264, no processador.
- Em 2026-11-12 o usuário decidiu que o rosto não é mais borrado. O vídeo ao vivo, o recorte de cada pessoa e a gravação nova saem com o rosto visível, para reconhecer quem entra e quem sai. Não há vetor biométrico nem modelo de reconhecimento. Arquivos gravados antes dessa decisão continuam com o mosaico.
- Grupos saem da trajetória. Nessa corrida houve um grupo de 2. Sexo e idade seguem `indefinido`.
- O perfil salgados está em `config/perfis/salgados.yaml`. A nota fica no evento e a tela diz que é hipótese. Trocar o YAML recalcula sem ler o vídeo.
- O painel mostra hora, direção, sozinho ou grupo e potencial. Sem eixo de sexo ou idade.
- No ao vivo o detector lista as 80 classes COCO que o Small já conhece. O painel desenha o calçadão em perspectiva, e o botão De cima troca para a planta sem mudar o chão: mar, passeio com grade de 2 m, rua e palmeiras. Pessoa fica no passeio, carro e moto na rua, barco no mar. Cada objeto é um avatar no chão, com altura e sentido: pessoa, animal e veículo. O poste e a câmera de cada ponta têm desenho próprio. Quando os objetos se sobrepõem, ou há seis ou mais, cada um vira um ícone e o + abre nome, sentido, posição e confiança. Na imagem, com a cena folgada, uma linha à esquerda acompanha a altura da caixa e leva o nome e a confiança. Com a cena cheia, um ícone fica em cada objeto e o + abre o detalhe. A imagem não leva retângulo. As câmeras se chamam Entrada e Saída. Em cima ficam quatro telas: Câmera Entrada, Mapeamento entrada, Câmera Saída e Mapeamento saída. A câmera é o vídeo contínuo. O mapeamento é o quadro analisado. Uma linha do tempo, abaixo delas, move as quatro juntas e os objetos do mapa. O mapeamento mostra a leitura daquele instante do arquivo. A via só curva, no máximo 2,2 m, quando bancos, plantas ou placas mudam de lado ao longo da profundidade; sem esses pontos ela segue reta. O mapa fica embaixo, com o título Mapeamento. A primeira coluna da tabela é a data e a hora do vídeo e acompanha essa barra. O elemento vem junto do identificador. Entrada e saída são números: quantas vezes aquela pessoa passou. No topo, Hoje soma pessoas diferentes da entrada e da saída. O quadro analisado segue no ritmo do detector, perto de 2 fps. As duas câmeras ficam a 18 m, uma de cada ponta do mesmo passeio. Quem está longe numa imagem fica perto da outra câmera. Não há reconhecimento da mesma pessoa de uma câmera para a outra. A posição é estimativa pelo pé da caixa, não uma reconstrução calibrada.
- Os indicadores trazem o gráfico das 24 horas, a linha do tempo e uma tabela com a foto já borrada. Clicar numa hora busca os PNGs daquela hora em `/linha-do-tempo`. A cópia espacial responde com o GeoJSON; se não houver linha, o índice do dia entrega o caminho e o selo do PNG completa os objetos. A faixa mostra até 48 imagens e o botão Reproduzir percorre esses quadros no mapa.
- A altura começa em 4 m. Com pessoas de lado, a imagem puxa esse número para entre 2 e 8 m. Vista de cima, os 4 m ficam e a escala sai do corpo visto de cima.
- Em 2026-11-12 a rede `192.168.0.0/24` não teve porta 554, 8554 nem resposta ONVIF. O produto segue com arquivo. A máquina também tem `192.168.0.177` nessa rede.
- O feed de passagens pode ser ocultado na página. Câmeras, mapa e indicadores ficam.
- Em 2026-11-12, por volta de 13:50 (São Paulo), a primeira curva dobrou a rua: cadeiras e bancos dos dois lados puxavam o eixo até 6 m, e o mapeamento apagava a imagem quando o vídeo e a leitura se afastavam mais de 2,5 s. A correção limita a curva a 2,2 m, com rampa, e só usa banco, planta e placa. A imagem mapeada permanece na tela e acompanha a barra pela leitura mais próxima. No navegador as duas telas de mapeamento tinham imagem, e a barra de 20 s para 12 s trocou as duas. O passeio ficou de novo entre o mar e a rua. A prova de 469–513 ms não foi refeita.
- A barra das quatro telas fica no fim enquanto está ao vivo. A câmera mostra o mesmo quadro do mapeamento: o arquivo tem um quadro-chave a cada 15 s, e o player não alcançava o quadro exato. Arrastar para trás leva as duas imagens e o radar ao mesmo instante. A linha da tabela destaca esse elemento no vídeo e no radar. Se ele passou mais de uma vez, uma faixa de horários leva a cada passagem. O mapa de baixo é 3D, não a foto. O painel ao vivo voltou ao par do calçadão, `teste-entrada-10min.mp4` e `teste-saida-10min.mp4`: uma rua, os dois passeios e as câmeras nas pontas. A leitura do quadro parado continua valendo para a câmera de rua (faixa quando o pavimento é listrado, farol quando o detector vê um semáforo). A planta do vídeo de cima ficou ruim e não é a tela. Enquanto a leitura não chega, o desenho antigo fica reto, sem a curva. O MapTR não entra: o código é MIT, mas o peso treinado no nuScenes é não comercial, pede mais memória que a GPU de 6 GB e foi feito para as câmeras do carro, não para uma câmera fixa.
- Em 2026-11-12, por volta de 13:32 (São Paulo), o painel leu dois arquivos de 10 minutos, `data/videos/teste-entrada-10min.mp4` e `data/videos/teste-saida-10min.mp4`, feitos repetindo o par do calçadão. O PostGIS em 5434 não respondeu nessa subida; o ao vivo não depende dele.
- Em 2026-11-12, por volta de 12:48 (São Paulo), a tela nova foi vista no navegador. As quatro telas ficam numa fileira: Câmera Entrada, arquivo da entrada, Câmera Saída e arquivo da saída. A barra levou os dois arquivos de cerca de 9,6 s para 3,5 s juntos, e a primeira coluna acompanhou o relógio. Uma linha lida foi `Pessoa 60`, Entrada 0, Saída 1. Hoje mostrou pessoas diferentes: entrada, saída e a soma. O atraso mostrado continua sendo o quadro analisado. A prova de 469–513 ms não foi refeita.
- O Ollama ficou ligado. Antes da detecção a GPU estava em 1 MiB; ao terminar, voltou a 1 MiB.
- MVTracker e o conjunto WILDTRACK não entram. Nenhum dos dois desenha a rua nem lê os PNGs da hora. A linha do tempo usa o PostGIS e o selo do PNG que já estão no projeto. Evidência em [evals/2026-11-12-mapa.md](evals/2026-11-12-mapa.md).
- Página para humanos: [visao.html](visao.html).

## Sessão contínua

A lista pedida em 2026-11-12 foi percorrida: foto, vídeo, grupos, perfil, indicadores, altura, varredura da rede da casa e a GPU. A próxima sessão não refaz isso e não pergunta de novo.

O empacote espera o critério das fases 0 a 5. Falta a medição de sexo e idade. Sem ela, a fase 7 não começa.

Pendências, nesta ordem:

1. O rosto fica visível de propósito, desde 2026-11-12. Não voltar o mosaico. Não adotar modelo de reconhecimento sem `vision-tech-scout` e sem pedido explícito.
2. Sexo e idade, só com licença permissiva e medição. O gráfico não ganha esses eixos antes. A skill manda não adotar modelo nesta fase. Sexo e idade ficam `indefinido`.
3. Câmera real só se aparecer um stream na rede da casa. A varredura de 2026-11-12 não achou. Sem firmware alternativo e sem conta de nuvem.
4. Atraso no celular da casa, TensorRT e o gabarito noturno continuam fora do caminho. O noturno não trava o produto.

Fora disto: MediaMTX, NVENC, MiVOLO, varredura fora da rede da casa.

## Não reabrir

- Fases, princípios e o que o produto faz: este arquivo e [AGENTS.md](../AGENTS.md).
- Hardware: RTX 3050 de 6 GB, CUDA 12.9, ffmpeg 6.1.1 do sistema, 125 GiB de RAM. [SERVER.md](SERVER.md) só se o hardware mudar.
- Radar de 2026-11-11. O transporte do painel já foi escolhido. Pesquisar de novo só para trocar de biblioteca.
- MiVOLO e RT-DETRv4 seguem sem licença de peso lida. Não adotar.
- PostgreSQL nas portas 5432 e 5433 é de outro serviço. O deste projeto escuta só em `127.0.0.1:5434`.

## Decisões travadas

- Python 3.12, uv, PyTorch 2.13+cu129, RF-DETR Small (`rfdetr` 1.12), ByteTrack (`trackers` 2.7).
- Quem lê o vídeo é o ffmpeg do Ubuntu. PyAV e OpenCV não decodificam neste código.
- Quadro RGB24 empacotado, carimbo monotônico, um slot: o novo descarta o que ninguém leu.
- Banco: o índice do dia continua em `data/db/vision.sqlite` (`sqlite3`, WAL, um escritor). A cópia espacial fica no PostgreSQL deste projeto, em `127.0.0.1:5434`, com PostGIS. As portas 5432 e 5433 são de outro serviço.
- Painel: JPEG do quadro já borrado e as caixas no mesmo carimbo, WebSocket em `/ao-vivo`, página no mesmo porto. A imagem não leva retângulo: a linha com os dados fica à esquerda e acompanha a altura do objeto. Escuta em `0.0.0.0` (rede da casa) desde 2026-11-12. Pillow MIT-CMU e websockets BSD-3. No localhost o atraso ficou entre 469 e 513 ms. MediaMTX não entra nesta lista.
- Borrão: mosaico dos 40% de cima da caixa `pessoa`, em `src/vision/privacy/cabeca.py`. Sem detector de rosto. O bloco cresce com a redução até 960 px (`bloco_para_saida`), para o mosaico não se perder no JPEG. Se falhar, o quadro não sai.
- No ao vivo o rastreador usa cerca de 5 atualizações por segundo (`painel_fps_rastreador`), porque o slot descarta quadros. `contar` continua no ritmo do arquivo.
- Hora na tela: `America/Sao_Paulo`, confirmado. No banco: UTC.
- Cota: 100 GB (`cota_bytes`), evento, foto e vídeo juntos. A mídia mais antiga sai primeiro (`storage/cota.py`).
- GPU da detecção: dedicada. O Ollama permanece instalado; esta sessão não o desliga.
- Câmeras: Wi-Fi. Modelo exato desconhecido e irrelevante até a fase 6 da lista acima.
- Altura inicial: 4 m, `altura_m` na cena, `ajuste: automatico`.
- Foto de passagem: PNG. O GeoJSON do trânsito vai no bloco `vision.transito`, cifrado com AES-GCM. A chave de 32 bytes fica em `data/keys/visor.key`. O painel decifra em `/transito/`. O JPEG ao vivo do WebSocket não muda.
- Cópia espacial: PostgreSQL 16 com PostGIS 3.4, base `vision`, usuário `vision`, senha em `data/db/pg/senha`. Driver `pg8000` 1.31.6 (BSD-3-Clause). O PostGIS é GPL-2.0-or-later e fica no servidor, como o ffmpeg: o repositório não o distribui. O índice do dia continua no SQLite.

## Dependências

```
fonte → detecção → rastreio → linha → painel
                              ├→ registro, sem foto
                              └→ foto, só com borrão
pessoa detectada → borrão → painel, disco, gravação e log com imagem
trilhas → atributos → grupos → perfil → indicadores
fonte + borrão + painel → câmera
fases 0 a 5 medidas → empacote
```

| Função | Skill | Situação |
| --- | --- | --- |
| Entrada, detecção, rastreio, linha | `vision-pipeline` | Fases 0 e 1 no código |
| Painel | `vision-dashboard` | Atraso medido no localhost |
| Borrão | `vision-anonimizar` | Mosaico da cabeça; o bloco acompanha a saída em 960 px. Sem detector de rosto |
| Eventos | `vision-registro` | Índice no SQLite. Cópia espacial no PostgreSQL da porta 5434 |
| Gravação | `vision-gravacao` | Segmentos libx264 em `data/recordings/`; `liberar` ao fechar |
| Atributos | `vision-atributos` | Não começar. Sexo e idade ficam `indefinido` |
| Grupos | `vision-grupos` | Trajetória em `groups/juntos.py`. O id não cruza o dia |
| Perfil | `vision-perfil` | `config/perfis/salgados.yaml`. A tela diz hipótese |
| Indicadores | `vision-indicadores` | Hora, direção, companhia, potencial, linha do tempo e foto |
| Câmera | `vision-camera-connect` | Varredura em 2026-11-12 sem stream. Segue o arquivo |
| Auditoria | `vision-privacy-check` | Aberta. Amostra de cima ainda mostra a pessoa |
| Medição | `vision-model-eval` | Critério da fase, no vídeo e nesta máquina |
| Troca de biblioteca | `vision-tech-scout` | Só se for trocar |
| Hardware | `vision-server-survey` | Só se mudar |
| Empacote | `vision-empacote` | Fase 7 |
| Conduzir | `vision-next-phase` | "continue" |
| Este mapa | `vision-contexto` | Chat novo |

## Comandos

```
./tools/medir.sh medir data/videos/diurno-pexels-39561043.mp4 --segundos 75 --camera dia
./tools/contar.sh data/videos/diurno-pexels-39561043.mp4 --cena config/cenas/diurno.yaml
./tools/painel.sh data/videos/diurno-pexels-39561043.mp4 --cena config/cenas/diurno.yaml
./tools/painel.sh data/videos/ida-pexels-30507203-1080.mp4 --cena config/cenas/ida.yaml --volta data/videos/volta-pexels-30507207-1080.mp4 --cena-volta config/cenas/volta.yaml
uv run python -m unittest tests.test_fase0 tests.test_fase1 tests.test_fase2 tests.test_fase3 tests.test_acumulado tests.test_transito
/usr/lib/postgresql/16/bin/pg_ctl -D data/db/pg -l data/db/pg/server.log start
```

Vídeos fora do git. Noturno: `data/videos/noturno-pixabay-180386.mp4` com `config/cenas/noturno.yaml`.

## Mapa

| Peça | Onde |
| --- | --- |
| Quadro, slot, fonte | `src/vision/quadro.py`, `slot.py`, `sources/` |
| Contagem em lote | `src/vision/contar.py` |
| Ao vivo | `src/vision/ao_vivo.py` |
| Borrão | `src/vision/privacy/cabeca.py` |
| Banco | `src/vision/storage/registro.py`, `storage/espacial.py`, `storage/cota.py` |
| Foto e segmentos | `src/vision/storage/foto.py`, `storage/selo.py`, `storage/transito.py`, `storage/gravacao.py` |
| Grupos e perfil | `src/vision/groups/juntos.py`, `scoring/perfil.py` |
| Altura da câmera | `src/vision/instalacao.py` |
| Posição no arquivo | `src/vision/quadro.py` (`posicao`), `sources/arquivo.py` |
| Elemento, sentido e tempo | `src/vision/painel/acumulado.py` |
| Painel | `src/vision/painel/` |
| Cena e aplicação | `config/cenas/`, `config/aplicacao.yaml` |
