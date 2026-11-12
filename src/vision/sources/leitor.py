"""Contrato de quem entrega imagens cruas, sem carimbo e sem ritmo."""

from typing import Protocol


class Leitor(Protocol):
    fps: float
    largura: int
    altura: int

    def ler(self) -> bytes | None:
        """Próxima imagem RGB, ou None no fim do arquivo."""

    def reabrir(self) -> None:
        """Volta ao primeiro quadro."""

    def fechar(self) -> None:
        """Libera o arquivo ou o processo. Pode ser chamado mais de uma vez."""
