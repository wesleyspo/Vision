"""PNG já borrado de uma passagem. O GeoJSON do trânsito sai cifrado no arquivo."""

import re
from pathlib import Path

_NOME = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?")


def salvar(
    imagem: bytes,
    largura: int,
    altura: int,
    pasta: Path,
    nome: str,
    *,
    largura_max: int = 960,
    transito: dict[str, object] | None = None,
    chave: bytes | None = None,
) -> str:
    """Grava o PNG e devolve o caminho relativo à pasta de fotos."""
    if not _NOME.fullmatch(nome) or ".." in nome.split("/") or not nome.endswith(".png"):
        raise ValueError("nome de foto inválido")
    if largura <= 0 or altura <= 0 or len(imagem) != largura * altura * 3:
        raise ValueError("foto sem o quadro borrado")
    from vision.painel.codificar import codificar_png
    from vision.storage.selo import cifrar

    selo = None
    if transito is not None:
        if chave is None:
            raise ValueError("transito sem chave")
        selo = cifrar(transito, chave)
    destino = (pasta / nome).resolve()
    raiz = pasta.resolve()
    if not destino.is_relative_to(raiz):
        raise ValueError("foto fora da pasta")
    destino.parent.mkdir(parents=True, exist_ok=True)
    png, _, _, _ = codificar_png(imagem, largura, altura, largura_max=largura_max, selo=selo)
    destino.write_bytes(png)
    return nome
