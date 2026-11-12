"""Onde o painel escuta. A rede da casa é 0.0.0.0; o teste fica em 127.0.0.1."""

import subprocess


def normalizar_host(host: str) -> str:
    if host in {"127.0.0.1", "localhost"}:
        return "127.0.0.1"
    if host == "0.0.0.0":
        return "0.0.0.0"
    raise ValueError("o painel escuta em 127.0.0.1 ou em 0.0.0.0, na rede da casa")


def enderecos_da_casa() -> list[str]:
    """IPv4 das interfaces da máquina, sem loopback e sem as redes do Docker."""
    try:
        saida = subprocess.check_output(["ip", "-4", "-o", "addr", "show"], text=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    ips: list[str] = []
    for linha in saida.splitlines():
        partes = linha.split()
        if len(partes) < 4 or partes[2] != "inet":
            continue
        iface = partes[1]
        if iface == "lo" or iface.startswith(("docker", "br-", "veth", "tun", "virbr")):
            continue
        ip = partes[3].split("/")[0]
        if ip.startswith("127."):
            continue
        ips.append(ip)
    return ips
