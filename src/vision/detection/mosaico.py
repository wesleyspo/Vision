"""Recorta o quadro, junta as caixas e suprime duplicatas na sobreposição.

O detector redimensiona a entrada para algumas centenas de pixels. Num quadro
de rua em 4K a pessoa vira um ponto. Vários recortes mantêm o tamanho dela.
"""

from vision.detection.tipos import Caixa, Deteccao


def recortes(
    largura: int,
    altura: int,
    lado: int,
    passo: int,
) -> list[tuple[int, int, int, int]]:
    """Retângulos (x1, y1, x2, y2) que cobrem o quadro.

    `lado` zero devolve o quadro inteiro. O passo não pode abrir buraco.
    """

    if largura <= 0 or altura <= 0:
        raise ValueError("quadro sem tamanho")
    if lado <= 0 or (lado >= largura and lado >= altura):
        return [(0, 0, largura, altura)]
    if passo <= 0 or passo > lado:
        raise ValueError("passo do recorte tem de caber no lado, sem buraco")

    def eixos(total: int) -> list[int]:
        if total <= lado:
            return [0]
        posicoes = list(range(0, total - lado + 1, passo))
        ultima = total - lado
        if posicoes[-1] != ultima:
            posicoes.append(ultima)
        return posicoes

    return [
        (x, y, min(x + lado, largura), min(y + lado, altura))
        for y in eixos(altura)
        for x in eixos(largura)
    ]


def deslocar(deteccao: Deteccao, dx: float, dy: float) -> Deteccao:
    caixa = deteccao.caixa
    return Deteccao(
        deteccao.classe,
        deteccao.confianca,
        Caixa(caixa.x1 + dx, caixa.y1 + dy, caixa.x2 + dx, caixa.y2 + dy),
    )


def _iou(uma: Caixa, outra: Caixa) -> float:
    x1 = max(uma.x1, outra.x1)
    y1 = max(uma.y1, outra.y1)
    x2 = min(uma.x2, outra.x2)
    y2 = min(uma.y2, outra.y2)
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    area_uma = max(0.0, uma.x2 - uma.x1) * max(0.0, uma.y2 - uma.y1)
    area_outra = max(0.0, outra.x2 - outra.x1) * max(0.0, outra.y2 - outra.y1)
    uniao = area_uma + area_outra - inter
    if uniao <= 0:
        return 0.0
    return inter / uniao


def suprimir(deteccoes: list[Deteccao], limiar: float) -> list[Deteccao]:
    """Fica a caixa de maior confiança quando duas da mesma classe se sobrepõem."""

    if not 0 < limiar <= 1:
        raise ValueError("limiar de sobreposição tem de estar entre 0 e 1")
    por_classe: dict[str, list[Deteccao]] = {}
    for deteccao in deteccoes:
        por_classe.setdefault(deteccao.classe, []).append(deteccao)
    saida: list[Deteccao] = []
    for grupo in por_classe.values():
        ordem = sorted(grupo, key=lambda item: item.confianca, reverse=True)
        while ordem:
            atual = ordem.pop(0)
            saida.append(atual)
            ordem = [
                item for item in ordem if _iou(atual.caixa, item.caixa) < limiar
            ]
    return saida
