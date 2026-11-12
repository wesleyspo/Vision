"""Conta cada vez que a âncora de uma trilha cruza um segmento.

A mesma passagem não conta de novo enquanto o objeto não mudar de lado.
Quem cruza o prolongamento da reta, fora do segmento, não conta.
"""

import math
from dataclasses import dataclass

from vision.tracking.trilha import Trilha


@dataclass(frozen=True)
class Linha:
    nome: str
    a: tuple[float, float]
    b: tuple[float, float]
    classes: frozenset[str]
    sentido_positivo: str
    sentido_negativo: str
    margem: float = 8.0

    def __post_init__(self) -> None:
        if self.nome == "":
            raise ValueError("linha sem nome")
        if math.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1]) == 0:
            raise ValueError(f"linha {self.nome} tem comprimento zero")
        if self.margem < 0:
            raise ValueError("margem negativa")
        if not self.classes:
            raise ValueError(f"linha {self.nome} sem classes")
        if self.sentido_positivo == self.sentido_negativo:
            raise ValueError("os dois sentidos precisam de nomes diferentes")


@dataclass(frozen=True)
class Cruzamento:
    trilha_id: int
    classe: str
    linha: str
    direcao: str
    carimbo: float


def _produto(a: tuple[float, float], b: tuple[float, float], ponto: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (ponto[1] - a[1]) - (b[1] - a[1]) * (ponto[0] - a[0])


def _lado(ponto: tuple[float, float], linha: Linha) -> int:
    valor = _produto(linha.a, linha.b, ponto)
    comprimento = math.hypot(linha.b[0] - linha.a[0], linha.b[1] - linha.a[1])
    if abs(valor) / comprimento <= linha.margem:
        return 0
    return 1 if valor > 0 else -1


def _no_segmento(
    anterior: tuple[float, float],
    atual: tuple[float, float],
    linha: Linha,
) -> bool:
    antes = _produto(linha.a, linha.b, anterior)
    agora = _produto(linha.a, linha.b, atual)
    if antes == agora:
        return False
    t = antes / (antes - agora)
    if t < 0 or t > 1:
        return False
    cruzamento = (
        anterior[0] + t * (atual[0] - anterior[0]),
        anterior[1] + t * (atual[1] - anterior[1]),
    )
    dx = linha.b[0] - linha.a[0]
    dy = linha.b[1] - linha.a[1]
    comprimento2 = dx * dx + dy * dy
    u = ((cruzamento[0] - linha.a[0]) * dx + (cruzamento[1] - linha.a[1]) * dy) / comprimento2
    return 0 <= u <= 1


class ContadorLinha:
    def __init__(self, linhas: list[Linha], ancora: str = "centro", sumir_apos: float = 2.0) -> None:
        if ancora not in {"centro", "base"}:
            raise ValueError("ancora deve ser centro ou base")
        if sumir_apos <= 0:
            raise ValueError("prazo para esquecer a trilha tem de ser positivo")
        nomes = [linha.nome for linha in linhas]
        if len(nomes) != len(set(nomes)):
            raise ValueError("nomes de linha repetidos")
        self.linhas = linhas
        self.ancora = ancora
        self.sumir_apos = sumir_apos
        self._pontos: dict[tuple[int, str], tuple[float, float]] = {}
        self._lados: dict[tuple[int, str], int] = {}
        self._vistos: dict[tuple[int, str], float] = {}

    def observar(self, trilhas: list[Trilha], carimbo: float) -> list[Cruzamento]:
        eventos: list[Cruzamento] = []
        ativos: set[tuple[int, str]] = set()
        for trilha in trilhas:
            ponto = trilha.caixa.ancora(self.ancora)
            for linha in self.linhas:
                if trilha.classe not in linha.classes:
                    continue
                chave = (trilha.id, linha.nome)
                ativos.add(chave)
                lado_atual = _lado(ponto, linha)
                self._vistos[chave] = carimbo
                if lado_atual == 0:
                    continue
                anterior = self._pontos.get(chave)
                lado_antes = self._lados.get(chave, 0)
                if (
                    anterior is not None
                    and lado_antes != 0
                    and lado_atual != lado_antes
                    and _no_segmento(anterior, ponto, linha)
                ):
                    direcao = (
                        linha.sentido_positivo if lado_atual > 0 else linha.sentido_negativo
                    )
                    eventos.append(
                        Cruzamento(trilha.id, trilha.classe, linha.nome, direcao, carimbo)
                    )
                self._pontos[chave] = ponto
                self._lados[chave] = lado_atual
        for chave, quando in list(self._vistos.items()):
            if chave not in ativos and carimbo - quando > self.sumir_apos:
                self._pontos.pop(chave, None)
                self._lados.pop(chave, None)
                self._vistos.pop(chave, None)
        return eventos


def totais(cruzamentos: list[Cruzamento]) -> dict[tuple[str, str, str], int]:
    contagem: dict[tuple[str, str, str], int] = {}
    for evento in cruzamentos:
        chave = (evento.linha, evento.classe, evento.direcao)
        contagem[chave] = contagem.get(chave, 0) + 1
    return contagem


@dataclass(frozen=True)
class EntradaGabarito:
    linha: str
    classe: str
    direcao: str
    total: int


@dataclass(frozen=True)
class Comparacao:
    entrada: EntradaGabarito
    medido: int
    desvio: float
    passou: bool


def comparar(
    contagem: dict[tuple[str, str, str], int],
    gabarito: list[EntradaGabarito],
    tolerancia: float = 0.05,
) -> list[Comparacao]:
    if tolerancia < 0:
        raise ValueError("tolerância negativa")
    resultado: list[Comparacao] = []
    for entrada in gabarito:
        medido = contagem.get((entrada.linha, entrada.classe, entrada.direcao), 0)
        if entrada.total == 0:
            desvio = 0.0 if medido == 0 else math.inf
            ok = medido == 0
        else:
            desvio = abs(medido - entrada.total) / entrada.total
            ok = desvio <= tolerancia
        resultado.append(Comparacao(entrada, medido, desvio, ok))
    return resultado


def linhas_da_cena(dados: dict[str, object], largura: int, altura: int) -> tuple[list[Linha], str]:
    ancora = str(dados.get("ancora") or "centro")
    margem_padrao = float(dados.get("margem") or 8)
    bruto = dados.get("linhas") or []
    if not isinstance(bruto, list) or not bruto:
        raise ValueError("cena sem linha")
    linhas: list[Linha] = []
    for item in bruto:
        if not isinstance(item, dict):
            raise ValueError("linha da cena mal formada")
        ax, ay = item["a"]
        bx, by = item["b"]
        classes = item.get("classes") or ["pessoa"]
        linhas.append(
            Linha(
                nome=str(item["nome"]),
                a=(float(ax) * largura, float(ay) * altura),
                b=(float(bx) * largura, float(by) * altura),
                classes=frozenset(str(classe) for classe in classes),
                sentido_positivo=str(item.get("sentido_positivo") or "positivo"),
                sentido_negativo=str(item.get("sentido_negativo") or "negativo"),
                margem=float(item.get("margem") or margem_padrao),
            )
        )
    return linhas, ancora


def gabarito_da_cena(dados: dict[str, object]) -> list[EntradaGabarito]:
    bruto = dados.get("gabarito") or []
    if not isinstance(bruto, list):
        raise ValueError("gabarito mal formado")
    return [
        EntradaGabarito(
            linha=str(item["linha"]),
            classe=str(item["classe"]),
            direcao=str(item["direcao"]),
            total=int(item["total"]),
        )
        for item in bruto
    ]
