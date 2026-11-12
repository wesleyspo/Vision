# Agentes

Sistema de visão computacional local que observa a movimentação de uma área e gera indicadores de público. O idioma do projeto é o português.

Estado e evidência: só [docs/AGORA.md](docs/AGORA.md). Esse arquivo já traz a fase, as decisões e de qual skill é cada função. Não reabrir escopo, progresso, radar ou servidor para reconstruir o que está lá. Página para humanos: [docs/visao.html](docs/visao.html).

## Já decidido

- Fases 0 e 1 no diurno estão medidas. O noturno não tem gabarito e isso não trava o produto.
- RF-DETR Small, ByteTrack, ffmpeg do sistema. Sem PyAV e sem OpenCV para decodificar.
- Banco SQLite em `data/db/vision.sqlite` para o índice do dia. A cópia espacial, com PostGIS, fica no PostgreSQL deste projeto em `127.0.0.1:5434`. Hora UTC. Tela em `America/Sao_Paulo`, confirmado em 2026-11-12.
- Cota de 100 GB para evento, foto e vídeo. A mídia mais antiga sai primeiro.
- Painel na rede da casa (`0.0.0.0:8765`), com JPEG já borrado. Atraso no localhost: 469–513 ms. Sem MediaMTX até o AGORA mandar.
- GPU da detecção é dedicada. Não perguntar de novo e não desligar o Ollama.
- Câmeras no Wi-Fi. O modelo exato não trava o trabalho. Altura inicial 4 m, parâmetro da cena, ajuste automático.
- Não adotar YOLO (AGPL), RF-DETR de licença PML, MiVOLO enquanto o peso não tiver licença, nem aiortc.
- Sessão contínua: o usuário pediu para a próxima sessão seguir sem parar e sem perguntar. A lista está em `docs/AGORA.md`.

## Onde está cada coisa

| O quê | Onde |
| --- | --- |
| Escopo, funcionalidades e fases | [ESCOPO.md](ESCOPO.md) |
| Candidatos de tecnologia | [docs/TECH_RADAR.md](docs/TECH_RADAR.md) |
| Hardware medido | [docs/SERVER.md](docs/SERVER.md) |
| Estado das fases e decisões | [docs/PROGRESSO.md](docs/PROGRESSO.md) |
| Modelos adotados e licenças | [MODELS.md](MODELS.md) |
| Skills | [.claude/skills/](.claude/skills/) |

As mesmas skills estão copiadas em `.cursor/skills/` para o Cursor carregá-las. A cópia de referência é `.claude/skills/`.

## Skills

| Skill | Quando usar |
| --- | --- |
| `vision-next-phase` | "continue", "próxima fase", "comece o desenvolvimento", ou ao pedir o estado do projeto |
| `vision-tech-scout` | Antes de adotar ou trocar modelo ou biblioteca, ao pedirem "o mais recente", ou se o radar tiver mais de dois meses |
| `vision-server-survey` | Primeira sessão no servidor, antes de escolher modelos, e quando o hardware mudar |
| `vision-model-eval` | Antes de adotar um modelo, ao trocar de modelo ou hardware, e nos critérios das fases 1 e 4 |
| `vision-pipeline` | Ao criar ou alterar etapa que processe quadros ou gere eventos |
| `vision-dashboard` | Ao trabalhar em streaming, interface web ou visualização de depuração |
| `vision-camera-connect` | Ao ligar uma câmera, quando um stream cair, ou ao avaliar a compra de uma câmera |
| `vision-privacy-check` | Ao mexer em anonimização, armazenamento, gravação ou painel; antes de publicar; antes de conectar câmeras reais |
| `vision-contexto` | No início de um chat, antes de reler os documentos |
| `vision-anonimizar` | Ao implementar o borrão da cabeça |
| `vision-registro` | Ao gravar ou consultar eventos |
| `vision-gravacao` | Ao gravar vídeo anotado; parada até haver retenção |
| `vision-atributos` | Fase 4, sexo e faixa etária; não adotar modelo antes |
| `vision-grupos` | Fase 4, pessoas juntas por alguns segundos |
| `vision-perfil` | Fase 5, hipótese de possível cliente |
| `vision-indicadores` | Fase 5, gráficos a partir do banco |
| `vision-empacote` | Fase 7, instalação e documentação pública |

## Regras

Documentos trazem candidatos, não imposições. Linguagem, frameworks, banco e arquitetura interna são decisão de quem implementa. Antes de cada escolha, pesquisar o que há de mais atual e registrar a decisão, com o motivo, em `docs/PROGRESSO.md` e, se for modelo ou biblioteca, em `docs/TECH_RADAR.md` e `MODELS.md`.

Princípios, que só mudam com decisão explícita do usuário:

1. Processamento local. Nenhuma imagem sai do servidor. Sem APIs de nuvem para imagem.
2. O rosto fica visível no vídeo ao vivo, no recorte e na gravação nova, para reconhecer quem entra e quem sai do estabelecimento. Decisão explícita em 2026-11-12. Sem vetor biométrico e sem reidentificar a pessoa entre dias por um modelo. A identificação é visual, na imagem.
3. Fonte de vídeo intercambiável. O mesmo pipeline lê arquivo, webcam ou stream de câmera.
4. Licenças permissivas (Apache 2.0, MIT, BSD) no código e nos pesos dos modelos. Ficam de fora do que é distribuído: AGPL, GPL, "somente pesquisa" e licenças com cobrança comercial.
5. Medir antes de afirmar. Sexo e idade são estimativas; o sistema mede e mostra a própria margem de erro. Critério de pronto só vale com medição no vídeo de teste e no hardware real.
6. Dados fora do git. Vídeos, fotos, banco e credenciais ficam em `data/` e `.env`. Nunca gravar senhas, tokens ou URLs com credencial em arquivo versionado, nem repeti-los no chat.
