"""Pessoas próximas, na mesma direção e velocidade, por alguns segundos.

O grupo vale para o dia em que foi visto. Trocar o dia zera os identificadores.
Não há identidade entre um dia e o outro.
"""

import math
from collections import deque
from dataclasses import dataclass

from vision.instalacao import CAMINHADA_M_S


@dataclass(frozen=True)
class Limites:
    distancia_px: float
    distancia_m: float
    angulo_graus: float
    velocidade_relativa: float
    segundos: float

    def __post_init__(self) -> None:
        if self.distancia_px <= 0 or self.distancia_m <= 0:
            raise ValueError("a distância do grupo tem de ser positiva")
        if self.angulo_graus < 0 or self.segundos <= 0 or self.velocidade_relativa < 0:
            raise ValueError("limite de grupo inválido")


def limites_de(dados: dict[str, object] | None) -> Limites:
    dados = dados or {}
    return Limites(
        distancia_px=float(dados.get("distancia_px") or 120),
        distancia_m=float(dados.get("distancia_m") or 1.2),
        angulo_graus=float(dados.get("angulo_graus") or 35),
        velocidade_relativa=float(dados.get("velocidade_relativa") or 0.45),
        segundos=float(dados.get("segundos") or 2),
    )


def _vetor(fila: deque[tuple[float, float, float]]) -> tuple[float, float] | None:
    if len(fila) < 2:
        return None
    t0, x0, y0 = fila[0]
    t1, x1, y1 = fila[-1]
    if t1 - t0 <= 0:
        return None
    return (x1 - x0) / (t1 - t0), (y1 - y0) / (t1 - t0)


def _angulo(um: tuple[float, float], outro: tuple[float, float]) -> float:
    n1 = math.hypot(*um)
    n2 = math.hypot(*outro)
    if n1 < 1 and n2 < 1:
        return 0.0
    cosseno = (um[0] * outro[0] + um[1] * outro[1]) / (n1 * n2)
    cosseno = max(-1.0, min(1.0, cosseno))
    return math.degrees(math.acos(cosseno))


class Agrupador:
    def __init__(self, limites: Limites) -> None:
        self.limites = limites
        self.escala_m_px: float | None = None
        self._hist: dict[int, deque[tuple[float, float, float]]] = {}
        self._junto: dict[tuple[int, int], float] = {}
        self._grupos: dict[int, int] = {}
        self._tamanhos: dict[int, int] = {}
        self._proximo = 1
        self._dia = ""

    def observar(
        self,
        pessoas: list[tuple[int, float, float]],
        carimbo: float,
        dia: str = "",
    ) -> None:
        if dia != self._dia:
            self._dia = dia
            self._hist.clear()
            self._junto.clear()
            self._grupos.clear()
            self._tamanhos.clear()
            self._proximo = 1
        ativos: set[int] = set()
        for trilha_id, x, y in pessoas:
            ativos.add(trilha_id)
            fila = self._hist.setdefault(trilha_id, deque())
            fila.append((carimbo, x, y))
            while fila and carimbo - fila[0][0] > self.limites.segundos + 1:
                fila.popleft()
        for trilha_id in list(self._hist):
            if trilha_id not in ativos:
                self._hist.pop(trilha_id, None)
        distancia = self._distancia_px()
        pares: set[tuple[int, int]] = set()
        ids = sorted(ativos)
        for indice, esquerda in enumerate(ids):
            for direita in ids[indice + 1 :]:
                if self._par_ok(esquerda, direita, distancia):
                    chave = (esquerda, direita)
                    pares.add(chave)
                    self._junto.setdefault(chave, carimbo)
        for chave in list(self._junto):
            if chave not in pares:
                self._junto.pop(chave, None)
        pai = {trilha_id: trilha_id for trilha_id in ids}

        def achar(trilha_id: int) -> int:
            while pai[trilha_id] != trilha_id:
                pai[trilha_id] = pai[pai[trilha_id]]
                trilha_id = pai[trilha_id]
            return trilha_id

        for (esquerda, direita), desde in self._junto.items():
            if carimbo - desde >= self.limites.segundos:
                raiz_esquerda, raiz_direita = achar(esquerda), achar(direita)
                if raiz_esquerda != raiz_direita:
                    pai[raiz_direita] = raiz_esquerda
        maduros: list[list[int]] = []
        por_raiz: dict[int, list[int]] = {}
        for trilha_id in ids:
            por_raiz.setdefault(achar(trilha_id), []).append(trilha_id)
        for membros in por_raiz.values():
            if len(membros) >= 2:
                maduros.append(sorted(membros))
        maduros.sort(key=min)
        anterior = self._grupos
        novo: dict[int, int] = {}
        tamanhos: dict[int, int] = {}
        usados: set[int] = set()
        for membros in maduros:
            votos: dict[int, int] = {}
            for membro in membros:
                grupo = anterior.get(membro)
                if grupo is not None:
                    votos[grupo] = votos.get(grupo, 0) + 1
            escolhido: int | None = None
            if votos:
                melhor = max(votos, key=lambda grupo: (votos[grupo], -grupo))
                if melhor not in usados:
                    escolhido = melhor
            if escolhido is None:
                escolhido = self._proximo
                self._proximo += 1
            usados.add(escolhido)
            for membro in membros:
                novo[membro] = escolhido
                tamanhos[membro] = len(membros)
        self._grupos = novo
        self._tamanhos = tamanhos

    def membro(self, trilha_id: int) -> tuple[int | None, int]:
        grupo = self._grupos.get(trilha_id)
        if grupo is None:
            return None, 1
        return grupo, self._tamanhos.get(trilha_id, 1)

    def velocidade_px_s(self, trilha_id: int) -> float | None:
        fila = self._hist.get(trilha_id)
        if not fila or len(fila) < 2:
            return None
        t0, x0, y0 = fila[0]
        t1, x1, y1 = fila[-1]
        dt = t1 - t0
        if dt < 0.4:
            return None
        return math.hypot(x1 - x0, y1 - y0) / dt

    def velocidade_relativa(self, trilha_id: int) -> float | None:
        pixels = self.velocidade_px_s(trilha_id)
        if pixels is None or not self.escala_m_px:
            return None
        return (pixels * self.escala_m_px) / CAMINHADA_M_S

    def parou(self, trilha_id: int, limiar: float) -> int | None:
        relativa = self.velocidade_relativa(trilha_id)
        if relativa is None:
            return None
        return 1 if relativa <= limiar else 0

    def _distancia_px(self) -> float:
        if self.escala_m_px:
            return self.limites.distancia_m / self.escala_m_px
        return self.limites.distancia_px

    def _par_ok(self, esquerda: int, direita: int, distancia: float) -> bool:
        uma = self._hist.get(esquerda)
        outra = self._hist.get(direita)
        if not uma or not outra:
            return False
        _, x1, y1 = uma[-1]
        _, x2, y2 = outra[-1]
        if math.hypot(x1 - x2, y1 - y2) > distancia:
            return False
        v1 = _vetor(uma)
        v2 = _vetor(outra)
        if v1 is None or v2 is None:
            return False
        if _angulo(v1, v2) > self.limites.angulo_graus:
            return False
        s1 = math.hypot(*v1)
        s2 = math.hypot(*v2)
        maior = max(s1, s2, 1.0)
        return abs(s1 - s2) / maior <= self.limites.velocidade_relativa
