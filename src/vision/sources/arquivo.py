"""Fonte de arquivo em laço, no ritmo real, com carimbo crescente."""

import math
from collections.abc import Iterator

from vision.quadro import Quadro
from vision.relogio import Relogio, RelogioReal
from vision.sources.leitor import Leitor


class FonteArquivo:
    """Simula uma câmera ao vivo a partir de um arquivo.

    O carimbo nasce no início da sessão e continua crescendo quando o arquivo
    volta ao começo. Se a leitura atrasar mais de um quadro, o quadro atrasado
    é descartado em vez de formar fila.
    """

    def __init__(
        self,
        leitor: Leitor,
        camera: str,
        *,
        laco: bool = True,
        relogio: Relogio | None = None,
    ) -> None:
        if leitor.fps <= 0:
            raise ValueError("fps da fonte tem de ser positivo")
        self.leitor = leitor
        self.camera = camera
        self.laco = laco
        self.relogio = relogio or RelogioReal()
        self.descartados = 0
        self.reaberturas = 0

    @property
    def fps(self) -> float:
        return self.leitor.fps

    def __iter__(self) -> Iterator[Quadro]:
        inicio = self.relogio.agora()
        indice = 0
        quadro_arquivo = 0
        fins_seguidos = 0
        periodo = 1.0 / self.fps
        while True:
            imagem = self.leitor.ler()
            if imagem is None:
                if not self.laco:
                    return
                fins_seguidos += 1
                if fins_seguidos > 1:
                    return
                self.leitor.reabrir()
                self.reaberturas += 1
                quadro_arquivo = 0
                continue
            fins_seguidos = 0
            posicao = quadro_arquivo / self.fps
            quadro_arquivo += 1
            alvo = inicio + indice * periodo
            atraso = self.relogio.agora() - alvo
            if atraso > periodo:
                self.descartados += 1
                indice = math.floor((self.relogio.agora() - inicio) / periodo) + 1
                continue
            self.relogio.esperar_ate(alvo)
            yield Quadro(
                imagem=imagem,
                largura=self.leitor.largura,
                altura=self.leitor.altura,
                carimbo=alvo,
                camera=self.camera,
                posicao=posicao,
            )
            indice += 1

    def fechar(self) -> None:
        self.leitor.fechar()
