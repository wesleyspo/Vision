"""Conta cruzamentos num arquivo, quadro a quadro, sem gravar imagem."""

import time
from dataclasses import dataclass
from pathlib import Path

from vision.quadro import Quadro
from vision.sources.ffmpeg import LeitorFfmpeg
from vision.zones.linha import (
    Comparacao,
    Cruzamento,
    comparar,
    gabarito_da_cena,
    linhas_da_cena,
    totais,
)


@dataclass(frozen=True)
class ResultadoContagem:
    camera: str
    modelo: str
    quadros: int
    quadros_lidos: int
    duracao: float
    segundos: float
    cruzamentos: tuple[Cruzamento, ...]

    @property
    def fps(self) -> float:
        if self.segundos <= 0:
            return 0.0
        return self.quadros / self.segundos


def contar_video(
    caminho: Path,
    cena: dict[str, object],
    *,
    modelo: str | None = None,
    limiar: float | None = None,
    cada: int = 1,
    max_quadros: int | None = None,
    progresso: bool = False,
) -> ResultadoContagem:
    if cada < 1:
        raise ValueError("o intervalo de quadros tem de ser ao menos 1")
    from vision.detection.rfdetr import DetectorRfDetr
    from vision.tracking.bytetrack import RastreadorByteTrack

    leitor = LeitorFfmpeg(caminho)
    camera = str(cena.get("camera") or "rua")
    tamanho = modelo or str(cena.get("modelo") or "small")
    limiar_deteccao = float(cena.get("limiar") if limiar is None else limiar)
    try:
        linhas, ancora = linhas_da_cena(cena, leitor.largura, leitor.altura)
        classes: set[str] = set()
        for linha in linhas:
            classes.update(linha.classes)
        detector = DetectorRfDetr(
            tamanho=tamanho,
            limiar=limiar_deteccao,
            classes=classes,
            lado=int(cena.get("lado_recorte") or 0),
            passo=int(cena.get("passo_recorte") or 0),
            limiar_nms=float(cena.get("limiar_nms") or 0.5),
            lote=int(cena.get("lote") or 4),
        )
        rastreador = RastreadorByteTrack(
            fps=leitor.fps / cada,
            ancora=ancora,
            limiar_trilha=float(cena.get("limiar_trilha") or 0.4),
        )
        from vision.zones.linha import ContadorLinha

        contador = ContadorLinha(linhas, ancora=ancora)
        eventos: list[Cruzamento] = []
        indice = 0
        processados = 0
        inicio = time.perf_counter()
        while True:
            imagem = leitor.ler()
            if imagem is None:
                break
            if indice % cada == 0:
                carimbo = indice / leitor.fps
                quadro = Quadro(imagem, leitor.largura, leitor.altura, carimbo, camera)
                trilhas = rastreador.atualizar(detector.detectar(quadro))
                eventos.extend(contador.observar(trilhas, carimbo))
                processados += 1
                if progresso and processados % 50 == 0:
                    print(
                        f"quadros {processados}  cruzamentos {len(eventos)}",
                        flush=True,
                    )
                if max_quadros is not None and processados >= max_quadros:
                    indice += 1
                    break
            indice += 1
        duracao = (indice - 1) / leitor.fps if indice else 0.0
        return ResultadoContagem(
            camera=camera,
            modelo=tamanho,
            quadros=processados,
            quadros_lidos=indice,
            duracao=duracao,
            segundos=time.perf_counter() - inicio,
            cruzamentos=tuple(eventos),
        )
    finally:
        leitor.fechar()


def texto(resultado: ResultadoContagem, cena: dict[str, object], tolerancia: float = 0.05) -> tuple[str, bool | None]:
    contagem = totais(list(resultado.cruzamentos))
    linhas = [
        f"câmera: {resultado.camera}",
        f"modelo: rf-detr-{resultado.modelo}",
        f"quadros: {resultado.quadros}",
        f"duração do vídeo: {resultado.duracao:.2f} s",
        f"tempo de processamento: {resultado.segundos:.1f} s",
        f"ritmo: {resultado.fps:.2f} fps",
    ]
    if not contagem:
        linhas.append("cruzamentos: 0")
    for chave in sorted(contagem):
        linhas.append(f"{chave[0]} {chave[1]} {chave[2]}: {contagem[chave]}")
    gabarito = gabarito_da_cena(cena)
    if not gabarito:
        linhas.append("critério: sem gabarito manual")
        return "\n".join(linhas), None
    comparacoes = comparar(contagem, gabarito, tolerancia)
    passou = all(item.passou for item in comparacoes)
    for item in comparacoes:
        entrada = item.entrada
        if item.desvio == float("inf"):
            desvio = "infinito"
        else:
            desvio = f"{item.desvio * 100:.2f}%"
        estado = "passou" if item.passou else "não passou"
        linhas.append(
            f"gabarito {entrada.linha} {entrada.classe} {entrada.direcao}: "
            f"medido {item.medido}, manual {entrada.total}, desvio {desvio}, {estado}"
        )
    linhas.append("critério: passou" if passou else "critério: não passou")
    return "\n".join(linhas), passou


def detalhe(resultado: ResultadoContagem) -> str:
    linhas = []
    for evento in resultado.cruzamentos:
        linhas.append(
            f"{evento.carimbo:8.2f}  {evento.linha}  {evento.classe}  "
            f"{evento.direcao}  trilha {evento.trilha_id}"
        )
    return "\n".join(linhas)
