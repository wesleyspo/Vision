---
name: vision-camera-connect
description: Conecta câmeras reais e entrega um stream local estável. Usar para ligar uma câmera, quando um stream cair, ou ao avaliar a compra de uma câmera.
---

As câmeras são Wi-Fi. O modelo exato não foi informado e não se pergunta de novo. Estado em docs/AGORA.md. Na sessão contínua, esta função só entra depois de foto, grupos, perfil e indicadores. Se nenhum stream responder na rede da casa, o produto segue com arquivo.

Ordem de tentativa:

1. RTSP ou ONVIF nativo, se o aplicativo permitir.
2. go2rtc como ponte. As versões 1.9.13 e 1.9.14 trouxeram suporte a Tuya e melhoraram o de Xiaomi (modelos de 2020 em diante funcionam melhor). A Positivo Casa Inteligente parece ser Tuya, mas o go2rtc exige conta Tuya Smart e é incerto se a conta da Positivo serve.
3. Firmware alternativo, só com decisão explícita do usuário.
4. Câmera barata com RTSP nativo; para o produto, é o caminho recomendável.

Credenciais digitadas pelo usuário em `.env`, nunca no chat. Pontes pela nuvem do fabricante dependem de internet e podem parar: registrar como risco. Usar o stream secundário para detecção e o principal para recortes.

Uma câmera só conta como conectada depois de 24 horas rodando, com reconexão automática e detecção de imagem congelada.

Saída em `docs/CAMERAS.md`.
