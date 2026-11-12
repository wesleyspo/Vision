"""Cota de disco do projeto. Evento, foto e vídeo dividem os mesmos 100 GB.

O que pesa é apagado primeiro: o arquivo mais antigo em gravações e fotos.
O banco de eventos só sai se, sozinho, passar da cota.
"""

from pathlib import Path

COTA_PADRAO = 100 * 1024**3
_PASTAS_DE_MIDIA = ("recordings", "snapshots")


def bytes_usados(raiz: Path) -> int:
    if not raiz.exists():
        return 0
    total = 0
    for caminho in raiz.rglob("*"):
        if caminho.is_file():
            total += caminho.stat().st_size
    return total


def liberar(raiz: Path, cota: int = COTA_PADRAO) -> tuple[Path, ...]:
    """Apaga mídia antiga até caber na cota. Não segue link para fora de `raiz`."""
    if cota < 0:
        raise ValueError("cota negativa")
    raiz = raiz.resolve()
    apagados: list[Path] = []
    while bytes_usados(raiz) > cota:
        alvo = _mais_antigo(raiz)
        if alvo is None:
            break
        alvo.unlink()
        apagados.append(alvo)
    return tuple(apagados)


def _mais_antigo(raiz: Path) -> Path | None:
    candidatos: list[Path] = []
    for nome in _PASTAS_DE_MIDIA:
        pasta = raiz / nome
        if not pasta.is_dir():
            continue
        for caminho in pasta.rglob("*"):
            if not caminho.is_file():
                continue
            real = caminho.resolve()
            if not real.is_relative_to(raiz):
                continue
            candidatos.append(caminho)
    if candidatos:
        return min(candidatos, key=lambda item: item.stat().st_mtime)
    banco = _banco_antigo(raiz)
    return banco


def _banco_antigo(raiz: Path) -> Path | None:
    pasta = raiz / "db"
    if not pasta.is_dir():
        return None
    arquivos = [item for item in pasta.glob("*.sqlite*") if item.is_file() and item.resolve().is_relative_to(raiz)]
    if not arquivos:
        return None
    return min(arquivos, key=lambda item: item.stat().st_mtime)
