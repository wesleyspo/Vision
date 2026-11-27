"""Arquivos de vídeo e foto que o painel pode entregar. Nada fora da pasta."""

import json
import re
from pathlib import Path

_RELATIVO = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*")


def abrir_seguro(pasta: Path, relativo: str, sufixos: tuple[str, ...]) -> Path | None:
    if not relativo or not _RELATIVO.fullmatch(relativo):
        return None
    if ".." in relativo.split("/") or not relativo.endswith(sufixos):
        return None
    raiz = pasta.resolve()
    candidato = (raiz / relativo).resolve()
    if not candidato.is_relative_to(raiz) or not candidato.is_file():
        return None
    return candidato


def listar_videos(pasta: Path) -> list[dict[str, object]]:
    if not pasta.is_dir():
        return []
    arquivos = [item for item in pasta.rglob("*.mp4") if item.is_file()]
    arquivos.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    lista: list[dict[str, object]] = []
    raiz = pasta.resolve()
    for caminho in arquivos[:40]:
        real = caminho.resolve()
        if not real.is_relative_to(raiz):
            continue
        meta: dict[str, object] = {}
        lado = caminho.with_suffix(".json")
        if lado.is_file():
            try:
                bruto = json.loads(lado.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                bruto = {}
            if isinstance(bruto, dict):
                meta = bruto
        lista.append(
            {
                "arquivo": caminho.resolve().relative_to(raiz).as_posix(),
                "camera": str(meta.get("camera") or ""),
                "inicio": str(meta.get("inicio") or ""),
                "fim": str(meta.get("fim") or ""),
                "quadros": int(meta.get("quadros") or 0),
            }
        )
    return lista


def limitar_faixa(inicio: int, fim: int, tamanho: int, maximo: int = 8 * 1024 * 1024) -> tuple[int, int]:
    """Corta um intervalo para caber na memória. O cliente pede o próximo pedaço."""
    if maximo < 1:
        raise ValueError("faixa máxima tem de ser positiva")
    if inicio < 0 or fim <= inicio:
        raise ValueError("faixa inválida")
    return inicio, min(fim, tamanho, inicio + maximo)


def ler_faixa(caminho: Path, intervalo: tuple[int, int] | None) -> tuple[int, int, int, bytes]:
    """Lê só o intervalo pedido. Sem intervalo, lê o arquivo inteiro."""
    tamanho = caminho.stat().st_size
    if intervalo is None:
        inicio, fim = 0, tamanho
    else:
        inicio, fim = intervalo
        fim = min(fim, tamanho)
    with caminho.open("rb") as arquivo:
        arquivo.seek(inicio)
        return inicio, fim, tamanho, arquivo.read(fim - inicio)


def recorte(tamanho: int, faixa: str | None) -> tuple[int, int] | None:
    """Devolve o intervalo pedido, ou None para o arquivo inteiro."""
    if not faixa:
        return None
    texto = faixa.strip()
    if not texto.startswith("bytes="):
        raise ValueError("faixa inválida")
    pedaco = texto[6:].split(",", 1)[0]
    if "-" not in pedaco:
        raise ValueError("faixa inválida")
    inicio_txt, fim_txt = pedaco.split("-", 1)
    if inicio_txt == "":
        quantidade = int(fim_txt)
        if quantidade <= 0:
            raise ValueError("faixa inválida")
        inicio = max(0, tamanho - quantidade)
        fim = tamanho
    else:
        inicio = int(inicio_txt)
        fim = tamanho if fim_txt == "" else int(fim_txt) + 1
    if inicio < 0 or inicio >= tamanho or fim <= inicio:
        raise ValueError("faixa inválida")
    return inicio, min(fim, tamanho)
