# Progresso

Registro das fases. O código vale mais que este arquivo. Critérios e entregas estão em [ESCOPO.md](../ESCOPO.md), seção 9.

| Fase | Entrega | Critério de pronto | Estado |
| --- | --- | --- | --- |
| 0 | Estrutura, levantamento do servidor, vídeo de teste, leitura em laço | Vídeo passando pelo pipeline em tempo real | concluída |
| 1 | Detecção, rastreamento, contagem por linha | Contagem dentro de 5% da contagem manual no vídeo de teste | diurno passou; noturno sem gabarito |
| 2 | Painel ao vivo com sobreposição e contadores | Vídeo anotado no navegador com atraso abaixo de 1 s | concluída no localhost |
| 3 | Anonimização, banco de eventos, gravação | Nenhum rosto nítido em disco; eventos consultáveis | gravação verificada; critério de rosto aberto |
| 4 | Atributos e grupos | Erro medido contra amostra rotulada à mão (ao menos 200 pessoas) | grupos no código; atributos não iniciados |
| 5 | Perfil de negócio e indicadores | Perfil "salgados" configurável por arquivo; gráficos no painel | implementada; a nota é hipótese |
| 6 | Câmeras reais | Uma câmera ao vivo por 24 h sem intervenção | varredura sem stream |
| 7 | Empacotamento e documentação pública | Instalação por um comando; README e licenças | não iniciada |

## Fase 0 — 2026-11-11

Feito:

- Fonte de arquivo em laço, quadro com imagem RGB, carimbo monotônico e câmera.
- Um lugar só entre a fonte e o consumidor: quadro novo descarta o antigo não lido.
- Medição em [evals/2026-11-11-fase0.md](evals/2026-11-11-fase0.md).
- Testes da lógica sem modelo: laço, carimbo, descarte, critério e ritmo. 13 testes passaram.

Resultado medido, com ffmpeg, em [evals/2026-11-11-fase0.md](evals/2026-11-11-fase0.md):

- Diurno, 3840×2160 a 29,97 fps, 75 s: desvio 0,98%, 29,330 fps, uma volta, carimbo crescente.
- Noturno, 2560×1440 a 59,94 fps, 40 s: desvio 1,13%, 58,440 fps, uma volta, carimbo crescente.

O critério passou nos dois. Um arquivo sintético de 320×180, medido antes, tinha desvio 0,00% em 20 s.

## Fase 1 — 2026-11-11

Feito:

- Detector RF-DETR Small atrás de uma interface, em recortes de 960 px, porque o quadro inteiro em 4K reduz a pessoa a poucos pixels na entrada de 512 px.
- ByteTrack (`trackers` 2.7.0) com identificador e um trecho da trajetória.
- Linha configurável, um cruzamento por mudança de lado, sem contar quem passa fora do segmento.
- Medição em [evals/2026-11-11-fase1.md](evals/2026-11-11-fase1.md).
- Testes da lógica sem modelo: recorte, supressão e cruzamento. Junto com a fase 0, 27 testes passaram.

Resultado no diurno, linha no meio da faixa:

- 3 pessoas para a direita e 2 para a esquerda. Manual igual. Desvio 0,00% nos dois sentidos.
- 1976 quadros em 700,1 s, 2,82 fps. O vídeo tem 29,97 fps. Todos os quadros foram lidos. Não é tempo real.

No noturno a mesma pilha rodou a 5,40 fps e contou veículos, sem gabarito manual. Essa contagem não entra no critério. O detalhe está na avaliação.

## Decisões

- Python 3.12 do sistema nesta fase, com PyYAML 6.0.1 já instalado (MIT). O `uv` entra na fase 1, junto do PyTorch. A fase 0 não precisou de pacote novo.
- O quadro é um bloco RGB em bytes, sem NumPy. O NumPy chega com o detector.
- O arquivo real é lido pelo ffmpeg 6.1.1 do Ubuntu, não pelas rodas do PyAV. O código do PyAV é BSD, e as rodas empacotam um ffmpeg de licença LGPL ou GPL. O pacote instalado tem `--enable-gpl` e não entra no repositório.
- O formato VRW1 ficou só para o teste de ritmo feito antes do ffmpeg existir.
- O computador fica ligado 24 horas. Informação do usuário nesta data, não uma medição.
- RF-DETR Small e ByteTrack, medidos em 2026-11-11. O Small cabe na RTX 3050 e, com recortes, acertou a contagem manual do diurno. Nano achou menos pessoas no quadro de prova. A âncora é o centro da caixa porque a câmera de teste olha de cima.
- `supervision` e `trackers` instalam PyAV e OpenCV. A decodificação do projeto continua no ffmpeg do sistema.

