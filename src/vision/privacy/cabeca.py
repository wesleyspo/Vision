"""Mosaico da cabeça antes de a imagem sair do processo.

Ainda não há detector de rosto. A região da cabeça é o topo da caixa da pessoa.
Se essa região não puder ser borrada, a função falha e o quadro não sai.
"""

import math

from vision.detection.tipos import Caixa


class ErroAnonimizacao(Exception):
    """A imagem não pode ser exibida nem gravada."""


def bloco_para_saida(largura: int, largura_max: int, bloco_saida: int = 12) -> int:
    """O mosaico precisa continuar visível depois que o quadro encolhe para o painel."""
    if largura <= 0 or largura_max <= 0 or bloco_saida < 1:
        raise ErroAnonimizacao("bloco da saída inválido")
    if largura <= largura_max:
        return bloco_saida
    return max(bloco_saida, math.ceil(bloco_saida * largura / largura_max))


def borrar_cabecas(
    imagem: bytes,
    largura: int,
    altura: int,
    caixas: list[Caixa],
    *,
    fracao: float = 0.4,
    bloco: int = 12,
) -> bytes:
    if largura <= 0 or altura <= 0 or len(imagem) != largura * altura * 3:
        raise ErroAnonimizacao("imagem inválida")
    if not 0 < fracao <= 1:
        raise ErroAnonimizacao("fração da cabeça inválida")
    import numpy as np

    quadro = np.frombuffer(imagem, dtype=np.uint8).reshape(altura, largura, 3).copy()
    for caixa in caixas:
        x1 = max(0, min(largura - 1, math.floor(caixa.x1)))
        x2 = max(0, min(largura, math.ceil(caixa.x2)))
        y1 = max(0, min(altura - 1, math.floor(caixa.y1)))
        y2 = max(0, min(altura, math.ceil(caixa.y2)))
        if x2 <= x1 or y2 <= y1:
            raise ErroAnonimizacao("caixa de pessoa sem área")
        y_cabeca = y1 + max(1, math.ceil((y2 - y1) * fracao))
        y_cabeca = min(altura, y_cabeca)
        if y_cabeca <= y1:
            raise ErroAnonimizacao("região da cabeça vazia")
        _mosaico(quadro, x1, y1, x2, y_cabeca, bloco)
    return quadro.tobytes()


def _mosaico(quadro: object, x1: int, y1: int, x2: int, y2: int, bloco: int) -> None:
    import numpy as np

    recorte = quadro[y1:y2, x1:x2]
    altura, largura = recorte.shape[:2]
    if altura < 1 or largura < 1:
        raise ErroAnonimizacao("região da cabeça vazia")
    passo_y = max(1, min(bloco, altura))
    passo_x = max(1, min(bloco, largura))
    linhas = altura // passo_y
    colunas = largura // passo_x
    if linhas < 1 or colunas < 1:
        recorte[:] = recorte.mean(axis=(0, 1)).astype(np.uint8)
        return
    util_y = linhas * passo_y
    util_x = colunas * passo_x
    parte = recorte[:util_y, :util_x]
    pequeno = (
        parte.reshape(linhas, passo_y, colunas, passo_x, 3)
        .mean(axis=(1, 3))
        .astype(np.uint8)
    )
    recorte[:util_y, :util_x] = np.repeat(np.repeat(pequeno, passo_y, axis=0), passo_x, axis=1)
    if util_y < altura:
        recorte[util_y:, :util_x] = recorte[util_y - 1, :util_x]
    if util_x < largura:
        recorte[:, util_x:] = recorte[:, util_x - 1 : util_x]
