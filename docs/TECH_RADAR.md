# Radar de tecnologias

Pesquisa de 2026-11-11. Ponto de partida. Confirmar o estado atual e medir antes de adotar. "Verificado" = lido na fonte primária naquela data.

Nenhum candidato abaixo foi adotado. A licença dos pesos, quando não está declarada, não herda a do código: fica pendente em [MODELS.md](../MODELS.md), com uma alternativa de licença clara.

| Etapa | Candidato principal | Alternativas | Observações |
| --- | --- | --- | --- |
| Detecção | RF-DETR Nano, Small, Medium, Large. Apache 2.0 (verificado). 48,4 a 56,5 AP no COCO; 2,3 a 6,8 ms em GPU T4 com TensorRT | RT-DETRv4 (código Apache 2.0, pesos sem licença declarada; 49,8 a 57,0 AP), D-FINE, DEIM | Evitar: RF-DETR Atto, Femto, Pico, XL e 2XL (licença PML, paga para uso comercial) e Ultralytics YOLO até o YOLO26 (AGPL-3.0). O RF-DETR tem variantes de segmentação e de pontos-chave, também Apache 2.0. |
| Rastreamento | Roboflow trackers, Apache 2.0: SORT, ByteTrack, OC-SORT, BoT-SORT, C-BIoU, McByte | — | Câmera fixa: começar por ByteTrack ou OC-SORT. Medir com HOTA e IDF1. Evitar motcpp (AGPL). |
| Zonas e anotação | supervision, MIT | — | |
| Sexo e faixa etária | MiVOLO v2: funciona só com o corpo (96,5% em sexo e erro médio de 6,9 anos nos testes dos autores). Código Apache 2.0; pesos sem licença declarada | Modelo de linguagem visual pequeno rodando uma vez por pessoa (MiniCPM-V 4.6, 1,3 B, Apache 2.0); modelos de atributos de pedestre (OpenPAR); treino próprio | Parte mais incerta do projeto. Ninguém mediu o modelo de linguagem visual nessa tarefa. Bases PA-100K e PETA são acadêmicas. |
| Anonimização | Detector de rosto leve (YuNet ou equivalente) mais borrão da região da cabeça pela caixa ou por pontos-chave | EgoBlur Gen2 (Apache 2.0), robusto mas lento: cerca de 0,5 s por imagem em GPU | Usar o EgoBlur para auditar o que foi gravado, não em tempo real. |
| Vídeo no navegador | WebRTC via MediaMTX ou go2rtc (cerca de 40 ms em rede local) com metadados por WebSocket e desenho em canvas | MJPEG só na primeira prova | aiortc teve relatos de latência perto de 700 ms. |
| Depuração visual | Rerun (MIT e Apache 2.0): visualizador com linha do tempo no estilo de robótica | — | Avaliar se serve de base para parte do painel. |
| Câmeras | go2rtc (MIT) | Câmera com RTSP nativo | |
| Inferência | Conforme o hardware: TensorRT, ONNX Runtime ou OpenVINO | — | Decidir depois do levantamento. O levantamento está em [SERVER.md](SERVER.md): CUDA 12.9 está instalado; TensorRT não está. |
| Rotulagem | SAM 3 (licença própria da Meta, modelo pesado) | — | Só para criar gabarito, não para execução. |

Fontes principais: github.com/roboflow/rf-detr · github.com/RT-DETRs/RT-DETRv4 · pypi.org/project/trackers · github.com/WildChlamydia/MiVOLO · github.com/Event-AHU/OpenPAR · huggingface.co/projectaria/EgoBlur · github.com/rerun-io/rerun · github.com/AlexxIT/go2rtc/releases · go2rtc.org/internal/tuya · ultralytics.com/license

## Leitura de vídeo — decisão de 2026-11-11

| Etapa | Escolha | Alternativas deixadas de lado | Observações |
| --- | --- | --- | --- |
| Leitura de arquivo | ffmpeg 6.1.1 do Ubuntu (`6.1.1-3ubuntu5+esm15`), atrás de um leitor pequeno. O binário não entra no repositório | PyAV 19 (código BSD-3-Clause). As rodas do PyPI empacotam ffmpeg; o mantenedor descreveu a licença dessas rodas como LGPL-2.1 ou GPL-2. OpenCV 4.5+ é Apache 2.0, e as rodas também trazem ffmpeg | Medido em 2026-11-11 nos dois vídeos de rua. O pacote do Ubuntu foi compilado com `--enable-gpl` e `--enable-libx264`. O projeto usa o programa instalado na máquina e não o distribui |

## Conferência na sessão inicial (2026-11-11)

Leitura das páginas do RF-DETR e do repositório, sem baixar pesos e sem rodar inferência:

- A documentação do RF-DETR continua listando Nano, Small, Medium e Large como Apache 2.0, e Atto, Femto, Pico, XL e 2XL como PML 1.0.
- Uma medição de terceiros numa RTX 4090, de outubro de 2026, cita cerca de 0,8 a 1,0 GiB de VRAM para esses quatro tamanhos. Não foi repetida aqui. As latências de 2,3 a 6,8 ms são de uma T4 com TensorRT e não valem para a RTX 3050 deste servidor.
- O repositório RT-DETRv4 declara Apache 2.0 para o código. A licença dos pesos segue pendente até a leitura do arquivo que acompanha os pesos.