## Pendências

- Disputa da GPU com o Ollama, modelos das câmeras, posição, cota de disco, retenção e de onde o painel será aberto.
- Licença dos pesos do modelo de atributos, e dos pesos do RT-DETRv4, antes de qualquer adoção.
- Gabarito manual do vídeo noturno. A contagem do modelo está na avaliação e ainda não foi conferida.
- Tempo real do detector. No diurno deu 2,82 fps, abaixo dos 29,97 do arquivo. TensorRT não está instalado.
- Atraso do painel na rede da casa e num celular físico. No localhost ficou entre 469 e 513 ms. Evidência em [evals/2026-11-11-fase2.md](evals/2026-11-11-fase2.md).

## Fase 2 — 2026-11-11

Feito e medido no localhost:

- Página e WebSocket no mesmo porto, só em `127.0.0.1:8765`. O JPEG é do quadro já borrado. As caixas vão no mesmo carimbo.
- Mosaico dos 40% de cima da caixa de pessoa. Nenhum quadro foi recusado na prova.
- SQLite em `data/db/vision.sqlite`, um evento por cruzamento, sem foto. Sexo e faixa etária ficam `indefinido`.
- Atraso na tela entre 469 e 513 ms, ritmo cerca de 2,2 fps. Detalhe em [evals/2026-11-11-fase2.md](evals/2026-11-11-fase2.md).
- Testes sem modelo em `tests/test_fase2.py`. Junto com as fases 0 e 1, 35 testes passaram e 1 foi pulado.

O layout a 390 px de largura empilha vídeo, contadores e passagens. O atraso no celular, pela rede da casa, ainda não foi lido; o processo passou a escutar nessa rede em 2026-11-12.

## Decisões da fase 2

- A primeira prova do painel é JPEG por WebSocket, não WebRTC. O MediaMTX fica para depois que o atraso medido fique abaixo de 1 s. aiortc puxa o PyAV e teve relatos de atraso alto. go2rtc, no modo WebRTC, aponta STUN para fora da máquina.
- Pillow 13.0.0 (MIT-CMU) codifica o JPEG. websockets 17.4 (BSD-3-Clause) serve a página e o `/ao-vivo`.
- O banco é o `sqlite3` da biblioteca padrão. O PostgreSQL que escuta em 5432 e 5433 não é deste projeto.
- No ao vivo o ByteTrack recebe cerca de 5 atualizações por segundo, porque o slot fica com o quadro mais recente. A contagem em lote continua no ritmo do arquivo.

## Decisões do usuário — 2026-11-12

- O painel escuta em `0.0.0.0:8765`, na rede da casa. A prova de atraso continua valendo para o localhost.
- Evento, foto e vídeo dividem 100 GB. A mídia mais antiga é apagada. Não há prazo em dias separado da cota.
- A GPU da detecção é tratada como dedicada. O Ollama não é desligado por este projeto.
- As câmeras ligam por Wi-Fi. O modelo exato não foi dado e não bloqueia.
- O fuso da tela é `America/Sao_Paulo`. O banco permanece em UTC.
- A câmera fica a cerca de 4 m. Esse valor é `altura_m` na cena, com `ajuste: automatico`.
- O gabarito manual do noturno não será feito. A fase 1 noturna segue sem critério e fora do caminho do produto.
- A próxima sessão segue a lista em `docs/AGORA.md` sem parar para perguntar.

## Fases 3 a 6 — 2026-11-12

A lista contínua foi implementada e, onde dava para rodar sem modelo novo, foi exercida.

