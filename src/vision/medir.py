"""Mede se a fonte entrega quadros no ritmo do relógio."""

import threading
from dataclasses import dataclass

from vision.relogio import Relogio, RelogioReal
from vision.slot import SlotRecente
from vision.sources.arquivo import FonteArquivo


@dataclass(frozen=True)
class Medicao:
    camera: str
    fps_fonte: float
    quadros: int
    duracao_parede: float
    carimbo_inicial: float
    carimbo_final: float
    monotonico: bool
    descartados_slot: int
    descartados_fonte: int
    largura: int
    altura: int
    voltas: int

    @property
    def span(self) -> float:
        return self.carimbo_final - self.carimbo_inicial

    @property
    def fps_medido(self) -> float:
        if self.duracao_parede <= 0:
            return 0.0
        return self.quadros / self.duracao_parede

    @property
    def desvio_ritmo(self) -> float:
        if self.duracao_parede <= 0:
            return 1.0
        return abs(self.span - self.duracao_parede) / self.duracao_parede


@dataclass(frozen=True)
class Veredito:
    passou: bool
    motivos: tuple[str, ...]


def avaliar(
    medicao: Medicao,
    *,
    tolerancia_ritmo: float = 0.10,
    tolerancia_fps: float = 0.90,
    tolerancia_descarte: float = 0.05,
) -> Veredito:
    motivos: list[str] = []
    if medicao.quadros < 2:
        motivos.append("chegaram menos de 2 quadros")
    if not medicao.monotonico:
        motivos.append("o carimbo não é estritamente crescente")
    if medicao.desvio_ritmo > tolerancia_ritmo:
        motivos.append(
            f"o span dos carimbos desviou {medicao.desvio_ritmo:.1%} da duração de parede"
        )
    if medicao.fps_fonte > 0 and medicao.fps_medido < tolerancia_fps * medicao.fps_fonte:
        motivos.append(
            f"a entrega ficou em {medicao.fps_medido:.2f} fps, "
            f"abaixo de {tolerancia_fps:.0%} de {medicao.fps_fonte:.2f}"
        )
    if medicao.quadros and medicao.descartados_slot / medicao.quadros > tolerancia_descarte:
        motivos.append(
            f"o slot descartou {medicao.descartados_slot / medicao.quadros:.1%} dos quadros"
        )
    return Veredito(passou=not motivos, motivos=tuple(motivos))


def medir(fonte: FonteArquivo, segundos: float, relogio: Relogio | None = None) -> Medicao:
    """Consome a fonte por `segundos` de relógio. Não guarda imagem."""
    if segundos <= 0:
        raise ValueError("a medição precisa de uma duração positiva")
    relogio = relogio or RelogioReal()
    slot = SlotRecente()
    parar = threading.Event()
    erros: list[BaseException] = []

    def produzir() -> None:
        try:
            for quadro in fonte:
                if parar.is_set():
                    break
                slot.publicar(quadro)
        except Exception as erro:
            if not parar.is_set():
                erros.append(erro)
        finally:
            parar.set()

    inicio = relogio.agora()
    thread = threading.Thread(target=produzir, name="vision-fonte", daemon=True)
    thread.start()
    quadros = 0
    primeiro: float | None = None
    ultimo = 0.0
    anterior: float | None = None
    monotonico = True
    largura = 0
    altura = 0
    duracao = 0.0
    try:
        while relogio.agora() - inicio < segundos:
            quadro = slot.pegar(0.2)
            if quadro is None:
                if parar.is_set() and not thread.is_alive():
                    break
                continue
            if primeiro is None:
                primeiro = quadro.carimbo
            if anterior is not None and quadro.carimbo <= anterior:
                monotonico = False
            anterior = quadro.carimbo
            ultimo = quadro.carimbo
            largura = quadro.largura
            altura = quadro.altura
            quadros += 1
    finally:
        duracao = relogio.agora() - inicio
        parar.set()
        fonte.fechar()
        thread.join(timeout=2)
    if erros:
        raise erros[0]
    if primeiro is None:
        primeiro = 0.0
        ultimo = 0.0
    return Medicao(
        camera=fonte.camera,
        fps_fonte=fonte.fps,
        quadros=quadros,
        duracao_parede=duracao,
        carimbo_inicial=primeiro,
        carimbo_final=ultimo,
        monotonico=monotonico,
        descartados_slot=slot.descartados,
        descartados_fonte=fonte.descartados,
        largura=largura,
        altura=altura,
        voltas=fonte.reaberturas,
    )


def texto(medicao: Medicao, veredito: Veredito) -> str:
    linhas = [
        f"câmera: {medicao.camera}",
        f"tamanho: {medicao.largura}x{medicao.altura}",
        f"fps da fonte: {medicao.fps_fonte:.3f}",
        f"quadros recebidos: {medicao.quadros}",
        f"duração de parede: {medicao.duracao_parede:.3f} s",
        f"span dos carimbos: {medicao.span:.3f} s",
        f"desvio de ritmo: {medicao.desvio_ritmo:.2%}",
        f"fps medido: {medicao.fps_medido:.3f}",
        f"descartes do slot: {medicao.descartados_slot}",
        f"descartes da fonte: {medicao.descartados_fonte}",
        f"voltas do arquivo: {medicao.voltas}",
        f"carimbo monotônico: {'sim' if medicao.monotonico else 'não'}",
        f"critério: {'passou' if veredito.passou else 'não passou'}",
    ]
    if veredito.motivos:
        linhas.append("motivos: " + "; ".join(veredito.motivos))
    return "\n".join(linhas)
