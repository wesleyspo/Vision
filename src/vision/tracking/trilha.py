"""Trilha de um objeto enquanto ele cruza a cena."""

from dataclasses import dataclass

from vision.detection.tipos import Caixa


@dataclass(frozen=True)
class Trilha:
    id: int
    classe: str
    confianca: float
    caixa: Caixa
    trajetoria: tuple[tuple[float, float], ...]