- Cada passagem pode guardar o caminho de um JPEG já borrado em `data/snapshots/`. O módulo de registro não recebe os bytes.
- O ao vivo grava segmentos em `data/recordings/` com o ffmpeg do sistema e libx264. Sem NVENC: a GPU fica com a detecção. Ao fechar o segmento, `liberar` aplica a cota de 100 GB.
- Uma corrida de 80 s do diurno, no porto 8770, processou 130 quadros a cerca de 1,85 fps e deixou 3 mp4. O do meio dura 11,4 s. As passagens novas têm foto. Houve um grupo de 2. A nota do perfil salgados foi gravada; a tela diz que é hipótese.
- No navegador, a página toca o trecho, abre a foto da passagem e troca os indicadores entre hora, direção e potencial. O potencial mostra "hipótese de cliente".
- Uma foto dessa corrida, vista de cima, ainda mostra a pessoa. O mosaico daquela amostra usava bloco de 12 px no quadro 4K e quase some ao ir para 960 px. O bloco passou a acompanhar essa redução. A auditoria com outro detector de rosto não existe, porque não há peso com licença lida.
- Grupos, perfil, indicadores e o ajuste de altura têm teste sem modelo. 56 testes passaram, 1 foi pulado.
- A rede `192.168.0.0/24` foi varrida nas portas 554 e 8554 e com uma sonda ONVIF de TTL 1. Nada respondeu. Sem senha, sem nuvem, sem firmware alternativo.
- O processo `ollama serve` continuou no ar. A GPU estava em 1 MiB antes da detecção e em 1 MiB depois.

O critério "nenhum rosto nítido em disco" não está fechado. Sexo e idade não foram medidos. A câmera da casa não cumpriu 24 h. O empacote não começa.

## Mapa da cena — 2026-11-12

O ao vivo passa a pedir as 80 classes do COCO ao RF-DETR Small, o mesmo peso de antes. A contagem da linha continua restrita às classes da cena, num rastreador separado, para o gabarito do diurno não misturar carro e pessoa.

A página deixa a imagem só com o mosaico. Cada objeto vira uma linha à esquerda, na altura do centro da caixa: pessoa, veículo (carro, moto e os outros), animal pela espécie e o restante como objeto. Calçada, faixa de pedestres e rua não têm classe nesse modelo; continuam visíveis no quadro e não ganham linha.

## Duas câmeras e o mapa 3D — 2026-11-12

O painel passou a desenhar a rua em perspectiva, com calçada, faixa e o leito, e um pino por objeto com nome, sentido e confiança. A câmera ida é o clipe Pexels 18516073 (2 min, gente na rua de pedestres). A volta é o clipe Pexels 12144112 (1 min 15 s, cruzamento), usado em 1080p. As duas entram no mesmo chão pelo sentido do passo. Não há identidade entre uma câmera e a outra.

## Mesmo calçadão e o detalhe dos indicadores — 2026-11-12

As duas câmeras deixaram de ser uma rua de pedestres e um cruzamento de outra cidade. A ida é o Pexels 30507203 e a volta é o Pexels 30507207, o mesmo calçadão da orla em sentidos opostos, com gente e patinetes perto da lente. O mapa desenha mar, passeio e palmeiras. As câmeras ficam a 18 m, uma de cada ponta, e quem aparece no alto de uma imagem cai perto da câmera da outra ponta. Os clipes são duas tomadas, não o mesmo instante.

O indicador do dia ganhou o gráfico das 24 horas, a linha do tempo de cada passagem e a tabela com hora, câmera, classe, direção, companhia, hipótese e a foto já borrada. Clicar numa barra ou num ponto abre esse recorte. Sexo e idade continuam fora.

## Mapa, PNG e a cópia espacial — 2026-11-12

O MVTracker (ICCV 2025) não foi adotado. O cartão no Hugging Face declara Apache 2.0, mas o arquivo `LICENSE` na raiz do repositório respondeu 404 nesta data, e o modelo pede pose de câmera e profundidade. As duas tomadas do calçadão não são o mesmo instante e a RTX 3050 já fica perto de 2 fps com o RF-DETR Small. O WILDTRACK também não entra: a página do EPFL não declara licença permissiva, as imagens são de pessoas reais, e o toolkit no GitHub é GPL-3.0. O desenho do mapa passou a usar volumes no chão, em código deste repositório.

A foto nova da passagem é PNG. O GeoJSON local, em metros do calçadão, sai cifrado com AES-GCM (`cryptography` 50.0.2, Apache-2.0 OR BSD-3-Clause). A chave fica em `data/keys/visor.key`. Um teste confirma que o arquivo não contém o texto do objeto e que o caminho `/transito/` devolve a coleção.

O PostgreSQL 16 deste projeto escuta em `127.0.0.1:5434`, com PostGIS 3.4. O driver é o `pg8000` 1.31.6, BSD-3-Clause. As portas 5432 e 5433 não foram usadas. Um teste gravou o ponto (1,5 m, 6,25 m) e leu de volta com `ST_X` e `ST_Y`. O índice das passagens do dia continua no SQLite. O feed de passagens da página pode ser ocultado. Na tela, a tabela abaixo do mapa mostrou câmera, objeto, sentido, posição e confiança, e o botão trocou o feed para `display: none` sem esconder o mapa, as câmeras nem os indicadores.

