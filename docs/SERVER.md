# Servidor

## Atualização — 2026-11-11, 22:51 UTC

O usuário informou que o computador fica ligado 24 horas. Isso não foi medido; é o que ele disse.

A rota padrão tinha caído às 22:03 UTC. O usuário a recolocou (`default via 192.168.0.1 dev enp5s0`). Depois disso a internet voltou e o pacote `ffmpeg` 6.1.1-3ubuntu5+esm15 foi instalado. A linha de configuração inclui `--enable-gpl` e `--enable-libx264`. `ffmpeg -hwaccels` lista `cuda`, `vaapi`, `vdpau`, `qsv`, `drm`, `opencl` e `vulkan`. A codificação por hardware continua não medida.

## Atualização — 2026-11-11, 22:35 UTC

O usuário informou que o computador fica ligado 24 horas. Isso não foi medido; é o que ele disse.

A rota padrão sumiu. O `networkctl` registra perda de carrier em `enp5s0` às 22:03:07 UTC, perda do DHCP 192.168.0.177, e às 22:04:18 a falha "Could not set route: Nexthop has invalid gateway". Na checagem das 22:35:

- `192.168.0.100/24` continua em `enp5s0`. O gateway `192.168.0.1` responde ao ping (0,5 ms).
- Não há rota padrão. `curl` para a internet esgota o tempo de DNS.
- `sudo` pede senha, então a rota não foi recolocada e nenhum pacote foi instalado.

O restante deste arquivo é a coleta das 21:57 UTC, quando a rota ainda existia.

Coleta em **2026-11-11, 21:57 UTC**, só com comandos de leitura. Nenhum pacote foi instalado e a rede não foi varrida em busca de câmeras. O script repetível está em [tools/survey/coletar.sh](../tools/survey/coletar.sh).

O que não foi medido está marcado como **estimativa**.

## Máquina

| Item | Valor medido |
| --- | --- |
| Data | 2026-11-11 21:57:58 UTC |
| Hostname | homeserver |
| Sistema | Ubuntu 24.04.2 LTS (Noble), kernel 6.8.0-139-generic, x86_64 |
| Uptime | 1 h 17 min. Carga 0,06 / 0,08 / 0,09. Não dá para concluir que fique ligado 24 h |
| Relógio | Etc/UTC, NTP ativo, relógio sincronizado. O fuso local do uso (UTC−3) não está configurado no sistema |
| Processador | Intel Xeon E5-2695 v4 @ 2,10 GHz (Broadwell). 1 soquete, 18 núcleos, 36 threads. 1,2–3,3 GHz. AVX2. Sem AVX-512 |
| Memória | 125 GiB no total, cerca de 4,2 GiB em uso e 121 GiB disponíveis na hora da coleta. Swap 8 GiB, sem uso |
| Placa de vídeo | NVIDIA GeForce RTX 3050, GA107, 6144 MiB, compute capability 8.6, Ampere. Teto de energia 70 W. Na coleta: 44 °C, 7 W, 1 MiB em uso, nenhum processo na GPU |
| Driver / CUDA | Driver 575.57.08, CUDA 12.9. `nvcc` 12.9 presente em `/usr/local/cuda-12.9` |
| TensorRT | Ausente (`libnvinfer` não instalada) |
| Docker e GPU | Docker 28.2.2. Runtimes: `runc` e containerd. Sem runtime NVIDIA. `nvidia-container-toolkit` ausente. A GPU funciona no host: `/dev/nvidia0` está acessível |
| Codificação de vídeo | Bibliotecas `libnvidia-encode` e `libnvcuvid` instaladas. `ffmpeg` ausente. `vainfo` ausente. Codificar ou decodificar por hardware **não foi medido** |
| Disco | Dois NVMe sem rotação (Kingston SNV3S1000G 931,5 G e SSD-M2-REDRAGON-BLAZE-1TB 953,9 G) num LVM só. Volume raiz 1,9 T, 208 G usados, **1,6 T livres** (12%). Inodes 1% usados |
| Python | 3.12.3 em `/usr/bin/python3`, pip 24.0 do Debian. `uv` ausente. No Python do sistema, ausentes: torch, torchvision, onnxruntime, openvino, tensorrt, cv2, numpy, av, supervision |
| Outras ferramentas | git 2.43.0. Node.js ausente. `lm-sensors` ausente |
| Usuário da coleta | `wesley`, nos grupos `sudo`, `docker` e `ollama`. Fora dos grupos `video` e `render`. `/dev/dri/renderD128` existe e pertence a `render` |
| Rede | `enp5s0` em 192.168.0.0/24, com 192.168.0.100 e 192.168.0.177. Rota padrão 192.168.0.1. Há bridges Docker (172.17, 172.18, 172.19). Câmeras não foram procuradas |
| Portas em escuta | 22, 53, 3000, 3001, 5432, 5433, 8080, 8081, 8088, 11434, e três portas altas só em 127.0.0.1 |
| Outros serviços vistos | Ollama 0.32.3 ativo na porta 11434, sem modelo ocupando a GPU na hora da coleta. As portas 5432 e 5433 são o intervalo usual de PostgreSQL. 3000, 3001, 8080, 8081 e 8088 têm algum processo em escuta; o nome do processo não apareceu sem privilégio extra |

