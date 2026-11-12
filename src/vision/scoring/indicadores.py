"""Contagens do dia a partir do SQLite. Sem eixo de sexo ou idade."""

from datetime import datetime
from zoneinfo import ZoneInfo

AVISO = "A nota é uma hipótese de possível cliente. Não é uma venda."


def montar(
    linhas: tuple[tuple, ...],
    fuso: ZoneInfo,
    nota_minima: float,
) -> dict[str, object]:
    horas = [0] * 24
    direcoes: dict[str, int] = {}
    sozinho = 0
    grupo = 0
    hipotese = 0
    abaixo = 0
    eventos: list[dict[str, str]] = []
    for linha in linhas:
        inicio, direcao, tamanho, nota = linha[0], linha[1], linha[2], linha[3]
        classe = linha[4] if len(linha) > 4 else ""
        nome_linha = linha[5] if len(linha) > 5 else ""
        foto = linha[6] if len(linha) > 6 and linha[6] else ""
        camera = linha[7] if len(linha) > 7 else ""
        momento = datetime.fromisoformat(inicio).astimezone(fuso)
        horas[momento.hour] += 1
        direcoes[direcao] = direcoes.get(direcao, 0) + 1
        if tamanho is not None and tamanho > 1:
            grupo += 1
            companhia = f"grupo de {int(tamanho)}"
        else:
            sozinho += 1
            companhia = "sozinho"
        if nota is not None and nota >= nota_minima:
            hipotese += 1
        else:
            abaixo += 1
        eventos.append(
            {
                "inicio": inicio,
                "hora": momento.strftime("%H:%M:%S"),
                "hora_cheia": f"{momento.hour:02d}",
                "camera": camera,
                "classe": classe,
                "direcao": direcao,
                "linha": nome_linha,
                "foto": foto,
                "companhia": companhia,
                "hipotese": "" if nota is None else f"{float(nota):.2f}",
            }
        )
    return {
        "fuso": str(fuso),
        "aviso": AVISO,
        "horas": [{"hora": f"{hora:02d}", "total": total} for hora, total in enumerate(horas)],
        "direcoes": [{"rotulo": nome, "total": total} for nome, total in sorted(direcoes.items())],
        "companhia": [
            {"rotulo": "sozinho", "total": sozinho},
            {"rotulo": "em grupo", "total": grupo},
        ],
        "potencial": [
            {"rotulo": "hipótese de cliente", "total": hipotese},
            {"rotulo": "sem essa hipótese", "total": abaixo},
        ],
        "eventos": eventos,
    }


def vazio() -> dict[str, object]:
    return {
        "fuso": "",
        "aviso": AVISO,
        "horas": [],
        "direcoes": [],
        "companhia": [],
        "potencial": [],
        "eventos": [],
    }
