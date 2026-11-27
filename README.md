# Vision

Sistema de visão computacional que roda **neste servidor**. Lê câmeras (hoje, arquivo em laço), conta quem entra e quem sai, e mostra o público no navegador da casa.

O primeiro uso é avaliar um ponto de rua para uma loja de salgados. O mesmo código serve depois para outro negócio, trocando o perfil em YAML.

Nenhuma imagem sai da máquina. Não há API de nuvem para vídeo. Desde 12 nov 2026 o rosto **fica visível** no ao vivo, no recorte e na gravação nova, para reconhecer quem entra e quem sai. Não há vetor biométrico nem reidentificação entre dias.

<p align="center">
  <img src="docs/prints/cameras.jpg" alt="Painel ao vivo: câmeras de entrada e saída, mapeamento e linha do tempo">
</p>

<p align="center"><em>Quatro telas no mesmo instante: câmera contínua, quadro analisado, entrada e saída. A barra move as quatro juntas.</em></p>

## Objetivo

- Ver o calçadão como um ponto: quantas pessoas, em que hora, sozinhas ou em grupo, com que hipótese de cliente.
- Operar localmente, com licenças permissivas (Apache 2.0, MIT, BSD) no código e nos pesos.
- Medir antes de afirmar. O que não foi medido não entra como pronto.

## O que já faz

| Peça | Na tela |
| --- | --- |
| Duas câmeras | Entrada e saída, no mesmo passeio |
| Mapeamento | Quadro analisado, com linha à esquerda (sem retângulo). Cena cheia vira ícone e `+` |
| Linha do tempo | Uma barra só, para as quatro telas e o mapa |
| Mapa 3D | Mar, passeio, rua e palmeiras. Pessoa no passeio, veículo na rua. Perspectiva ou de cima |
| Tabela | Data e hora do vídeo, elemento com id, vezes na entrada e na saída |
| Recortes | Cada pessoa do quadro, com o rosto visível |
| Hoje | Pessoas diferentes na entrada, na saída e a soma |
| Indicadores | Fluxo por hora, direção, sozinho ou grupo, hipótese do perfil salgados |
| Registro | Evento no SQLite do dia; PNG da passagem; GeoJSON cifrado no arquivo |

A fase 0 (relógio) e a fase 1 (contagem no diurno, desvio 0%) passaram. A fase 2 mediu **469–513 ms** de atraso no localhost. O detector no ao vivo fica perto de **2 fps**: não é tempo real. TensorRT não está instalado.

<p align="center">
  <img src="docs/prints/mapa.jpg" alt="Mapa 3D do calçadão com pessoas no passeio e um veículo na rua" width="720">
</p>

<p align="center"><em>Mapa do calçadão. Com a cena cheia, cada objeto vira um ícone; o + abre o detalhe.</em></p>

<p align="center">
  <img src="docs/prints/recortes.jpg" alt="Tabela de elementos e recortes com o rosto visível">
</p>

<p align="center"><em>Elemento concatenado ao id, passagens numéricas, recortes do quadro.</em></p>

<p align="center">
  <img src="docs/prints/indicadores.jpg" alt="Indicadores do dia: gráfico por hora, linha do tempo e fotos da hora">
</p>

<p align="center"><em>Indicadores do dia. Clicar numa hora traz até 48 fotos daquele horário.</em></p>

Os prints acima saíram do painel em 27 nov 2026, com o par de teste do calçadão (Pexels 30507203 e 30507207). São pessoas de arquivo de teste, não da rua da casa.

## Como subir o painel

```bash
uv sync
./tools/painel.sh data/videos/ida-pexels-30507203-1080.mp4 --cena config/cenas/ida.yaml \
  --volta data/videos/volta-pexels-30507207-1080.mp4 --cena-volta config/cenas/volta.yaml
```

A página escuta em `http://127.0.0.1:8765` e na rede da casa, porto **8765**. Vídeos, fotos, banco, pesos e `.env` ficam em `data/` e **fora do git**.

Contar quem cruza uma linha, sem painel:

```bash
./tools/contar.sh data/videos/diurno-pexels-39561043.mp4 --cena config/cenas/diurno.yaml
```

## Próximos passos

Nesta ordem, o que ainda trava o produto. Sem reabrir o que já foi medido.

1. **Alinhar câmera e mapeamento no mesmo segundo.** A barra e a leitura ainda podem divergir alguns segundos (o arquivo de 10 min tem quadro-chave espaçado e o índice do MP4 no fim).
2. **Sexo e idade**, só com peso de licença permissiva e medição no vídeo desta máquina. Até lá o campo fica `indefinido` e o gráfico não ganha esses eixos.
3. **Câmera real** quando um stream aparecer na rede da casa. A varredura de 12 nov 2026 não achou porta 554, 8554 nem ONVIF.
4. **Empacote** depois que as fases 0 a 5 estiverem medidas. Sem sexo e idade medidos, a fase 7 não começa.

Fora desta lista, de propósito: TensorRT, atraso no celular, gabarito noturno, MediaMTX, NVENC, MiVOLO, reconhecimento facial por modelo, varredura fora da rede da casa.

## Onde ler mais

| Documento | Conteúdo |
| --- | --- |
| [docs/AGORA.md](docs/AGORA.md) | Estado, decisões e pendências |
| [docs/visao.html](docs/visao.html) | Página para humanos, dois modos |
| [ESCOPO.md](ESCOPO.md) | Funcionalidades e fases |
| [docs/SERVER.md](docs/SERVER.md) | Hardware medido |
| [MODELS.md](MODELS.md) | Modelos e licenças |
| [AGENTS.md](AGENTS.md) | Regras para quem for alterar o código |

Licença do código: Apache 2.0.