## Consequências

### Acelerador de inferência

Usar **CUDA no host**, e **TensorRT** quando a fase de detecção for medida de verdade. O driver e o toolkit CUDA 12.9 já estão instalados; o TensorRT não está.

OpenVINO fica como reserva se a GPU estiver ocupada. Este Xeon tem muitos núcleos e AVX2, e não tem AVX-512. Uma tabela pública do RF-DETR cita cerca de 2,8 quadros por segundo em OpenVINO num x86 de 4 núcleos; aquele número é de outra máquina e de outro tamanho de modelo. **Estimativa:** CPU sozinha não sustenta um stream em tempo real no ritmo da câmera. Não foi medido aqui.

ONNX Runtime com CUDA é um passo intermediário possível antes do TensorRT. Também não está instalado.

### Tamanho do detector e streams

A VRAM livre na coleta era cerca de 5,8 GiB, num total de 6 GiB, com teto de 70 W. A publicação do RF-DETR (T4, TensorRT, FP16) fala em 2,3 a 6,8 ms do Nano ao Large. Uma medição de terceiros numa RTX 4090 fala em cerca de 0,8 a 1,0 GiB para esses tamanhos. **Nada disso foi medido nesta 3050.** A placa é mais lenta que uma T4 e muito mais lenta que uma 4090; o tempo de quadro aqui só existe depois de rodar.

**Estimativa, não medida:** os quatro tamanhos Apache 2.0 cabem na memória junto com um stream. O tamanho folgado para um primeiro teste em tempo real é Nano ou Small. Medium e Large cabem na memória e podem perder o tempo real por causa dos 70 W. Um segundo stream simultâneo é incerto. Atributos (uma vez por pessoa, fora do laço) cabem se o modelo for pequeno; um modelo de linguagem visual de 1,3 B em FP16 disputa os mesmos 6 GiB e só deve entrar se a medição mostrar folga. Ollama ativo no mesmo servidor pode tomar a placa inteira quando um modelo de linguagem for carregado.

### Codificação de vídeo por hardware

O driver expõe NVENC e NVDEC (`libnvidia-encode`, `libnvcuvid`). **Não foi medido** se a gravação e o painel conseguem usar isso, porque o `ffmpeg` não está instalado. Até essa prova, a capacidade de hardware é uma propriedade do driver, não um resultado do projeto.

### Gravação e disco

Há 1,6 T livres no volume compartilhado com o resto do servidor (já há 208 G em uso). A cota deste projeto não foi definida.

**Estimativa** para um stream contínuo em 1080p, H.264, ocupando o disco livre inteiro, o que não deve ser o caso:

| Taxa | Por dia | Dias até encher 1,6 T |
| --- | --- | --- |
| 2 Mbit/s | cerca de 21 GB | cerca de 78 dias |
| 4 Mbit/s | cerca de 42 GB | cerca de 39 dias |
| 8 Mbit/s | cerca de 84 GB | cerca de 19 dias |

Conta: bytes por dia = taxa em bits/s × 86400 / 8. Duas câmeras dobram o vídeo. Fotos anonimizadas por evento ficam pequenas ao lado do vídeo (na ordem de centenas de MB por dia, se forem milhares de passagens). O prazo de retenção ainda não foi escolhido.

### O que falta instalar, nesta ordem

1. `ffmpeg` — instalado em 2026-11-11, versão 6.1.1-3ubuntu5+esm15. A lista abaixo é o que ainda falta.
2. `uv`, para um ambiente Python isolado. O pip do sistema não deve receber os pacotes do projeto. A fase 0 rodou no Python do sistema.
3. Pacotes Python da fase 1, no ambiente do `uv`: PyTorch com CUDA 12.9.
4. TensorRT, antes de cravar o tempo real do detector.
5. `nvidia-container-toolkit`, só se o empacotamento da fase 7 for em Docker com GPU. Até lá o processo roda no host, onde a GPU já responde.
6. Node.js, só se o painel da fase 2 precisar de build. A escolha do framework ainda não foi feita.
7. `vainfo` e `lm-sensors`, para diagnóstico. Não bloqueiam nenhuma fase.

## Perguntas que o comando não revela

- O servidor fica ligado 24 horas? O usuário disse que sim, em 2026-11-11. O uptime de 1 h 17 min na coleta só mostrava um reinício recente.
- Ollama, o que escuta nas portas 3000, 3001, 5432, 5433, 8080, 8081 e 8088, e os containers Docker precisam continuar. A placa pode ficar dedicada a este projeto quando estiver processando, ou o Ollama também a usa?
- Modelo exato das câmeras Positivo e Xiaomi, e se o ligamento é cabo ou Wi-Fi.
- Altura e distância das câmeras em relação à calçada, e se há iluminação à noite.
- Quanto deste disco o projeto pode usar, e por quantos dias guardar fotos e vídeos.
- O painel será aberto só na rede local, ou também de fora.
- Confirmar o fuso dos indicadores (o sistema está em UTC; o uso descrito é UTC−3).

A descoberta de ONVIF e das portas 554 e 8554 na sub-rede fica para depois de autorização nesta conversa.
