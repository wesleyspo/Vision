"""Quadro entregue por qualquer fonte: imagem, carimbo e câmera."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Quadro:
    """Um quadro já decodificado.

    `imagem` é RGB de 8 bits, empacotado por linha, com `largura * altura * 3` bytes.
    `carimbo` é o instante da captura simulada, em segundos, e só cresce.
    `posicao` é o segundo deste quadro dentro do arquivo. Volta a zero quando o arquivo recomeça.
    """

    imagem: bytes
    largura: int
    altura: int
    carimbo: float
    camera: str
    posicao: float = 0.0

    def __post_init__(self) -> None:
        esperado = self.largura * self.altura * 3
        if self.largura <= 0 or self.altura <= 0:
            raise ValueError("quadro sem tamanho")
        if len(self.imagem) != esperado:
            raise ValueError(
                f"imagem com {len(self.imagem)} bytes; esperado {esperado}"
            )

    def __repr__(self) -> str:
        return (
            f"Quadro(camera={self.camera!r}, carimbo={self.carimbo:.3f}, "
            f"tamanho={self.largura}x{self.altura})"
        )
