# Escopo

## 1. O que é o projeto

Um sistema de visão computacional que roda localmente, observa a movimentação de uma área por câmeras comuns e gera indicadores sobre o público que passa: quantas pessoas, em que horários, com que perfil e com que potencial como clientes de um tipo de negócio.

Primeiro uso: doméstico, para avaliar um ponto onde o dono pensa em abrir uma loja de salgados. As câmeras ficam na casa dele, ligadas ao roteador, apontadas para a rua.

Depois: produto para venda, um estudo automatizado de ponto reconfigurável para outros negócios (lojas de carro, de moto etc.) trocando apenas um perfil de análise.

Código aberto: o projeto será compartilhado publicamente.

Sem câmeras no início: o desenvolvimento usa arquivos de vídeo. As câmeras reais entram quando o sistema estiver pronto.

## 2. Princípios

Processamento local. Nenhuma imagem sai do servidor. Sem APIs de nuvem para imagem.

Privacidade desde o projeto. O rosto é borrado antes de qualquer gravação ou exibição. Sem reconhecimento facial, sem vetores biométricos guardados, sem reidentificar pessoas entre dias. Apenas classificação por categorias.

Fonte de vídeo intercambiável. O mesmo pipeline lê arquivo, webcam ou stream de câmera.

Licenças permissivas (Apache 2.0, MIT, BSD) no código e nos pesos dos modelos. Ficam de fora do que é distribuído: AGPL, GPL, "somente pesquisa" e licenças com cobrança comercial.

Medir antes de afirmar. Sexo e idade são estimativas; o sistema mede e mostra a própria margem de erro. Critério de pronto só vale com medição no vídeo de teste e no hardware real.

Dados fora do git. Vídeos, fotos, banco e credenciais ficam em `data/` e `.env`.

Mudanças nesses princípios exigem decisão explícita do usuário.

## 3. Funcionalidades

### Versão 1

| # | Funcionalidade | Descrição |
| --- | --- | --- |
| F1 | Entrada de vídeo | Arquivo em laço simulando câmera ao vivo (ritmo real, carimbos de tempo crescentes). Mesma interface aceita RTSP depois. |
| F2 | Detecção | Pessoas e veículos (carro, moto, bicicleta, ônibus, caminhão). |
| F3 | Rastreamento | ID estável por objeto enquanto cruza a cena, com trajetória. |
| F4 | Contagem | Linhas e zonas virtuais configuráveis; por direção, sem duplicar. |
| F5 | Atributos | Sexo estimado, faixa etária (criança, jovem, adulto, idoso), horário, direção, velocidade relativa. Cada um com a confiança; abaixo do limiar grava "indefinido". |
| F6 | Acompanhada | Pessoas próximas, na mesma direção e velocidade por alguns segundos formam um grupo. |
| F7 | Anonimização | Borrão do rosto ou da região da cabeça antes de salvar ou exibir. |
| F8 | Registro | Um evento por passagem, com foto anonimizada e atributos. |
| F9 | Painel ao vivo | Seção 5. |
| F10 | Gravação | Vídeo anotado (caixas, IDs, trilhas), em segmentos, já anonimizado, com prazo de retenção. |
| F11 | Perfil de negócio | Pontuação de "possível cliente" por regras em arquivo YAML. Primeiro perfil: salgados. |
| F12 | Indicadores | Fluxo por hora e dia da semana; sexo; faixa etária; sozinho x em grupo; potencial por perfil. |
| F13 | Mapa do calçadão | Perspectiva com mar, passeio, palmeiras e um volume por objeto. A posição é estimativa pelo pé da caixa. Abaixo do mapa, uma tabela com câmera, objeto, sentido, posição e confiança. |
| F14 | Foto PNG | A passagem grava um PNG já borrado. O GeoJSON dos objetos daquele instante vai cifrado no arquivo e só o visor do painel o lê. |
| F15 | Cópia espacial | PostgreSQL próprio, com PostGIS, em 127.0.0.1:5434. Guarda o GeoJSON de trânsito. O índice do dia continua no SQLite. Não usa o PostgreSQL das portas 5432 e 5433. |

### Fora da versão 1

Reconhecimento facial, leitura de placas, nuvem, múltiplos locais, aplicativo móvel, integração com vendas.

O MVTracker não entra no pipeline: rastreia pontos 3D e exige câmeras calibradas e profundidade, que esta cena não tem. O conjunto WILDTRACK também não entra: são imagens de pessoas reais sem licença permissiva lida, e o toolkit que o acompanha é GPL-3.0. O mapa usa, em código nosso, a ideia de um volume sobre o chão.

### Depois

Câmeras reais, perfis para carros e motos, relatório de estudo de ponto em PDF, empacotamento para instalar em clientes, calibração da pontuação com vendas reais.

### "Possível cliente"

Não é algo que a câmera observa: é uma hipótese configurável. O perfil combina sinais observáveis.

Salgados: pedestre, passo lento, horário de refeição ou lanche, passa com frequência no mesmo horário (sem identificar a pessoa: conta-se o fluxo), olha ou para em frente ao ponto.

Carros e motos: contagem por tipo de veículo, fluxo por horário, adultos a pé que desaceleram.

Os sinais brutos ficam no evento, para recalcular a pontuação com outro perfil sem reprocessar vídeo.

