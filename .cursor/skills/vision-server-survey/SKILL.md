---
name: vision-server-survey
description: Levanta os dados do servidor e grava docs/SERVER.md. Usar na primeira sessão no servidor, antes de escolher modelos, e quando o hardware mudar.
---

O levantamento de 2026-11-11 já está em docs/SERVER.md e o resumo em docs/AGORA.md. Só repetir se o hardware mudou.

Rodar no servidor. Todos os comandos são de leitura; não instalar nem alterar nada nesta etapa. Se um comando não existir, registrar a ausência, que também é informação.

Linux:

```bash
uname -a; cat /etc/os-release; uptime; timedatectl
lscpu; free -h
nvidia-smi
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
lspci | grep -iE "vga|3d|display"
ls /dev/dri 2>/dev/null; vainfo 2>/dev/null | head -20
df -h; lsblk -d -o NAME,ROTA,SIZE,MODEL
python3 --version; pip --version; uv --version
docker --version; docker info 2>/dev/null | grep -iE "runtime|nvidia"
ffmpeg -version | head -1; ffmpeg -hide_banner -hwaccels
git --version; node --version
ip -br addr; ip route; ss -tlnp
sensors 2>/dev/null
```

Há um script com os mesmos comandos em `tools/survey/coletar.sh`.

Windows (PowerShell), se o servidor for Windows:

```powershell
Get-ComputerInfo -Property OsName,OsVersion,OsArchitecture,CsTotalPhysicalMemory
Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_VideoController | Select Name,AdapterRAM,DriverVersion
nvidia-smi
Get-Volume; Get-PhysicalDisk | Select FriendlyName,MediaType,Size
python --version; docker --version; ffmpeg -version; git --version; node --version; wsl --status
Get-NetIPAddress -AddressFamily IPv4; Get-NetTCPConnection -State Listen | Select LocalPort -Unique
```

Câmeras na rede, só depois de o usuário autorizar nesta conversa, pois envolve varrer a rede local:

- Descoberta ONVIF e portas 554 e 8554 (RTSP) nos endereços da sub-rede.
- Anotar marca, modelo, endereço e, pelo aplicativo do fabricante, se há opção de RTSP ou ONVIF.

Perguntas ao usuário (o que o comando não revela):

- O servidor fica ligado 24 horas? Tem outras funções que disputam processador ou placa de vídeo?
- Modelo exato das duas câmeras e como estão ligadas (cabo ou Wi-Fi).
- Altura e distância das câmeras em relação à calçada; há iluminação à noite?
- Quanto de disco pode ser usado e por quantos dias guardar fotos e vídeos.
- De onde o painel será acessado (só na rede local ou também de fora).

Saída: `docs/SERVER.md`, com a data, uma tabela dos dados coletados e uma seção "Consequências" respondendo:

- Qual acelerador de inferência usar (TensorRT, CUDA, OpenVINO, só CPU).
- Que tamanho de detector cabe em tempo real e quantos streams simultâneos são realistas.
- Se há codificação de vídeo por hardware para a gravação e o painel.
- Quanto de gravação cabe no disco com a retenção prevista.
- O que falta instalar, em ordem.

Marcar como estimativa tudo o que não foi medido.
