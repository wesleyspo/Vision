"""Um lugar só. O valor novo substitui o antigo que ninguém leu."""

import threading

from vision.quadro import Quadro


class SlotRecente:
    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._quadro: Quadro | None = None
        self.descartados = 0

    def publicar(self, quadro: Quadro) -> None:
        with self._cond:
            if self._quadro is not None:
                self.descartados += 1
            self._quadro = quadro
            self._cond.notify()

    def pegar(self, timeout: float) -> Quadro | None:
        with self._cond:
            if self._quadro is None:
                self._cond.wait(timeout)
            quadro = self._quadro
            self._quadro = None
            return quadro


class Lugar:
    """Um lugar só para qualquer valor. O novo substitui o que ninguém leu."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._valor: object | None = None
        self.descartados = 0

    def publicar(self, valor: object) -> None:
        with self._cond:
            if self._valor is not None:
                self.descartados += 1
            self._valor = valor
            self._cond.notify()

    def pegar(self, timeout: float) -> object | None:
        with self._cond:
            if self._valor is None:
                self._cond.wait(timeout)
            valor = self._valor
            self._valor = None
            return valor
