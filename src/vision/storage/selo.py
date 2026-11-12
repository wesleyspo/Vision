"""Cifra o GeoJSON que viaja dentro do PNG. A chave não entra no arquivo nem no git."""

import base64
import json
import secrets
from pathlib import Path

ROTULO = "vision.transito"
_TAMANHO = 32


def carregar_chave(caminho: Path) -> bytes:
    if caminho.is_file():
        chave = caminho.read_bytes()
        if len(chave) != _TAMANHO:
            raise ValueError("chave do visor incompleta")
        return chave
    caminho.parent.mkdir(parents=True, exist_ok=True)
    chave = secrets.token_bytes(_TAMANHO)
    try:
        with caminho.open("xb") as arquivo:
            arquivo.write(chave)
        caminho.chmod(0o600)
        return chave
    except FileExistsError:
        return carregar_chave(caminho)


def cifrar(documento: dict[str, object], chave: bytes) -> str:
    if len(chave) != _TAMANHO:
        raise ValueError("chave do visor incompleta")
    if documento.get("type") != "FeatureCollection":
        raise ValueError("transito sem coleção")
    puro = json.dumps(documento, separators=(",", ":"), ensure_ascii=False).encode()
    nonce = secrets.token_bytes(12)
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    caixa = AESGCM(chave).encrypt(nonce, puro, ROTULO.encode())
    return base64.b64encode(nonce + caixa).decode("ascii")


def decifrar(selo: str, chave: bytes) -> dict[str, object]:
    if len(chave) != _TAMANHO or not selo:
        raise ValueError("transito ilegível")
    try:
        bruto = base64.b64decode(selo, validate=True)
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        puro = AESGCM(chave).decrypt(bruto[:12], bruto[12:], ROTULO.encode())
        dados = json.loads(puro)
    except (ValueError, json.JSONDecodeError, Exception) as erro:
        if isinstance(erro, ValueError) and str(erro) == "transito ilegível":
            raise
        raise ValueError("transito ilegível") from None
    if not isinstance(dados, dict) or dados.get("type") != "FeatureCollection":
        raise ValueError("transito ilegível")
    return dados


def ler_selo(caminho: Path) -> str | None:
    from PIL import Image

    with Image.open(caminho) as foto:
        texto = foto.info.get(ROTULO)
    if not isinstance(texto, str) or not texto:
        return None
    return texto
