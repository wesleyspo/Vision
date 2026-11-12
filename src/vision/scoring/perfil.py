"""Hipótese de possível cliente a partir dos sinais já gravados no evento.

Trocar o YAML recalcula a nota. O vídeo não é lido de novo.
"""

from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from vision.config import carregar
from vision.storage.registro import Registro


@dataclass(frozen=True)
class FaixaHorario:
    inicio: time
    fim: time
    peso: float


@dataclass(frozen=True)
class Perfil:
    nome: str
    rotulo: str
    limiar_lento: float
    limiar_parada: float
    fluxo_cheio: int
    nota_minima: float
    horarios: tuple[FaixaHorario, ...]
    pesos: dict[str, float]

    def __post_init__(self) -> None:
        if not self.nome:
            raise ValueError("perfil sem nome")
        if "hipótese" not in self.rotulo.lower() and "hipotese" not in self.rotulo.lower():
            raise ValueError("o rótulo do perfil precisa dizer que é hipótese")
        if self.fluxo_cheio < 1 or self.limiar_lento < 0 or not 0 <= self.nota_minima <= 1:
            raise ValueError("perfil inválido")
        if not self.pesos or any(peso < 0 for peso in self.pesos.values()):
            raise ValueError("pesos do perfil inválidos")
        if abs(sum(self.pesos.values())) <= 0:
            raise ValueError("pesos do perfil somam zero")


def _hora(texto: str) -> time:
    hora, minuto = texto.split(":", 1)
    return time(int(hora), int(minuto))


def carregar_perfil(caminho: Path) -> Perfil:
    dados = carregar(caminho)
    faixas = dados.get("horarios") or []
    if not isinstance(faixas, list):
        raise ValueError("horários do perfil mal formados")
    pesos = dados.get("pesos") or {}
    if not isinstance(pesos, dict):
        raise ValueError("pesos do perfil mal formados")
    return Perfil(
        nome=str(dados.get("nome") or caminho.stem),
        rotulo=str(dados.get("rotulo") or "Hipótese."),
        limiar_lento=float(dados.get("limiar_lento") or 0.6),
        limiar_parada=float(dados.get("limiar_parada") or 0.15),
        fluxo_cheio=int(dados.get("fluxo_cheio") or 8),
        nota_minima=float(dados.get("nota_minima") or 0.55),
        horarios=tuple(
            FaixaHorario(_hora(str(item["inicio"])), _hora(str(item["fim"])), float(item.get("peso") or 1))
            for item in faixas
        ),
        pesos={str(chave): float(valor) for chave, valor in pesos.items()},
    )


def _no_horario(momento: time, faixas: tuple[FaixaHorario, ...]) -> float:
    peso = 0.0
    for faixa in faixas:
        if faixa.inicio <= momento < faixa.fim:
            peso = max(peso, faixa.peso)
    return 1.0 if peso > 0 else 0.0


def nota_de(
    *,
    classe: str,
    velocidade_relativa: float | None,
    parou_na_zona: int | None,
    hora_local: time,
    fluxo: int,
    perfil: Perfil,
) -> float:
    sinais = {
        "pedestre": 1.0 if classe == "pessoa" else 0.0,
        "passo_lento": 1.0 if velocidade_relativa is not None and velocidade_relativa <= perfil.limiar_lento else 0.0,
        "horario": _no_horario(hora_local, perfil.horarios),
        "parada": 1.0 if parou_na_zona else 0.0,
        "fluxo": min(1.0, fluxo / perfil.fluxo_cheio),
    }
    total = sum(perfil.pesos.values())
    valor = sum(sinais.get(chave, 0.0) * peso for chave, peso in perfil.pesos.items()) / total
    return round(max(0.0, min(1.0, valor)), 4)


def aplicar(registro: Registro, perfil: Perfil, fuso: ZoneInfo, camera: str) -> int:
    """Recalcula a nota de cada evento desta câmera. Não lê vídeo."""
    eventos = registro.eventos_para_nota(camera)
    fluxo: dict[str, int] = {}
    horas: list[tuple[int, str, str, float | None, int | None, time, str]] = []
    for identificador, inicio, classe, velocidade, parou in eventos:
        momento = datetime.fromisoformat(inicio).astimezone(fuso)
        chave = momento.strftime("%Y-%m-%d %H")
        fluxo[chave] = fluxo.get(chave, 0) + 1
        horas.append((identificador, inicio, classe, velocidade, parou, momento.time(), chave))
    notas = tuple(
        (
            identificador,
            perfil.nome,
            nota_de(
                classe=classe,
                velocidade_relativa=velocidade,
                parou_na_zona=parou,
                hora_local=hora,
                fluxo=fluxo[chave],
                perfil=perfil,
            ),
        )
        for identificador, _, classe, velocidade, parou, hora, chave in horas
    )
    registro.gravar_notas(notas)
    return len(notas)
