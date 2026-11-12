"""Quadro que o navegador pode ver: JPEG borrado e caixas no mesmo carimbo."""

import base64
import json
import time
from dataclasses import dataclass, replace

from vision.detection.tipos import categoria_de, rotulo_de
from vision.painel.acumulado import Elemento
from vision.painel.chao import Pino, dados_chao, resumo_de, texto_juncao
from vision.painel.codificar import codificar
from vision.tracking.trilha import Trilha
from vision.zones.linha import Linha


@dataclass(frozen=True)
class CaixaVista:
    id: int
    classe: str
    categoria: str
    rotulo: str
    confianca: float
    x1: float
    y1: float
    x2: float
    y2: float
    trajetoria: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class CameraVista:
    nome: str
    papel: str
    jpeg: bytes
    largura: int
    altura: int
    caixas: tuple[CaixaVista, ...] = ()
    linhas: tuple[tuple[str, float, float, float, float], ...] = ()
    posicao: float = 0.0


@dataclass(frozen=True)
class Vista:
    jpeg: bytes
    largura: int
    altura: int
    carimbo: float
    camera: str
    caixas: tuple[CaixaVista, ...]
    linhas: tuple[tuple[str, float, float, float, float], ...]
    contagens: tuple[tuple[str, int], ...]
    eventos: tuple[tuple[str, ...], ...]
    fps: float
    parede_captura_ms: int
    gravando: bool = False
    gravacao: str = "desligada"
    papel: str = "ida"
    pinos: tuple[Pino, ...] = ()
    juncao: str = ""
    cameras: tuple[CameraVista, ...] = ()
    posicao: float = 0.0
    acumulado: tuple[Elemento, ...] = ()
    pessoas: tuple[int, int, int] = (0, 0, 0)
    via: tuple[tuple[float, float], ...] = ()


def montar(
    imagem: bytes,
    largura: int,
    altura: int,
    carimbo: float,
    camera: str,
    trilhas: list[Trilha],
    linhas: list[Linha],
    contagens: tuple[tuple[str, int], ...],
    eventos: tuple[tuple[str, ...], ...],
    fps: float,
    *,
    largura_max: int,
    gravando: bool = False,
    gravacao: str = "desligada",
    posicao: float = 0.0,
    acumulado: tuple[Elemento, ...] = (),
) -> Vista:
    jpeg, largura_jpeg, altura_jpeg, escala = codificar(
        imagem, largura, altura, largura_max=largura_max
    )
    caixas = tuple(_caixa(trilha, escala) for trilha in trilhas)
    linhas_vista = tuple(
        (linha.nome, linha.a[0] * escala, linha.a[1] * escala, linha.b[0] * escala, linha.b[1] * escala)
        for linha in linhas
    )
    parede = int((time.time() - (time.perf_counter() - carimbo)) * 1000)
    return Vista(
        jpeg=jpeg,
        largura=largura_jpeg,
        altura=altura_jpeg,
        carimbo=carimbo,
        camera=camera,
        caixas=caixas,
        linhas=linhas_vista,
        contagens=contagens,
        eventos=eventos,
        fps=fps,
        parede_captura_ms=parede,
        gravando=gravando,
        gravacao=gravacao,
        posicao=posicao,
        acumulado=acumulado,
    )


def mensagem(vista: Vista) -> str:
    carga = {
        "tipo": "quadro",
        "carimbo": round(vista.carimbo, 3),
        "parede_captura_ms": vista.parede_captura_ms,
        "camera": vista.camera,
        "largura": vista.largura,
        "altura": vista.altura,
        "fps": round(vista.fps, 2),
        "posicao": round(vista.posicao, 3),
        "gravando": vista.gravando,
        "gravacao": vista.gravacao,
        "acumulado": [_elemento(item) for item in vista.acumulado],
        "jpeg": base64.b64encode(vista.jpeg).decode("ascii"),
        "caixas": _caixas(vista.caixas),
        "linhas": _linhas(vista.linhas),
        "contagens": [{"rotulo": rotulo, "total": total} for rotulo, total in vista.contagens],
        "pessoas": {
            "entrada": vista.pessoas[0],
            "saida": vista.pessoas[1],
            "total": vista.pessoas[2],
        },
        "eventos": [_evento(item) for item in vista.eventos],
        "mapa": {
            **dados_chao(),
            "juncao": vista.juncao,
            "resumo": resumo_de(vista.pinos),
            "objetos": [_pino(pino) for pino in vista.pinos],
            "via": [{"z": round(z, 2), "x": round(x, 2)} for z, x in vista.via],
        },
        "cameras": [
            {
                "nome": camera.nome,
                "papel": camera.papel,
                "largura": camera.largura,
                "altura": camera.altura,
                "jpeg": base64.b64encode(camera.jpeg).decode("ascii"),
                "caixas": _caixas(camera.caixas),
                "linhas": _linhas(camera.linhas),
                "posicao": round(camera.posicao, 3),
            }
            for camera in vista.cameras
        ],
    }
    return json.dumps(carga, separators=(",", ":"), ensure_ascii=False)


