#!/usr/bin/env bash
# Levantamento de leitura. Não instala nem altera nada.
# Uso: tools/survey/coletar.sh
set -u

section() {
  printf '\n===== %s =====\n' "$1"
}

section "SISTEMA"
uname -a
cat /etc/os-release
uptime
if command -v timedatectl >/dev/null 2>&1; then
  timedatectl
else
  echo "timedatectl: ausente"
fi

section "PROCESSADOR E MEMORIA"
if command -v lscpu >/dev/null 2>&1; then lscpu; else echo "lscpu: ausente"; fi
free -h

section "PLACA DE VIDEO"
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi
  nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv
else
  echo "nvidia-smi: ausente"
fi
if command -v lspci >/dev/null 2>&1; then
  lspci | grep -iE "vga|3d|display" || echo "lspci: nenhum vga/3d/display"
else
  echo "lspci: ausente"
fi
ls -la /dev/dri 2>/dev/null || echo "/dev/dri: ausente"
if command -v vainfo >/dev/null 2>&1; then
  vainfo 2>&1 | head -20
else
  echo "vainfo: ausente"
fi
if command -v nvcc >/dev/null 2>&1; then
  nvcc --version
else
  echo "nvcc: ausente"
fi

section "DISCO"
df -h
if command -v lsblk >/dev/null 2>&1; then
  lsblk -d -o NAME,ROTA,SIZE,MODEL
  lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINT,MODEL,ROTA
else
  echo "lsblk: ausente"
fi

section "FERRAMENTAS"
for c in python3 pip uv docker ffmpeg git node npm; do
  printf '%s: ' "$c"
  if command -v "$c" >/dev/null 2>&1; then
    case "$c" in
      ffmpeg) ffmpeg -version 2>&1 | head -1 ;;
      *) "$c" --version 2>&1 | head -1 ;;
    esac
  else
    echo "ausente"
  fi
done
if command -v ffmpeg >/dev/null 2>&1; then
  ffmpeg -hide_banner -hwaccels
else
  echo "ffmpeg hwaccels: ausente"
fi
if command -v docker >/dev/null 2>&1; then
  docker info 2>/dev/null | grep -iE "runtime|nvidia" || echo "docker info: sem runtime nvidia ou sem permissão"
else
  echo "docker: ausente"
fi

section "REDE"
if command -v ip >/dev/null 2>&1; then
  ip -br addr
  ip route
else
  echo "ip: ausente"
fi
if command -v ss >/dev/null 2>&1; then
  ss -tlnp
else
  echo "ss: ausente"
fi

section "TEMPERATURA"
if command -v sensors >/dev/null 2>&1; then
  sensors
else
  echo "sensors: ausente"
fi
