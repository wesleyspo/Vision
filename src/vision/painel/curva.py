"""Curva da via a partir dos objetos que não se movem.

O pé da caixa continua uma estimativa, não uma planta calibrada. A curva
só nasce quando bancos, plantas, placas ou um veículo parado mudam de
lado na imagem conforme a profundidade. Sem esses pontos, a via segue reta.
"""

from dataclasses import dataclass, field

from vision.painel.chao import ALCANCE_M, COMPRIMENTO_M, PASSEIO_A, PASSEIO_B, RECUO_M
from vision.tracking.trilha import Trilha

FIXOS = frozenset(
    {
        "semaforo",
        "hidrante",
        "placa_pare",
        "parquimetro",
        "banco",
        "vaso_planta",
    }
)
CENTRO_PASSEIO = (PASSEIO_A + PASSEIO_B) / 2
# O horizonte e a escala não são um levantamento. A rampa impede que um
# banco isolado dobre o passeio para o outro lado da rua.
_HORIZONTE = 0.42
_ESCALA_M = 3.0
_DESVIO_MAX_M = 2.2
_RAMPA_M = 0.35
_MIN_BINS = 3
_MIN_SPAN_M = 4.0
_MIN_CURVA_M = 0.45
_MIN_VEZES = 3
_PARADO_PX = 24.0


def x_do_eixo(eixo: list[tuple[float, float]] | tuple[tuple[float, float], ...], z: float) -> float:
    pontos = sorted((float(item[0]), float(item[1])) for item in eixo)
    if z <= pontos[0][0]:
        return pontos[0][1]
    if z >= pontos[-1][0]:
        return pontos[-1][1]
    for indice in range(1, len(pontos)):
        z0, x0 = pontos[indice - 1]
        z1, x1 = pontos[indice]
        if z <= z1 and z1 > z0:
            t = (z - z0) / (z1 - z0)
            return x0 + t * (x1 - x0)
    return pontos[-1][1]


@dataclass
class Via:
    _bins: dict[tuple[str, int], tuple[float, float, int]] = field(default_factory=dict)

    def observar(self, trilhas: list[Trilha], largura: int, altura: int, papel: str) -> None:
        if papel not in {"ida", "volta"} or largura <= 0 or altura <= 0:
            return
        for trilha in trilhas:
            if not _entra(trilha):
                continue
            medido = _pe(trilha, largura, altura, papel)
            if medido is None:
                continue
            z, u, v = medido
            chave = (trilha.classe, round(z * 2))
            anterior_u, anterior_v, vezes = self._bins.get(chave, (u, v, 0))
            if vezes == 0:
                mistura_u, mistura_v = u, v
            else:
                mistura_u = anterior_u * 0.8 + u * 0.2
                mistura_v = anterior_v * 0.8 + v * 0.2
            self._bins[chave] = (mistura_u, mistura_v, min(vezes + 1, 80))

    def eixo(self) -> list[tuple[float, float]]:
        grupos: dict[int, list[tuple[float, float]]] = {}
        for (_classe, z_dm), (u, v, vezes) in self._bins.items():
            if vezes < _MIN_VEZES:
                continue
            grupos.setdefault(z_dm, []).append((u, v))
        if len(grupos) < _MIN_BINS:
            return []
        ordem = sorted(grupos)
        amostras = []
        for z_dm in ordem:
            pares = sorted(grupos[z_dm])
            us = [item[0] for item in pares]
            vs = [item[1] for item in pares]
            if max(us) - min(us) > 0.12:
                u = (min(us) + max(us)) / 2
            else:
                u = us[len(us) // 2]
            v = vs[len(vs) // 2]
            amostras.append((z_dm / 2, u, v))
        if amostras[-1][0] - amostras[0][0] < _MIN_SPAN_M:
            return []
        vp = _sumidouro(amostras)
        angs = [_angulo(u, v, vp) for _z, u, v in amostras]
        base = angs[0]
        bruto = [
            (z, CENTRO_PASSEIO + _limitar((ang - base) * _ESCALA_M))
            for (z, _u, _v), ang in zip(amostras, angs, strict=True)
        ]
        curva = _rampa(_suave(bruto))
        if not curva or max(abs(x - CENTRO_PASSEIO) for _z, x in curva) < _MIN_CURVA_M:
            return []
        return curva


def _suave(pontos: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(pontos) < 3:
        return pontos
    saida: list[tuple[float, float]] = []
    for indice, (z, x) in enumerate(pontos):
        if indice == 0 or indice == len(pontos) - 1:
            saida.append((z, x))
            continue
        media = (pontos[indice - 1][1] + x + pontos[indice + 1][1]) / 3
        saida.append((z, media))
    return saida


def _rampa(pontos: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(pontos) < 2:
        return pontos
    saida = [pontos[0]]
    for z, x in pontos[1:]:
        z0, x0 = saida[-1]
        limite = _RAMPA_M * max(0.2, z - z0)
        saida.append((z, _limitar(min(x0 + limite, max(x0 - limite, x)) - CENTRO_PASSEIO) + CENTRO_PASSEIO))
    return saida


def _entra(trilha: Trilha) -> bool:
    if trilha.classe not in FIXOS:
        return False
    return _parado(trilha)


def _parado(trilha: Trilha) -> bool:
    pontos = trilha.trajetoria
    if len(pontos) < 2:
        return True
    xs = [ponto[0] for ponto in pontos]
    ys = [ponto[1] for ponto in pontos]
    return max(xs) - min(xs) < _PARADO_PX and max(ys) - min(ys) < _PARADO_PX


def _pe(trilha: Trilha, largura: int, altura: int, papel: str) -> tuple[float, float, float] | None:
    caixa = trilha.caixa
    u = min(1.0, max(0.0, ((caixa.x1 + caixa.x2) / 2) / largura))
    v = min(1.0, max(0.0, caixa.y2 / altura))
    if v <= _HORIZONTE + 0.04:
        return None
    fundo = (1.0 - v) * ALCANCE_M
    if papel == "ida":
        z = RECUO_M + fundo
    else:
        z = COMPRIMENTO_M - RECUO_M - fundo
        u = 1.0 - u
    return z, u, v


def _angulo(u: float, v: float, sumidouro: float) -> float:
    return (u - sumidouro) / max(0.05, v - _HORIZONTE)


def _sumidouro(amostras: list[tuple[float, float, float]]) -> float:
    melhor = 0.5
    menor = float("inf")
    for passo in range(21):
        candidato = 0.30 + passo * 0.02
        angs = [_angulo(u, v, candidato) for _z, u, v in amostras]
        media = sum(angs) / len(angs)
        variacao = sum((ang - media) ** 2 for ang in angs) / len(angs)
        if variacao < menor:
            menor = variacao
            melhor = candidato
    return melhor


def _limitar(metros: float) -> float:
    return max(-_DESVIO_MAX_M, min(_DESVIO_MAX_M, metros))