def com_mapa(vista: Vista, pinos: list[Pino], papel: str) -> Vista:
    return replace(vista, papel=papel, pinos=tuple(pinos), juncao=texto_juncao(pinos))


def combinar(vistas: list[Vista]) -> Vista:
    if not vistas:
        raise ValueError("junção sem câmera")
    base = vistas[0]
    pinos = tuple(pino for vista in vistas for pino in vista.pinos)
    eventos: list[tuple[str, ...]] = []
    contagens: list[tuple[str, int]] = []
    for vista in vistas:
        eventos.extend(vista.eventos)
        contagens.extend(vista.contagens)
    gravando = all(vista.gravando for vista in vistas)
    return replace(
        base,
        camera=" + ".join(vista.camera for vista in vistas),
        pinos=pinos,
        juncao=texto_juncao(pinos),
        cameras=tuple(
            CameraVista(
                vista.camera,
                vista.papel,
                vista.jpeg,
                vista.largura,
                vista.altura,
                vista.caixas,
                vista.linhas,
                vista.posicao,
            )
            for vista in vistas
        ),
        acumulado=tuple(item for vista in vistas for item in vista.acumulado),
        eventos=tuple(eventos[:8]),
        contagens=tuple(contagens),
        gravando=gravando,
        gravacao="ligada" if gravando else "desligada",
        fps=min(vista.fps for vista in vistas),
    )


def _caixas(caixas: tuple[CaixaVista, ...]) -> list[dict[str, object]]:
    return [
        {
            "id": caixa.id,
            "classe": caixa.classe,
            "categoria": caixa.categoria,
            "rotulo": caixa.rotulo,
            "confianca": round(caixa.confianca, 3),
            "x1": round(caixa.x1, 1),
            "y1": round(caixa.y1, 1),
            "x2": round(caixa.x2, 1),
            "y2": round(caixa.y2, 1),
            "trajetoria": [[round(x, 1), round(y, 1)] for x, y in caixa.trajetoria[-16:]],
        }
        for caixa in caixas
    ]


def _linhas(linhas: tuple[tuple[str, float, float, float, float], ...]) -> list[dict[str, object]]:
    return [
        {"nome": nome, "x1": round(x1, 1), "y1": round(y1, 1), "x2": round(x2, 1), "y2": round(y2, 1)}
        for nome, x1, y1, x2, y2 in linhas
    ]


def _pino(pino: Pino) -> dict[str, object]:
    return {
        "camera": pino.camera,
        "papel": pino.papel,
        "id": pino.id,
        "classe": pino.classe,
        "categoria": pino.categoria,
        "rotulo": pino.rotulo,
        "confianca": round(pino.confianca, 3),
        "x": round(pino.x, 2),
        "z": round(pino.z, 2),
        "u": round(pino.u, 4),
        "v": round(pino.v, 4),
        "altura": pino.altura,
        "raio": pino.raio,
        "sentido": pino.sentido,
    }


def _elemento(item: Elemento) -> dict[str, object]:
    return {
        "papel": item.papel,
        "camera": item.camera,
        "id": item.id,
        "classe": item.classe,
        "categoria": item.categoria,
        "rotulo": item.rotulo,
        "tipo": item.tipo,
        "confianca": round(item.confianca, 3),
        "x": round(item.x, 2),
        "z": round(item.z, 2),
        "sentido": item.sentido,
        "ida": item.ida,
        "volta": item.volta,
        "tempo_s": round(item.tempo_s, 1),
        "companhia": item.companhia,
        "velocidade_m_s": None if item.velocidade_m_s is None else round(item.velocidade_m_s, 2),
        "parada": item.parada,
        "passagens": [{"sentido": sentido, "posicao": round(posicao, 2)} for sentido, posicao in item.passagens],
    }


def _evento(item: tuple[str, ...]) -> dict[str, str]:
    hora, classe, direcao, linha, sexo, faixa = item[:6]
    foto = item[6] if len(item) > 6 else ""
    nota = item[7] if len(item) > 7 else ""
    tamanho = item[8] if len(item) > 8 else ""
    if not tamanho or tamanho in {"0", "1"}:
        companhia = "sozinho"
    else:
        companhia = f"grupo de {tamanho}"
    return {
        "hora": hora,
        "classe": classe,
        "direcao": direcao,
        "linha": linha,
        "sexo": sexo,
        "faixa_etaria": faixa,
        "foto": foto,
        "hipotese": nota,
        "companhia": companhia,
    }


def _caixa(trilha: Trilha, escala: float) -> CaixaVista:
    caixa = trilha.caixa
    return CaixaVista(
        id=trilha.id,
        classe=trilha.classe,
        categoria=categoria_de(trilha.classe),
        rotulo=rotulo_de(trilha.classe),
        confianca=trilha.confianca,
        x1=caixa.x1 * escala,
        y1=caixa.y1 * escala,
        x2=caixa.x2 * escala,
        y2=caixa.y2 * escala,
        trajetoria=tuple((x * escala, y * escala) for x, y in trilha.trajetoria[-16:]),
    )
