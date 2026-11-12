"""Memória de cada elemento enquanto a análise corre.

A primeira coluna da tela é o elemento: pessoa, carro, pássaro. O sentido
conta quantas vezes ele foi na ida e na volta. O tempo é o quanto ficou
na cena, ida e volta juntas. Não identifica a mesma pessoa no dia seguinte
nem de uma câmera para a outra.
"""

from dataclasses import dataclass

from vision.groups.juntos import Agrupador, limites_de
from vision.painel.chao import Pino

_TIPO = {"pessoa": "pessoa", "veiculo": "veículo", "animal": "animal", "objeto": "objeto"}
_ORDEM = {"pessoa": 0, "animal": 1, "veiculo": 2, "objeto": 3}


@dataclass(frozen=True)
class Elemento:
    papel: str
    camera: str
    id: int
    classe: str
    categoria: str
    rotulo: str
    tipo: str
    confianca: float
    x: float
    z: float
    sentido: str
    ida: int
    volta: int
    tempo_s: float
    companhia: str
    velocidade_m_s: float | None
    parada: str
    passagens: tuple[tuple[str, float], ...] = ()


class _Curso:
    def __init__(self, pino: Pino, carimbo: float) -> None:
        self.pino = pino
        self.inicio = carimbo
        self.fim = carimbo
        self.ida = 0
        self.volta = 0
        self.candidato = ""
        self.firme = 0
        self.contado = ""
        self.posicao = carimbo
        self.passagens: list[tuple[str, float]] = []


class Memoria:
    def __init__(self, papel: str, *, sumir_apos: float = 4.0) -> None:
        if papel not in {"ida", "volta"}:
            raise ValueError("papel da câmera é ida ou volta")
        if sumir_apos <= 0:
            raise ValueError("prazo para esquecer o elemento tem de ser positivo")
        self.papel = papel
        self.sumir_apos = sumir_apos
        self._cursos: dict[int, _Curso] = {}
        self._grupos = Agrupador(limites_de({}))
        self._grupos.escala_m_px = 1.0

    def observar(self, pinos: list[Pino], carimbo: float, posicao: float | None = None) -> tuple[Elemento, ...]:
        ativos: set[int] = set()
        for pino in pinos:
            if pino.papel != self.papel:
                continue
            ativos.add(pino.id)
            curso = self._cursos.get(pino.id)
            if curso is None or carimbo < curso.inicio:
                curso = _Curso(pino, carimbo)
                self._cursos[pino.id] = curso
            curso.pino = pino
            curso.fim = carimbo
            curso.posicao = carimbo if posicao is None else posicao
            self._contar(curso, pino.sentido)
        for identificador, curso in list(self._cursos.items()):
            if identificador not in ativos and carimbo - curso.fim > self.sumir_apos:
                self._cursos.pop(identificador, None)
        pessoas = [
            (pino.id, pino.x, pino.z)
            for pino in pinos
            if pino.papel == self.papel and pino.classe == "pessoa"
        ]
        self._grupos.observar(pessoas, carimbo)
        linhas = [self._elemento(curso) for curso in self._cursos.values()]
        linhas.sort(key=lambda item: (_ORDEM.get(item.categoria, 9), -item.tempo_s, -item.confianca, item.id))
        return tuple(linhas)

    def _contar(self, curso: _Curso, sentido: str) -> None:
        if sentido not in {"ida", "volta"}:
            return
        if sentido == curso.candidato:
            curso.firme += 1
        else:
            curso.candidato = sentido
            curso.firme = 1
        if curso.firme >= 2 and sentido != curso.contado:
            if sentido == "ida":
                curso.ida += 1
            else:
                curso.volta += 1
            curso.contado = sentido
            curso.passagens.append((sentido, round(curso.posicao, 2)))
            if len(curso.passagens) > 24:
                del curso.passagens[:-24]

    def _elemento(self, curso: _Curso) -> Elemento:
        pino = curso.pino
        velocidade = self._grupos.velocidade_px_s(pino.id) if pino.classe == "pessoa" else None
        parou = self._grupos.parou(pino.id, 0.15) if pino.classe == "pessoa" else None
        if pino.classe != "pessoa":
            companhia = "—"
        else:
            _, tamanho = self._grupos.membro(pino.id)
            companhia = "sozinho" if tamanho <= 1 else f"grupo de {tamanho}"
        if parou is None:
            parada = "—"
        else:
            parada = "parou" if parou else "em movimento"
        return Elemento(
            papel=pino.papel,
            camera=pino.camera,
            id=pino.id,
            classe=pino.classe,
            categoria=pino.categoria,
            rotulo=_titulo(pino.rotulo or pino.classe),
            tipo=_TIPO.get(pino.categoria, pino.categoria or "objeto"),
            confianca=pino.confianca,
            x=pino.x,
            z=pino.z,
            sentido=f"ida {curso.ida}× · volta {curso.volta}×",
            ida=curso.ida,
            volta=curso.volta,
            tempo_s=max(0.0, curso.fim - curso.inicio),
            companhia=companhia,
            velocidade_m_s=velocidade,
            parada=parada,
            passagens=tuple(curso.passagens),
        )


def _titulo(texto: str) -> str:
    nome = texto.strip() or "objeto"
    return nome[0].upper() + nome[1:]
