"""Detector RF-DETR, só nos tamanhos Apache 2.0.

Os pesos Atto, Femto, Pico, XL e 2XL usam a licença PML e não entram aqui.
"""

from collections.abc import Callable

import numpy as np

from vision.detection.mosaico import deslocar, recortes, suprimir
from vision.detection.tipos import CLASSES_COCO_INGLES, NOME_POR_ID, Caixa, Deteccao
from vision.quadro import Quadro

TAMANHOS = ("nano", "small", "medium", "large")


def _classes_do_pacote() -> None:
    from rfdetr.assets.coco_classes import COCO_CLASSES

    for indice, ingles in CLASSES_COCO_INGLES.items():
        if COCO_CLASSES[indice] != ingles:
            raise RuntimeError(
                f"índice COCO {indice} é {COCO_CLASSES[indice]!r}, esperado {ingles!r}"
            )


def _modelo(tamanho: str):
    if tamanho not in TAMANHOS:
        raise ValueError(
            f"tamanho {tamanho!r} fora dos modelos Apache 2.0: {', '.join(TAMANHOS)}"
        )
    from rfdetr import RFDETRLarge, RFDETRMedium, RFDETRNano, RFDETRSmall

    classes = {
        "nano": RFDETRNano,
        "small": RFDETRSmall,
        "medium": RFDETRMedium,
        "large": RFDETRLarge,
    }
    _classes_do_pacote()
    return classes[tamanho]()


class DetectorRfDetr:
    """Recorta o quadro, detecta e devolve caixas no quadro inteiro."""

    def __init__(
        self,
        tamanho: str,
        limiar: float,
        classes: set[str],
        lado: int,
        passo: int,
        limiar_nms: float,
        lote: int = 4,
        modelo: Callable[..., object] | None = None,
    ) -> None:
        if not 0 < limiar < 1:
            raise ValueError("limiar de detecção tem de estar entre 0 e 1")
        if lote < 1:
            raise ValueError("lote tem de ser ao menos 1")
        desconhecidas = classes - set(NOME_POR_ID.values())
        if desconhecidas:
            raise ValueError(f"classe desconhecida: {', '.join(sorted(desconhecidas))}")
        self.tamanho = tamanho
        self.limiar = limiar
        self.classes = classes
        self.lado = lado
        self.passo = passo
        self.limiar_nms = limiar_nms
        self.lote = lote
        self._modelo = modelo() if modelo is not None else _modelo(tamanho)
        self._lote_ok: bool | None = None

    def detectar(self, quadro: Quadro) -> list[Deteccao]:
        imagem = np.frombuffer(quadro.imagem, dtype=np.uint8).reshape(
            quadro.altura, quadro.largura, 3
        )
        partes: list[Deteccao] = []
        janelas = recortes(quadro.largura, quadro.altura, self.lado, self.passo)
        for inicio in range(0, len(janelas), self.lote):
            grupo = janelas[inicio : inicio + self.lote]
            recortes_imagem = [
                np.ascontiguousarray(imagem[y1:y2, x1:x2]) for x1, y1, x2, y2 in grupo
            ]
            for janela, achados in zip(grupo, self._prever(recortes_imagem), strict=True):
                x1, y1, _, _ = janela
                for deteccao in achados:
                    partes.append(deslocar(deteccao, x1, y1))
        return suprimir(partes, self.limiar_nms)

    def _prever(self, imagens: list[np.ndarray]) -> list[list[Deteccao]]:
        if len(imagens) == 1 or self._lote_ok is False:
            return [
                self._converter(self._modelo.predict(imagem, threshold=self.limiar))
                for imagem in imagens
            ]
        try:
            saida = self._modelo.predict(imagens, threshold=self.limiar)
        except (TypeError, RuntimeError, ValueError):
            self._lote_ok = False
            return [
                self._converter(self._modelo.predict(imagem, threshold=self.limiar))
                for imagem in imagens
            ]
        if not isinstance(saida, list) or len(saida) != len(imagens):
            self._lote_ok = False
            return [
                self._converter(self._modelo.predict(imagem, threshold=self.limiar))
                for imagem in imagens
            ]
        self._lote_ok = True
        return [self._converter(item) for item in saida]

    def _converter(self, saida: object) -> list[Deteccao]:
        xyxy = getattr(saida, "xyxy", None)
        if xyxy is None or len(xyxy) == 0:
            return []
        confiancas = saida.confidence
        classes = saida.class_id
        resultado: list[Deteccao] = []
        for caixa, confianca, classe in zip(xyxy, confiancas, classes, strict=True):
            nome = NOME_POR_ID.get(int(classe))
            if nome is None or nome not in self.classes:
                continue
            x1, y1, x2, y2 = (float(valor) for valor in caixa)
            if x2 <= x1 or y2 <= y1:
                continue
            resultado.append(
                Deteccao(nome, float(confianca), Caixa(x1, y1, x2, y2))
            )
        return resultado