### Evento de passagem

Campos mínimos: `id`, `camera`, `inicio`, `fim`, `classe`, `direcao`, `linha_cruzada`, `sexo`, `confianca_sexo`, `faixa_etaria`, `confianca_idade`, `grupo_id`, `tamanho_grupo`, `velocidade_relativa`, `parou_na_zona`, `pontuacao_cliente`, `perfil`, `foto` (caminho do PNG anonimizado; o GeoJSON dos objetos daquele instante vai cifrado dentro do arquivo).

## 5. Painel ao vivo

Referência visual: telas de percepção de carros autônomos, com tudo o que o sistema enxerga desenhado sobre o vídeo, em tempo real.

Vídeo com caixa por objeto, cor por classe, ID, trilha do trajeto, rótulo curto ("#42 · mulher · adulta · em grupo"), linhas de contagem e rostos borrados.

Contadores do dia: pessoas, veículos por tipo, por direção, possíveis clientes.

Feed de eventos: miniatura anonimizada, atributos e horário de cada passagem. Esse feed pode ser ocultado, para a tela ficar nas câmeras, no mapa e nos indicadores.

O mapa do calçadão fica ao lado das câmeras. Não há texto solto de objeto sobre o desenho: a tabela abaixo lista cada um. A posição é uma estimativa, não uma medição calibrada.

Gráficos: fluxo por hora, sexo, faixa etária, sozinho x em grupo.

Estado: quadros por segundo, latência, indicador de gravação.

Configuração: desenhar linhas e zonas sobre a imagem; escolher o perfil.

Requisitos: o navegador nunca recebe o quadro original; caixas sincronizadas com o vídeo pelo carimbo de tempo; latência abaixo de 1 segundo, medida e exibida; atualização por push; utilizável no celular.

## 6. Vídeos de teste e câmeras

### Sem câmera

Vídeos livres de ruas e calçadas (Pexels, Pixabay), com câmera fixa e vista de cima para baixo. Ter ao menos um diurno e um noturno.

MOT17 e MOT20 para medir rastreamento com gabarito. Uso só de pesquisa; não redistribuir.

Uma gravação do usuário com o celular fixo na janela, assim que possível, para ter a cena real.

### Câmeras do usuário

Uma Positivo e uma Xiaomi, modelos exatos ainda não informados. Ambas costumam funcionar pela nuvem do fabricante. Ordem de tentativa:

1. RTSP ou ONVIF nativo, se o aplicativo permitir.
2. go2rtc como ponte. As versões 1.9.13 e 1.9.14 trouxeram suporte a Tuya e melhoraram o de Xiaomi (modelos de 2020 em diante funcionam melhor). A Positivo Casa Inteligente parece ser Tuya, mas o go2rtc exige conta Tuya Smart e é incerto se a conta da Positivo serve.
3. Firmware alternativo, só com decisão explícita do usuário.
4. Câmera barata com RTSP nativo; para o produto, é o caminho recomendável.

Uma câmera só conta como conectada depois de 24 horas rodando, com reconexão automática e detecção de imagem congelada.

## 9. Fases

| Fase | Entrega | Critério de pronto |
| --- | --- | --- |
| 0 | Estrutura, levantamento do servidor, vídeo de teste, leitura em laço | Vídeo passando pelo pipeline em tempo real. |
| 1 | Detecção, rastreamento, contagem por linha | Contagem dentro de 5% da contagem manual no vídeo de teste. |
| 2 | Painel ao vivo com sobreposição e contadores | Vídeo anotado no navegador com atraso abaixo de 1 s. |
| 3 | Anonimização, banco de eventos, gravação | Nenhum rosto nítido em disco; eventos consultáveis. |
| 4 | Atributos e grupos | Erro medido contra amostra rotulada à mão (ao menos 200 pessoas). |
| 5 | Perfil de negócio e indicadores | Perfil "salgados" configurável por arquivo; gráficos no painel. |
| 6 | Câmeras reais | Uma câmera ao vivo por 24 h sem intervenção. |
| 7 | Empacotamento e documentação pública | Instalação por um comando; README e licenças. |

Uma fase por vez. Ela só está pronta com o critério medido; se não deu para medir, fica como "implementada, não verificada". A cada fase, registrar em `docs/PROGRESSO.md` o que foi feito, o resultado, as pendências e as decisões com o motivo.

## 12. Riscos e pendências

| Risco | Mitigação |
| --- | --- |
| Câmeras sem RTSP | go2rtc; câmera alternativa barata. |
| Atributos imprecisos à distância ou à noite | Faixas largas, confiança registrada, erro medido, boa posição da câmera. |
| Modelo de atributos sem licença permissiva | Alternativa de licença clara; treino próprio; começar só com contagem e grupos. |
| Servidor sem placa de vídeo | Modelo menor, OpenVINO, menos quadros por segundo. |
| Exigências legais para venda (LGPD) | Anonimização desde a versão 1; consulta a advogado antes de vender (base legal, aviso no local, relatório de impacto). |
| "Possível cliente" sem validação | Tratar como hipótese até haver dados de venda. |

Pendências: modelo exato das câmeras, posição da câmera em relação à rua, licença dos pesos do modelo de atributos. O levantamento do servidor está em [docs/SERVER.md](docs/SERVER.md); as perguntas que o comando não revela continuam abertas.
