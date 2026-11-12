"""Relógio monotônico usado para soltar quadros no ritmo da câmera."""

import time
from typing import Protocol


class Relogio(Protocol):
    def agora(self) -> float:
        """Segundos monotônicos."""

    def esperar_ate(self, instante: float) -> None:
        """Bloqueia até `instante`, se ele ainda estiver no futuro."""


class RelogioReal:
    def agora(self) -> float:
        return time.perf_counter()

    def esperar_ate(self, instante: float) -> None:
        falta = instante - time.perf_counter()
        if falta > 0:
            time.sleep(falta)
