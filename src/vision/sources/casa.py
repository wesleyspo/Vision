"""Procura câmera na rede da casa. Sem credencial, sem nuvem e sem outra rede."""

import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor

from vision.painel.rede import enderecos_da_casa
from vision.sources.ffmpeg import achar_binario

_PORTAS = (554, 8554)
_CAMINHOS = ("/", "/stream1", "/h264", "/live")


def ip_de_casa(ip: str) -> bool:
    partes = ip.split(".")
    if len(partes) != 4 or not all(parte.isdigit() for parte in partes):
        return False
    numeros = [int(parte) for parte in partes]
    if any(numero > 255 for numero in numeros):
        return False
    primeiro, segundo = numeros[0], numeros[1]
    if primeiro == 10:
        return True
    if primeiro == 192 and segundo == 168:
        return True
    return primeiro == 172 and 16 <= segundo <= 31


def hosts_da_rede(ip: str) -> list[str]:
    if not ip_de_casa(ip):
        return []
    prefixo = ".".join(ip.split(".")[:3])
    return [f"{prefixo}.{indice}" for indice in range(1, 255) if f"{prefixo}.{indice}" != ip]


def porta_aberta(ip: str, porta: int, timeout: float) -> bool:
    if not ip_de_casa(ip):
        return False
    try:
        with socket.create_connection((ip, porta), timeout=timeout):
            return True
    except OSError:
        return False


def sondar_onvif(ip_local: str, espera: float = 1.5) -> list[str]:
    """WS-Discovery na interface local, com TTL 1. Não sai da rede da casa."""
    if not ip_de_casa(ip_local):
        return []
    mensagem = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" '
        b'xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
        b'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
        b'xmlns:dn="http://www.onvif.org/ver10/network/wsdl">'
        b"<e:Header>"
        b"<w:MessageID>uuid:3b1f8c2a-7e4d-4a6b-9c1e-5d2a8f0b6c41</w:MessageID>"
        b"<w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>"
        b"<w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>"
        b"</e:Header><e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body>"
        b"</e:Envelope>"
    )
    soquete = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        soquete.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        soquete.settimeout(espera)
        soquete.bind((ip_local, 0))
        soquete.sendto(mensagem, ("239.255.255.250", 3702))
        ips: set[str] = set()
        while True:
            try:
                dados, endereco = soquete.recvfrom(8192)
            except TimeoutError:
                break
            if not ip_de_casa(endereco[0]):
                continue
            texto = dados.lower()
            if b"probematch" in texto or b"onvif" in texto:
                ips.add(endereco[0])
    except OSError:
        return []
    finally:
        soquete.close()
    return sorted(ips)


def stream_sem_senha(ip: str, ffprobe: str) -> bool:
    """True se algum caminho RTSP abre sem usuário nem senha."""
    for porta in _PORTAS:
        for caminho in _CAMINHOS:
            endereco = f"rtsp://{ip}:{porta}{caminho}"
            try:
                resultado = subprocess.run(
                    [
                        ffprobe,
                        "-v",
                        "error",
                        "-rw_timeout",
                        "3000000",
                        "-i",
                        endereco,
                        "-show_entries",
                        "stream=codec_type",
                        "-of",
                        "csv=p=0",
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
            except (OSError, subprocess.TimeoutExpired):
                continue
            if resultado.returncode == 0 and "video" in resultado.stdout:
                return True
    return False


def procurar(timeout: float = 0.25) -> dict[str, object]:
    """Varre só as redes privadas desta máquina. Não usa conta de nuvem."""
    ips = [ip for ip in enderecos_da_casa() if ip_de_casa(ip)]
    redes: list[str] = []
    hosts: list[str] = []
    vistos: set[str] = set()
    for ip in ips:
        rede = ".".join(ip.split(".")[:3]) + ".0/24"
        if rede in vistos:
            continue
        vistos.add(rede)
        redes.append(rede)
        hosts.extend(hosts_da_rede(ip))
    abertas: list[str] = []
    with ThreadPoolExecutor(max_workers=64) as pool:
        futuros = [
            (host, porta, pool.submit(porta_aberta, host, porta, timeout))
            for host in hosts
            for porta in _PORTAS
        ]
        vistos: set[str] = set()
        for host, _porta, futuro in futuros:
            if futuro.result() and host not in vistos:
                vistos.add(host)
                abertas.append(host)
    ffprobe = achar_binario("ffprobe")
    streams = [host for host in abertas if ffprobe and stream_sem_senha(host, ffprobe)]
    onvif: list[str] = []
    for ip in ips:
        for encontrado in sondar_onvif(ip):
            if encontrado not in onvif:
                onvif.append(encontrado)
    return {
        "redes": redes,
        "portas_rtsp": abertas,
        "streams_sem_senha": streams,
        "onvif": onvif,
    }
