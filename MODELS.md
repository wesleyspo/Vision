# Modelos

Adotado em 2026-11-11, depois da medição em [docs/evals/2026-11-11-fase1.md](docs/evals/2026-11-11-fase1.md).

| Peça | Versão medida | Licença | Papel |
| --- | --- | --- | --- |
| RF-DETR Small | pacote `rfdetr` 1.12.0, peso `rf-detr-small.pth` | Apache 2.0 no código e nesse tamanho, lido na documentação do projeto | Detector de pessoa, bicicleta, carro, moto, ônibus e caminhão |
| ByteTrack | pacote `trackers` 2.7.0 | Apache 2.0 | Identificador enquanto o objeto cruza a cena |
| PyTorch | 2.13.0+cu129 | BSD | Inferência na RTX 3050 |
| torchvision | 0.28.0+cu129 | BSD | Dependência do RF-DETR |

Nano foi comparado num quadro e achou menos pessoas. Medium, Large e o TensorRT não foram medidos. Atto, Femto, Pico, XL e 2XL continuam fora: licença PML.

## Bibliotecas da fase 0

| Peça | Licença | Papel |
| --- | --- | --- |
| Python 3.12.3 do sistema | PSF | Linguagem do pipeline |
| PyYAML 6.0.1, já instalado no Ubuntu | MIT | Lê `config/aplicacao.yaml` e as cenas |
| ffmpeg 6.1.1-3ubuntu5+esm15 | O pacote do Ubuntu traz `--enable-gpl` e libx264. Não é distribuído com este código | Decodifica o arquivo. A fase 1 continua nele |
| Formato VRW1, neste repositório | Apache 2.0, como o resto do código | Só para medir o ritmo sem ffmpeg. Não é entrada de câmera |
| uv 0.13.7 | MIT / Apache 2.0 | Ambiente isolado da fase 1 |

## Bibliotecas da fase 2

| Peça | Versão | Licença | Papel |
| --- | --- | --- | --- |
| Pillow | 13.0.0 | MIT-CMU | JPEG do quadro já borrado, reduzido a 960 px de largura |
| websockets | 17.4 | BSD-3-Clause | Página e WebSocket no mesmo porto, só em 127.0.0.1 |
| SQLite | biblioteca padrão | domínio público | Eventos de passagem em `data/db/vision.sqlite` |

Nada disso envia o quadro original. O MediaMTX 1.21.3 (MIT) fica como caminho seguinte, depois de medir o atraso, e não está instalado.

`supervision` 0.31.7 (MIT) vem com o RF-DETR e puxa PyAV 19.0.2. `trackers` puxa `opencv-python`. As rodas empacotam ffmpeg. O código deste repositório não as usa para ler o vídeo.

A tabela abaixo registra o que ainda não foi adotado. Quando a licença dos pesos não está declarada, ela não herda a do código.

| Etapa | Candidato | Código | Pesos | Estado |
| --- | --- | --- | --- | --- |
| Detecção | RF-DETR Nano, Medium, Large | Apache 2.0 | Apache 2.0 | Não adotados. O Nano perdeu para o Small num quadro. Medium e Large não rodaram |
| Detecção | RT-DETRv4 | Apache 2.0 no repositório | Pendente: não foi lido um arquivo de licença que acompanhe os pesos | Não adotado |
| Sexo e faixa etária | MiVOLO v2 | Apache 2.0, segundo o radar | Pendente | Não adotado. Parte mais incerta |
| Sexo e faixa etária | MiniCPM-V 4.6 (1,3 B), alternativa | Apache 2.0, segundo o radar | A confirmar na fonte primária antes do uso | Não adotado |
| Anonimização | Detector de rosto leve e borrão da cabeça | A escolher (YuNet ou equivalente) | A confirmar | Não adotado |
| Auditoria de anonimização | EgoBlur Gen2 | Apache 2.0, segundo o radar | A confirmar na fonte primária | Só para auditoria, fora do tempo real |
| Mapa 3D | MVTracker | Cartão Hugging Face diz Apache 2.0; `LICENSE` na raiz respondeu 404 em 2026-11-12 | Não lido | Não adotado. Pede pose e profundidade |
| Conjunto de teste | WILDTRACK | Toolkit GPL-3.0; o conjunto em si sem licença permissiva lida | Não baixa | Não adotado |

Pillow 13 passa a gravar também o PNG da passagem. O JPEG do ao vivo continua. `cryptography` 50.0.2 cifra o GeoJSON. `pg8000` 1.31.6 fala com o PostgreSQL 16 deste projeto.

Ficam de fora do que pode ser distribuído: RF-DETR Atto, Femto, Pico, XL e 2XL (licença PML) e Ultralytics YOLO até o YOLO26 (AGPL-3.0). DEIMv2, visto de novo em 2026-11-11, tem licença própria e não entra.

No diurno em 4K, com 15 recortes, o Small fez 2,82 fps nesta RTX 3050. Não é o tempo do arquivo (29,97 fps). Ver [docs/SERVER.md](docs/SERVER.md) e a avaliação.
