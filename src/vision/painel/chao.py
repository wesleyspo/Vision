"""Projeção das duas câmeras no mesmo calçadão.

A ida olha num sentido e a volta no contrário, nas duas pontas de um
trecho curto. O que desce na imagem está perto da própria câmera; o que
sobe chega na câmera da outra ponta. Isso junta os quadros pelo sentido
do passo. Não é a mesma pessoa nas duas imagens.
"""

from dataclasses import dataclass

from vision.detection.tipos import categoria_de, rotulo_de
from vision.tracking.trilha import Trilha

FORMATO = "calcadao"
COMPRIMENTO_M = 18.0
LARGURA_M = 16.0
RECUO_M = 1.2
ALCANCE_M = COMPRIMENTO_M - 2 * RECUO_M
MAR_A = -LARGURA_M / 2
MAR_B = MAR_A + 3.1
PASSEIO_A = MAR_B
PASSEIO_B = -0.6
RUA_A = -0.35
RUA_B = 4.5
PALMEIRA_A = 4.75
PALMEIRA_B = LARGURA_M / 2
PASSEIO_M = PASSEIO_B - PASSEIO_A
_ALTURA = {"pessoa": 1.7, "veiculo": 1.45, "animal": 0.55}
_RAIO = {"pessoa": 0.28, "veiculo": 0.85, "animal": 0.22, "objeto": 0.3}
_NA_RUA = frozenset({"carro", "moto", "onibus", "caminhao", "trem"})


@dataclass(frozen=True)
class Pino:
    camera: str
    papel: str
    id: int
    classe: str
    categoria: str
    rotulo: str
    confianca: float
    x: float
    z: float
    altura: float
    raio: float
    sentido: str
    u: float = -1.0
    v: float = -1.0


def dados_chao() -> dict[str, float | str]:
    return {
        "formato": FORMATO,
        "comprimento_m": COMPRIMENTO_M,
        "largura_m": LARGURA_M,
        "passeio_m": PASSEIO_M,
        "recuo_m": RECUO_M,
        "mar_a": MAR_A,
        "mar_b": MAR_B,
        "passeio_a": PASSEIO_A,
        "passeio_b": PASSEIO_B,
        "rua_a": RUA_A,
        "rua_b": RUA_B,
        "palmeira_a": PALMEIRA_A,
        "palmeira_b": PALMEIRA_B,
    }


def pinos_de(
    trilhas: list[Trilha],
    largura: int,
    altura: int,
    camera: str,
    papel: str,
) -> list[Pino]:
    if papel not in {"ida", "volta"}:
        raise ValueError("papel da câmera é ida ou volta")
    if largura <= 0 or altura <= 0:
        raise ValueError("quadro sem tamanho")
    return [_pino(trilha, largura, altura, camera, papel) for trilha in trilhas]


def resumo_de(pinos: list[Pino] | tuple[Pino, ...]) -> dict[str, int]:
    return {
        "ida": sum(1 for pino in pinos if pino.classe == "pessoa" and pino.sentido == "ida"),
        "volta": sum(1 for pino in pinos if pino.classe == "pessoa" and pino.sentido == "volta"),
    }


def texto_juncao(pinos: list[Pino] | tuple[Pino, ...]) -> str:
    resumo = resumo_de(pinos)
    return (
        f"{_pessoas(resumo['ida'])} no sentido ida · {_pessoas(resumo['volta'])} no sentido volta. "
        "Mesmo calçadão, câmeras a 18 m, uma de cada ponta. "
        "A rua corre ao lado do passeio. "
        "Junção pelo sentido e pelo relógio. Não identifica a pessoa."
    )


def _pessoas(total: int) -> str:
    if total == 1:
        return "1 pessoa"
    return f"{total} pessoas"


_LARGURA_ANTIGA = 9.0


def encaixar_x(x: float, classe: str) -> float:
    """Traz um ponto antigo, medido no passeio inteiro, para a faixa da classe.

    Ponto que já está na faixa fica onde está. A leitura nova grava direto
    na faixa; a antiga usava nove metros centrados no meio do chão.
    """
    inicio, fim = _banda(classe)
    if inicio <= x <= fim:
        return x
    t = min(1.0, max(0.0, (x + _LARGURA_ANTIGA / 2) / _LARGURA_ANTIGA))
    return inicio + t * (fim - inicio)


def _banda(classe: str) -> tuple[float, float]:
    if classe in _NA_RUA:
        return RUA_A + 0.4, RUA_B - 0.4
    if classe == "barco":
        return MAR_A + 0.8, MAR_B - 0.35
    return PASSEIO_A + 0.35, PASSEIO_B - 0.2


def _x_na_faixa(u: float, classe: str) -> float:
    inicio, fim = _banda(classe)
    return inicio + u * (fim - inicio)


def _pino(trilha: Trilha, largura: int, altura: int, camera: str, papel: str) -> Pino:
    caixa = trilha.caixa
    u_imagem = min(1.0, max(0.0, ((caixa.x1 + caixa.x2) / 2) / largura))
    v_imagem = min(1.0, max(0.0, caixa.y2 / altura))
    u = u_imagem if papel == "ida" else 1.0 - u_imagem
    fundo = (1.0 - v_imagem) * ALCANCE_M
    if papel == "ida":
        z = RECUO_M + fundo
    else:
        z = COMPRIMENTO_M - RECUO_M - fundo
    x = _x_na_faixa(u, trilha.classe)
    return Pino(
        camera=camera,
        papel=papel,
        id=trilha.id,
        classe=trilha.classe,
        categoria=_categoria(trilha.classe),
        rotulo=rotulo_de(trilha.classe),
        confianca=trilha.confianca,
        x=x,
        z=z,
        altura=_ALTURA.get(_categoria(trilha.classe), 1.0),
        raio=_RAIO.get(_categoria(trilha.classe), _RAIO["objeto"]),
        sentido=_sentido(trilha.trajetoria, papel),
        u=u_imagem,
        v=v_imagem,
    )


def _categoria(classe: str) -> str:
    return categoria_de(classe)


def _sentido(trajetoria: tuple[tuple[float, float], ...], papel: str) -> str:
    if len(trajetoria) < 2:
        return "parado"
    delta = trajetoria[-1][1] - trajetoria[0][1]
    if abs(delta) < 6:
        return "parado"
    afastando = delta < 0
    if papel == "ida":
        return "ida" if afastando else "volta"
    return "volta" if afastando else "ida"
