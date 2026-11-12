"""Quadro parado de cada vídeo, sem pessoas, para o chão do mapa.

Amostras espalhadas pelo arquivo. O quadro que menos muda em relação aos
vizinhos é a base. Cada pessoa detectada cede o lugar a uma amostra em
que aquela caixa estava livre; o que não acha doador é preenchido com o
chão ao redor. Cada cenário repete o mesmo caminho.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from vision.sources.ffmpeg import ErroDecodificacao, achar_binario, medir_arquivo, sondar

_LARGURA = 1280
_AMOSTRAS = 20


@dataclass(frozen=True)
class Placa:
    jpeg: bytes
    largura: int
    altura: int
    horizonte: float
    chao: dict | None = None


def montar(caminho: Path, detectar, *, amostras: int = _AMOSTRAS, largura_max: int = _LARGURA) -> Placa:
    return de_quadros(ler_amostras(caminho, amostras, largura_max), detectar)


def de_quadros(quadros: np.ndarray, detectar) -> Placa:
    indice = indice_menos_movido(quadros)
    altura, largura = quadros.shape[1:3]
    ocupado = np.zeros((quadros.shape[0], altura, largura), dtype=bool)
    marcas: list[tuple[str, float, float]] = []
    for i, quadro in enumerate(quadros):
        for bruto in detectar(quadro):
            classe, caixa = _caixa(bruto)
            if classe in {"semaforo", "banco", "hidrante", "placa_pare", "vaso_planta"}:
                u = ((caixa[0] + caixa[2]) / 2) / largura
                v = (caixa[3] if classe == "semaforo" else (caixa[1] + caixa[3]) / 2) / altura
                marcas.append((classe, min(1.0, max(0.0, u)), min(1.0, max(0.0, v))))
                continue
            if classe != "pessoa":
                continue
            limites = _limites(caixa, largura, altura)
            if limites is None:
                continue
            x1, y1, x2, y2 = limites
            ocupado[i, y1:y2, x1:x2] = True
        ocupado[i] = _dilatar(ocupado[i], 3)
    limpa = retirar_ocupados(quadros, indice, ocupado)
    horizonte = horizonte_de(limpa)
    from vision.painel.cruzamento import agrupar_objetos, ler

    agrupados = agrupar_objetos(marcas)
    return Placa(
        jpeg=_jpeg(limpa),
        largura=largura,
        altura=altura,
        horizonte=horizonte,
        chao=ler(
            limpa,
            horizonte,
            [(u, v) for classe, u, v in agrupados if classe == "semaforo"],
            [(classe, u, v) for classe, u, v in agrupados if classe != "semaforo"],
        ),
    )


def pessoas_de(detector, imagem: np.ndarray) -> list[tuple[float, float, float, float]]:
    return [item[1:] for item in caixas_de(detector, imagem) if item[0] == "pessoa"]


def caixas_de(detector, imagem: np.ndarray) -> list[tuple[str, float, float, float, float]]:
    import time

    from vision.quadro import Quadro

    altura, largura = imagem.shape[:2]
    quadro = Quadro(np.ascontiguousarray(imagem).tobytes(), largura, altura, time.perf_counter(), "modelo")
    caixas = []
    for item in detector.detectar(quadro):
        if item.classe not in {"pessoa", "semaforo", "banco", "hidrante", "placa_pare", "vaso_planta"}:
            continue
        if item.classe != "pessoa" and item.confianca < 0.4:
            continue
        caixa = item.caixa
        caixas.append((item.classe, float(caixa.x1), float(caixa.y1), float(caixa.x2), float(caixa.y2)))
    return caixas


def _caixa(bruto: tuple) -> tuple[str, tuple[float, float, float, float]]:
    if len(bruto) == 5 and isinstance(bruto[0], str):
        return bruto[0], tuple(float(valor) for valor in bruto[1:])
    return "pessoa", tuple(float(valor) for valor in bruto)


def ler_amostras(caminho: Path, quantidade: int, largura_max: int) -> np.ndarray:
    if quantidade < 3:
        raise ValueError("o modelo pede ao menos 3 quadros")
    ffmpeg = achar_binario("ffmpeg")
    ffprobe = achar_binario("ffprobe")
    if not ffmpeg or not ffprobe:
        raise ErroDecodificacao("ffmpeg não encontrado")
    if not caminho.is_file():
        raise ErroDecodificacao(f"arquivo não encontrado: {caminho}")
    largura, altura, _fps = sondar(caminho, ffprobe)
    duracao, _ = medir_arquivo(caminho, ffprobe)
    if duracao <= 0:
        raise ErroDecodificacao(f"{caminho.name} não tem duração")
    nova_l = largura if largura <= largura_max else largura_max
    nova_a = max(2, int(round(altura * nova_l / largura)) // 2 * 2)
    tempos = [duracao * (i + 0.5) / quantidade for i in range(quantidade)]
    quadros = [_quadro_em(ffmpeg, caminho, tempo, nova_l, nova_a) for tempo in tempos]
    validos = [quadro for quadro in quadros if quadro is not None]
    if len(validos) < 3:
        raise ErroDecodificacao(f"{caminho.name} não deu quadros suficientes para o modelo")
    return np.stack(validos)


def _quadro_em(ffmpeg: str, caminho: Path, tempo: float, largura: int, altura: int) -> np.ndarray | None:
    import subprocess

    processo = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{tempo:.3f}",
            "-i",
            str(caminho),
            "-frames:v",
            "1",
            "-vf",
            f"scale={largura}:{altura}",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ],
        check=False,
        capture_output=True,
    )
    quadro = largura * altura * 3
    if processo.returncode != 0 or len(processo.stdout) < quadro:
        return None
    return np.frombuffer(processo.stdout[:quadro], dtype=np.uint8).reshape(altura, largura, 3).copy()


def indice_menos_movido(quadros: np.ndarray) -> int:
    if quadros.ndim != 4 or quadros.shape[0] < 1:
        raise ValueError("amostra vazia")
    cinza = quadros.astype(np.float32).mean(axis=3)[:, ::4, ::4]
    n = cinza.shape[0]
    if n == 1:
        return 0
    notas = np.empty(n, dtype=np.float32)
    for i in range(n):
        partes = []
        if i > 0:
            partes.append(np.mean(np.abs(cinza[i] - cinza[i - 1])))
        if i + 1 < n:
            partes.append(np.mean(np.abs(cinza[i] - cinza[i + 1])))
        notas[i] = sum(partes) / len(partes)
    return int(np.argmin(notas))


def retirar_ocupados(quadros: np.ndarray, indice: int, ocupado: np.ndarray) -> np.ndarray:
    if not 0 <= indice < quadros.shape[0]:
        raise ValueError("quadro fora da amostra")
    if ocupado.shape[0] != quadros.shape[0] or ocupado.shape[1:] != quadros.shape[1:3]:
        raise ValueError("máscara fora do quadro")
    base = quadros[indice]
    saida = base.copy()
    falta = ocupado[indice].copy()
    n = quadros.shape[0]
    for distancia in range(1, n):
        for i in (indice - distancia, indice + distancia):
            if i < 0 or i >= n or not _parece_cena(quadros[i], base):
                continue
            livre = falta & ~ocupado[i]
            saida[livre] = quadros[i][livre]
            falta[livre] = False
        if not falta.any():
            break
    if falta.any():
        saida = _preencher(saida, falta)
    return saida


def horizonte_de(imagem: np.ndarray) -> float:
    cinza = imagem.astype(np.float32).mean(axis=2)
    altura, largura = cinza.shape
    if altura < 8 or largura < 8:
        return 0.42
    miolo = cinza[:, largura // 5 : max(largura // 5 + 1, 4 * largura // 5)]
    textura = miolo.std(axis=1)
    janela = max(2, altura // 28)
    melhor_i = int(altura * 0.42)
    melhor = -1e9
    inicio = max(janela, int(altura * 0.16))
    fim = min(altura - janela, int(altura * 0.62))
    for i in range(inicio, max(inicio + 1, fim)):
        acima = float(textura[i - janela : i].mean())
        abaixo = float(textura[i : i + janela].mean())
        nota = abaixo - acima
        if nota > melhor:
            melhor = nota
            melhor_i = i
    return max(0.2, min(0.62, melhor_i / altura))


def _limites(
    caixa: tuple[float, float, float, float], largura: int, altura: int
) -> tuple[int, int, int, int] | None:
    x1, y1, x2, y2 = caixa
    larg = max(1.0, x2 - x1)
    alt = max(1.0, y2 - y1)
    esquerda = int(max(0, x1 - 0.08 * larg))
    direita = int(min(largura, x2 + 0.08 * larg))
    topo = int(max(0, y1 - 0.05 * alt))
    base = int(min(altura, y2 + 0.14 * alt))
    if direita <= esquerda + 1 or base <= topo + 1:
        return None
    return esquerda, topo, direita, base


def _dilatar(mascara: np.ndarray, raio: int) -> np.ndarray:
    atual = mascara
    for _ in range(raio):
        saida = atual.copy()
        saida[1:] |= atual[:-1]
        saida[:-1] |= atual[1:]
        saida[:, 1:] |= atual[:, :-1]
        saida[:, :-1] |= atual[:, 1:]
        atual = saida
    return atual


def _parece_cena(quadro: np.ndarray, base: np.ndarray) -> bool:
    diferenca = np.abs(quadro[::8, ::8].astype(np.int16) - base[::8, ::8].astype(np.int16))
    return float(diferenca.mean()) < 48


def _preencher(imagem: np.ndarray, mascara: np.ndarray) -> np.ndarray:
    saida = imagem.astype(np.float32)
    peso = (~mascara).astype(np.float32)
    cor = saida * peso[..., None]
    altura, largura = peso.shape
    for raio in (2, 4, 8, 16, 32, 64, 96):
        media, soma = _media_caixa(cor, peso, raio)
        falta = (peso < 0.5) & (soma >= 1)
        if not falta.any():
            break
        saida[falta] = media[falta]
        peso[falta] = 1
        cor = saida * peso[..., None]
    return np.clip(np.rint(saida), 0, 255).astype(np.uint8)


def _media_caixa(cor: np.ndarray, peso: np.ndarray, raio: int) -> tuple[np.ndarray, np.ndarray]:
    def integral(valores: np.ndarray) -> np.ndarray:
        eixos = ((1, 0), (1, 0)) + ((0, 0),) * (valores.ndim - 2)
        acumulado = np.pad(valores, eixos)
        return acumulado.cumsum(0).cumsum(1)

    ic = integral(cor)
    ip = integral(peso)
    altura, largura = peso.shape
    y0 = np.clip(np.arange(altura) - raio, 0, altura)
    y1 = np.clip(np.arange(altura) + raio + 1, 0, altura)
    x0 = np.clip(np.arange(largura) - raio, 0, largura)
    x1 = np.clip(np.arange(largura) + raio + 1, 0, largura)
    yy1, yy0 = y1[:, None], y0[:, None]
    xx1, xx0 = x1[None, :], x0[None, :]
    soma = ip[yy1, xx1] - ip[yy0, xx1] - ip[yy1, xx0] + ip[yy0, xx0]
    total = ic[yy1, xx1] - ic[yy0, xx1] - ic[yy1, xx0] + ic[yy0, xx0]
    return total / np.maximum(soma, 1)[..., None], soma


def _jpeg(imagem: np.ndarray) -> bytes:
    import io

    from PIL import Image

    foto = Image.fromarray(np.ascontiguousarray(imagem), "RGB")
    buffer = io.BytesIO()
    foto.save(buffer, format="JPEG", quality=90, optimize=False)
    return buffer.getvalue()
