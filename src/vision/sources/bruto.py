"""Arquivo cru VRW1, só para medir o ritmo sem ffmpeg.

Não é formato de câmera. O vídeo de rua entra pelo leitor de ffmpeg.
"""

import struct
from pathlib import Path

MAGIA = b"VRW1"
_CABECALHO = struct.Struct("<4sIIII")


class ErroBruto(RuntimeError):
    pass


def escrever(caminho: Path, largura: int, altura: int, fps: float, quadros: int) -> None:
    """Grava quadros RGB de cor chapada. Serve para o teste de ritmo."""
    if largura <= 0 or altura <= 0 or fps <= 0 or quadros <= 0:
        raise ValueError("dimensões, fps e quantidade têm de ser positivos")
    fps_milli = int(round(fps * 1000))
    tamanho = largura * altura * 3
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("wb") as arquivo:
        arquivo.write(_CABECALHO.pack(MAGIA, largura, altura, fps_milli, quadros))
        for indice in range(quadros):
            arquivo.write(bytes((indice & 255,)) + bytes(tamanho - 1))


class LeitorBruto:
    def __init__(self, caminho: Path) -> None:
        self.caminho = caminho
        self._arquivo = caminho.open("rb")
        self._encerrar = False
        cabecalho = self._arquivo.read(_CABECALHO.size)
        if len(cabecalho) != _CABECALHO.size:
            self._arquivo.close()
            raise ErroBruto(f"{caminho} não tem cabeçalho VRW1")
        magia, largura, altura, fps_milli, quadros = _CABECALHO.unpack(cabecalho)
        if magia != MAGIA or largura <= 0 or altura <= 0 or fps_milli <= 0:
            self._arquivo.close()
            raise ErroBruto(f"{caminho} não é um VRW1 válido")
        self.largura = largura
        self.altura = altura
        self.fps = fps_milli / 1000
        self.quadros = quadros
        self._tamanho = largura * altura * 3
        self._indice = 0

    def ler(self) -> bytes | None:
        if self._encerrar or self._indice >= self.quadros:
            return None
        dados = self._arquivo.read(self._tamanho)
        if len(dados) != self._tamanho:
            if self._encerrar:
                return None
            raise ErroBruto(f"quadro incompleto em {self.caminho}")
        self._indice += 1
        return dados

    def reabrir(self) -> None:
        if self._encerrar:
            return
        self._arquivo.seek(_CABECALHO.size)
        self._indice = 0

    def fechar(self) -> None:
        self._encerrar = True
        if not self._arquivo.closed:
            self._arquivo.close()