## Rua e a faixa da hora — 2026-11-12

O mapa passou a desenhar o leito entre o passeio e as palmeiras, com meio-fio e faixa tracejada. Pessoa, bicicleta e os demais ficam no passeio. Carro, moto, ônibus, caminhão e trem ficam na rua. Barco fica no mar. A posição continua a estimativa pelo pé da caixa.

A imagem ao vivo voltou a marcar cada objeto: uma linha à esquerda, da altura da caixa, com nome e confiança. As duas câmeras levam as próprias caixas na mesma mensagem. Não há retângulo.

`/linha-do-tempo` lê a hora pedida, em São Paulo, na cópia espacial. Cada quadro traz o caminho do PNG e os objetos do GeoJSON. Um ponto gravado antes da rua, fora da faixa da classe, é encaixado nela na leitura; o que já estava na faixa permanece. Na hora 08 deste dia a consulta devolveu 48 imagens e 908 objetos, e avisou que havia mais. As 711 pessoas dessa amostra ficaram no passeio, e carro e moto na rua. Se o PostGIS não tem a hora, o índice do SQLite entrega o PNG e o selo cifrado completa a lista. A página mostra a faixa, a foto e a tabela, e Reproduzir avança esses quadros no mapa.

MVTracker e WILDTRACK seguem de fora. O custo dos dois não compra esta tela: um pede calibração, profundidade e uma licença que não estava no repositório, e ainda disputaria a RTX 3050 que já fica perto de 2 fps; o outro é um conjunto de pessoas reais com toolkit GPL-3.0. A roda que já existe é o PostGIS mais o PNG cifrado.

## Rosto visível e recortes — 2026-11-12

O usuário decidiu que o sistema serve para ver quem entra e quem sai. O laço ao vivo deixou de aplicar o mosaico antes do painel, da foto da passagem e do segmento novo. A página separa o vídeo ao vivo dos recortes: cada pessoa do quadro aparece numa faixa, com o rosto visível, e o clique amplia esse recorte. Não há vetor biométrico.

## Avatares e a vista de cima — 2026-11-12

O volume único do mapa virou avatar: pessoa em pé, animal, veículo e, nas duas pontas, poste com câmera. O ângulo em perspectiva continua o de antes. O botão De cima mostra a mesma cena em planta. Com seis ou mais objetos, ou quando dois ficam perto na tela, cada um vira um ícone e o + abre o detalhe. A imagem ao vivo faz o mesmo quando as caixas se sobrepõem: o ícone fica na pessoa e o + fica na coluna da esquerda. A cena folgada continua com a linha e o nome. Não há retângulo.

## Vídeo contínuo e a tabela do elemento — 2026-11-12

O detector segue perto de 2 fps, então o quadro analisado continua espaçado. As câmeras passam a tocar o arquivo original, no tempo dele, e a tabela fica abaixo. A primeira coluna é o elemento (pessoa, carro, pássaro). O sentido conta ida e volta. O tempo é o quanto o elemento ficou na cena, os dois sentidos juntos. Companhia, velocidade e parada entram na mesma linha, para os indicadores. A faixa de fotos da hora permanece. O arquivo contínuo só sai em `/fonte/ida` e `/fonte/volta`, sem o caminho no JSON.

Os testes da lógica passaram. A página nova não foi aberta no navegador nessa hora: o processo que já escutava em `8765` ainda servia a página antiga.

## Conferência no navegador — 2026-11-12

O painel foi reiniciado com as duas câmeras do calçadão e a página atual. Por volta de 11:20 (São Paulo), no `127.0.0.1:8765`:

- O arquivo da ida avançou 3,0 s em 3 s de relógio, e o da volta o mesmo. Os dois estavam tocando, em 1080p, com cerca de 15 s de duração, e recomeçaram sem pausa.
- A tabela da análise começa por Elemento. Uma linha lida foi Pessoa, câmera ida, id 457, sentido `ida 1× · volta 0×`, 17 s na cena. A legenda diz que o tempo junta os dois sentidos.
- Clicar na barra das 10h trocou o filtro para as passagens dessa hora e a faixa para 48 PNGs da cópia espacial. As 48 abriram, a 960 px.
- O número de atraso na tela ficou em cerca de 2,5 s, com o detector a 0,8 fps. Esse número é o quadro analisado. A prova de 469–513 ms do transporte não foi refeita.

