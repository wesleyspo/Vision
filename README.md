# Vision

Sistema de visão computacional que roda localmente, observa a movimentação de uma área por câmeras comuns e gera indicadores sobre o público que passa.

O primeiro uso é doméstico: avaliar um ponto onde o dono pensa em abrir uma loja de salgados. As câmeras ficam em casa, apontadas para a rua. O projeto é código aberto e, depois, deve servir como estudo automatizado de ponto para outros negócios, trocando apenas o perfil de análise.

Nenhuma imagem sai do servidor. O rosto é borrado antes de qualquer gravação ou exibição. Não há reconhecimento facial.

## Estado

A fase 1 contou, no vídeo diurno, as pessoas que cruzam uma linha no meio da faixa: 3 para a direita e 2 para a esquerda, igual à contagem feita à mão. O ritmo foi 2,82 fps, abaixo dos 29,97 do arquivo. O vídeo noturno passou pelo mesmo detector, ainda sem contagem manual para comparar. O painel não existe. O hardware está em [docs/SERVER.md](docs/SERVER.md), o escopo em [ESCOPO.md](ESCOPO.md) e o andamento em [docs/PROGRESSO.md](docs/PROGRESSO.md).

## Contar quem cruza uma linha

```bash
./tools/contar.sh data/videos/diurno-pexels-39561043.mp4 --cena config/cenas/diurno.yaml
```

Exige o `uv` e o ambiente da fase 1 (`uv sync`). A cena diurna traz o gabarito manual. A noturna ainda não. O comando imprime números e não grava imagem.

## Medir a leitura

```bash
./tools/medir.sh medir CAMINHO_DO_VIDEO --segundos 20 --camera rua
```

Arquivo `.mp4` exige o ffmpeg no `PATH` (ou `VISION_FFMPEG`). Arquivo `.vraw` é um formato interno de teste, sem ffmpeg. A medição só imprime números; não grava imagem.

## Onde ler

| Documento | Conteúdo |
| --- | --- |
| [ESCOPO.md](ESCOPO.md) | O que o sistema faz, princípios, fases |
| [docs/TECH_RADAR.md](docs/TECH_RADAR.md) | Candidatos e a escolha do detector |
| [docs/SERVER.md](docs/SERVER.md) | Hardware medido e consequências |
| [docs/PROGRESSO.md](docs/PROGRESSO.md) | Estado de cada fase |
| [MODELS.md](MODELS.md) | Modelos adotados e licenças |
| [AGENTS.md](AGENTS.md) | Regras para quem for alterar o projeto |

Vídeos, fotos, banco, pesos e o arquivo `.env` ficam em `data/` e fora do git. A licença do código é Apache 2.0.
