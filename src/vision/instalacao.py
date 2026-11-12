"""Instalação da câmera. A altura entra na cena e o ajuste automático pode refiná-la.

A imagem não mede a altura sozinha. Com pessoas de lado, a mediana da caixa
corrige o palpite inicial e fica entre 2 e 8 m. Vista de cima, a altura
permanece a da cena e a escala sai do corpo visto de cima, cerca de 0,5 m.
"""

import statistics
from dataclasses import dataclass

from vision.detection.tipos import Caixa

PESSOA_M = 1.7
CORPO_VISTO_DE_CIMA_M = 0.5
CAMINHADA_M_S = 1.4
ALTURA_MIN_M = 2.0
ALTURA_MAX_M = 8.0
_AMOSTRAS = 8


@dataclass(frozen=True)
class Instalacao:
    altura_m: float
    ajuste: str
    escala_m_px: float | None = None

    def __post_init__(self) -> None:
        if self.altura_m <= 0:
            raise ValueError("altura da câmera tem de ser positiva")
        if self.ajuste not in {"automatico", "fixo"}:
            raise ValueError("ajuste é automatico ou fixo")
        if self.escala_m_px is not None and self.escala_m_px <= 0:
            raise ValueError("escala da imagem tem de ser positiva")


def da_cena(dados: dict[str, object]) -> Instalacao:
    bruto = dados.get("altura_m")
    altura = 4.0 if bruto is None else float(bruto)
    ajuste = str(dados.get("ajuste") or "automatico")
    return Instalacao(altura_m=altura, ajuste=ajuste)


class AjusteAltura:
    """Acumula caixas de pessoa e refina a instalação quando o ajuste é automático."""

    def __init__(self, inicial: Instalacao) -> None:
        self._inicial = inicial
        self._atual = inicial
        self._alturas: list[float] = []
        self._lados: list[float] = []
        self._aspectos: list[float] = []
        self._quadro = 0

    @property
    def atual(self) -> Instalacao:
        return self._atual

    def observar(self, caixas: list[Caixa], altura_quadro: int) -> None:
        if self._inicial.ajuste != "automatico":
            return
        if altura_quadro < 2:
            return
        self._quadro = altura_quadro
        for caixa in caixas:
            altura = caixa.y2 - caixa.y1
            largura = caixa.x2 - caixa.x1
            if altura < 8 or largura < 8:
                continue
            self._alturas.append(altura)
            self._lados.append(max(altura, largura))
            self._aspectos.append(altura / largura)
        if len(self._alturas) > 200:
            self._alturas = self._alturas[-200:]
            self._lados = self._lados[-200:]
            self._aspectos = self._aspectos[-200:]
        if len(self._alturas) < _AMOSTRAS or self._quadro < 2:
            return
        mediana_altura = statistics.median(self._alturas)
        mediana_lado = statistics.median(self._lados)
        aspecto = statistics.median(self._aspectos)
        if mediana_altura < 8 or mediana_lado < 8:
            return
        if aspecto < 1.2:
            escala = CORPO_VISTO_DE_CIMA_M / mediana_lado
            altura = self._inicial.altura_m
        else:
            escala = PESSOA_M / mediana_altura
            fracao = mediana_altura / self._quadro
            estimado = PESSOA_M / (2 * fracao)
            estimado = min(ALTURA_MAX_M, max(ALTURA_MIN_M, estimado))
            altura = 0.5 * self._inicial.altura_m + 0.5 * estimado
            altura = min(ALTURA_MAX_M, max(ALTURA_MIN_M, altura))
        self._atual = Instalacao(
            altura_m=round(altura, 2),
            ajuste="automatico",
            escala_m_px=escala,
        )