## Entrada, saída e uma linha do tempo — 2026-11-12

A queda de conexão tinha deixado só a contagem de pessoas diferentes no banco. A página foi completada e o painel reiniciado.

No navegador, por volta de 12:48 (São Paulo), as quatro telas ficam numa fileira e a barra move as duas de uma vez. A tabela começa pela data e hora do vídeo, o elemento vem com o identificador (`Pessoa 60`) e Entrada e Saída são números de passagens. Hoje, no topo, soma pessoas distintas de cada câmera. O mapa ficou abaixo, com o título Mapeamento.

Em seguida a câmera e o mapeamento trocaram de lugar. Câmera Entrada e Câmera Saída passam o vídeo sem interrupção. Mapeamento entrada e Mapeamento saída mostram o quadro analisado. A barra leva os dois vídeos juntos: de 13,8 s foram para cerca de 1,8 s e seguiram no mesmo passo.

## A barra, a curva e o vídeo de 10 minutos — 2026-11-12

O mapeamento e o mapa usavam o último quadro ao vivo, e o chão era uma faixa reta. A leitura de cada instante fica guardada pelo segundo do arquivo. A barra desenha essa leitura nas duas telas de mapeamento e coloca os objetos dela no mapa. Onde o detector ainda não passou, a tela diz que não há leitura naquele instante.

A via sai dos objetos que ficam parados: banco, cadeira, planta, placa e veículo imóvel. A perspectiva é tirada antes, para uma fileira reta não parecer curva. Sem pontos suficientes, o desenho continua reto. Não é uma planta medida.

Os arquivos de teste, de 600 s, estão em `data/videos/teste-entrada-10min.mp4` e `data/videos/teste-saida-10min.mp4`. São o par do calçadão repetido.

A primeira curva ficou desalinhada. Cadeiras e bancos dos dois lados entravam no mesmo eixo e o deslocamento passava de 6 m, então a rua dobrava sobre o passeio. Ao mesmo tempo o mapeamento só aparecia se a leitura estivesse a menos de 2,5 s da barra. O vídeo e o detector se afastam, e as duas telas ficavam vazias.

A correção, vista por volta de 13:50 (São Paulo), guarda a ordem mar, passeio, rua e palmeiras. A curva, quando existe, não passa de 2,2 m e não dá salto. Entram nela banco, planta e placa, não cadeira nem veículo. A imagem mapeada não é mais apagada: ao vivo fica a leitura recente e, na barra, a mais próxima daquele instante. No navegador as duas telas tinham imagem, e ir de 20 s para 12 s trocou as duas. O atraso de 469–513 ms não foi medido de novo.

## O chão sai do quadro parado — 2026-11-12

O desenho com faixas e curva não tinha a cara nem a nitidez da imagem. Cada vídeo agora entrega o quadro que menos se move. As pessoas detectadas saem: o pedaço vem de outra amostra sem elas, e o que não acha doador é preenchido com o chão ao redor. Em perspectiva o mapa é essa imagem. De cima, o trecho abaixo do horizonte é aberto em planta. Entrada e saída fazem isso sozinhas, em `/modelo/ida` e `/modelo/volta`. O objeto senta no pé da caixa dessa imagem.

## O mapa volta a ser 3D — 2026-11-12

A foto do quadro parado ficou borrada onde as pessoas tinham estado e não era o mapa. O painel desenha de novo a cena em 3D, reta. O quadro parado informa o que existe: uma ou mais ruas, a faixa quando há listra clara e escura, e o farol quando o detector marca um semáforo em pelo menos duas amostras. Um cruzamento mostra a rua que segue e a que atravessa. MapTR, BEVHeight e SegFormer ficaram de fora pelo registro no radar.

A câmera de cima, no vídeo parado `diurno-pexels-39561043.mp4`, leu a planta inteira, mas o desenho ficou em blocos e o usuário pediu o template anterior. O painel ao vivo voltou ao par do calçadão.

A barra das quatro telas fica no fim no ao vivo. As câmeras pausam no segundo do detector, e arrastar a barra leva as duas câmeras e o radar juntos. A linha da tabela destaca o elemento; cada passagem contada guarda o segundo do arquivo para a faixa de horários.