Nada disso escolhe o detector. A escolha é da fase 1, depois de medir.

## Escolha da fase 1 — 2026-11-11

A documentação do RF-DETR e a página de licenças da Roboflow, relidas nesta data, mantêm Nano, Small, Medium e Large em Apache 2.0. O pacote no PyPI é o `rfdetr` 1.12.0. O `trackers` 2.7.0, de 2026-11-05, continua Apache 2.0 e inclui o ByteTrack. DEIMv2 segue com licença própria, fora do que este projeto distribui. A licença dos pesos do RT-DETRv4 continua sem um arquivo lido ao lado do peso.

Medido neste servidor: RF-DETR Small com ByteTrack. Detalhe e números em [evals/2026-11-11-fase1.md](evals/2026-11-11-fase1.md). O Small foi adotado. Os outros tamanhos Apache 2.0 ficam como alternativa, não como troca.

## Vídeo no navegador — decisão de 2026-11-11

A primeira prova é JPEG do quadro já borrado, no próprio processo Python, com as caixas na mesma mensagem WebSocket. Porto `127.0.0.1:8765`, caminho `/ao-vivo`. Pillow 13.0.0 (MIT-CMU) e websockets 17.4 (BSD-3-Clause). No localhost, em 2026-11-11, o atraso na tela ficou entre 469 e 513 ms. A troca para MediaMTX não foi feita nessa prova.

Se essa prova ficar abaixo de 1 s, o pixel passa a H.264 baseline pelo ffmpeg do sistema e pelo MediaMTX 1.21.3 (MIT, 2026-10-25). As caixas continuam no WebSocket. Isso não entra antes da medição.

Ficam de fora desta prova: aiortc 1.16.0 (BSD-3-Clause, puxa PyAV e teve relatos de atraso alto), go2rtc como servidor do painel (MIT, mas o WebRTC dele usa STUN da Cloudflare e do Google), fastrtc, libdatachannel (MPL-2.0) e o PostgreSQL das portas 5432 e 5433.

O banco dos eventos é SQLite, pelo `sqlite3` da biblioteca padrão, arquivo em `data/`, modo WAL. Licença de domínio público: https://www.sqlite.org/copyright.html

Fontes da escolha: https://github.com/bluenviron/mediamtx/blob/v1.21.3/LICENSE · https://github.com/aiortc/aiortc/blob/1.16.0/LICENSE · https://github.com/AlexxIT/go2rtc/blob/v1.9.15/LICENSE · https://github.com/python-websockets/websockets/blob/17.4/LICENSE

## Mapa 3D e armazenamento — 2026-11-12

| Peça | O que foi lido | Decisão |
| --- | --- | --- |
| MVTracker, ICCV 2025 | Página do projeto e repositório `ethz-vlg/mvtracker`. O cartão no Hugging Face, incluído por terceiro em 2025-08-29, declara `license: apache-2.0`. O arquivo `LICENSE` na raiz respondeu 404 | Não adotado. Rastreia pontos 3D com pose e profundidade conhecidas. Esta cena não tem calibração, as duas tomadas não são o mesmo instante, e a GPU já está com o detector |
| WILDTRACK, CVPR 2018 | Página do CVLAB/EPFL, sem licença permissiva declarada. Toolkit `Chavdarova/WILDTRACK-toolkit`, GPL-3.0 | Não adotado e não baixado. São imagens de pessoas reais. O volume no chão do mapa é código nosso |
| PostGIS 3.4.2 | `LICENSE.TXT` do projeto: GPL-2.0-or-later. A FAQ diz que a aplicação que só consulta o banco não herda a GPL | Usado como extensão do cluster local, no mesmo critério do ffmpeg: não é distribuído com este código |
| pg8000 1.31.6 | Metadado do pacote: BSD 3-Clause | Driver da cópia espacial |
| cryptography 50.0.2 | Metadado do pacote: Apache-2.0 OR BSD-3-Clause | AES-GCM do bloco dentro do PNG |

## Mapa do cruzamento — 2026-11-12

| Peça | O que foi lido | Decisão |
| --- | --- | --- |
| MapTR / MapTRv2 | Código MIT em `hustvl/MapTR`. O artigo descreve faixa de pedestres, divisor e borda da rua. Os pesos publicados foram treinados no nuScenes, de uso não comercial, e o menor modelo pede cerca de 10 GB | Não adotado. Não cabe na GPU de 6 GB junto do detector, e a licença do treino não serve para o que é distribuído. Também espera as câmeras ao redor do carro, com calibração, e não lê farol |
| BEVHeight | Código MIT. Detecção 3D de objetos para câmera de beira de estrada | Não adotado. Não desenha rua, faixa nem farol, e pede calibração que esta cena não tem |
| SegFormer em Cityscapes ou Mapillary | Pesos da NVIDIA com limite não comercial. O Mapillary Vistas é CC BY-NC-SA | Não adotado |

A planta 3D é código deste repositório: o quadro parado vira uma grade no chão, o asfalto vira rua, a listra vira faixa e o semáforo do RF-DETR vira farol.

