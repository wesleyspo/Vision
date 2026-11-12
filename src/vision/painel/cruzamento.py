"""Ruas, faixas e faróis lidos do quadro parado.

O chão vira uma planta em metros, no mesmo eixo do mapa. Uma rua que
cruza outra entra inteira. A faixa de pedestres só aparece quando o
pavimento alterna claro e escuro. O farol vem da detecção, não do desenho.
Sem asfalto distinto, o passeio largo vira a rua da cena.
"""

from __future__ import annotations

import numpy as np

from vision.painel.chao import ALCANCE_M, COMPRIMENTO_M, LARGURA_M, RECUO_M

_NX = 48
_NZ = 36
_PERTO = 0.98
_ENCOLHE = 0.7


def ler(
    imagem: np.ndarray,
    horizonte: float,
    farois: list[tuple[float, float]] | None = None,
    objetos: list[tuple[str, float, float]] | None = None,
) -> dict[str, list]:
    if imagem.ndim != 3 or imagem.shape[2] != 3:
        raise ValueError("o cruzamento lê uma imagem RGB")
    if _e_planta(imagem):
        return _ler_planta(imagem, farois or [], objetos or [])
    horizonte = float(min(0.7, max(0.15, horizonte)))
    rua, calcada, verde, agua, brilho = _grade(imagem, horizonte)
    ruas, calcadas, verdes, aguas, eixos = _superficies(rua, calcada, verde, agua)
    travessias = _faixas(brilho, ruas)
    postes = [_poste(u, v, horizonte, ruas) for u, v in (farois or [])]
    return {
        "ruas": [_poligono(item) for item in ruas],
        "calcadas": [_poligono(item) for item in calcadas],
        "verdes": [_poligono(item) for item in verdes],
        "aguas": [_poligono(item) for item in aguas],
        "travessias": [_faixa(item) for item in travessias],
        "farois": postes,
        "eixos": [_eixo(item) for item in eixos],
        "postes": [],
        "arvores": [],
        "bancos": [],
        "marcas": [],
        "vista": "rua",
        "bracos": len(eixos) or 1,
    }


def agrupar_objetos(pontos: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    grupos: list[list[float | str]] = []
    for classe, u, v in pontos:
        for grupo in grupos:
            if grupo[0] == classe and abs(u - float(grupo[1])) < 0.04 and abs(v - float(grupo[2])) < 0.05:
                vezes = int(grupo[3])
                grupo[1] = (float(grupo[1]) * vezes + u) / (vezes + 1)
                grupo[2] = (float(grupo[2]) * vezes + v) / (vezes + 1)
                grupo[3] = vezes + 1
                break
        else:
            grupos.append([classe, u, v, 1])
    return [(str(grupo[0]), float(grupo[1]), float(grupo[2])) for grupo in grupos if int(grupo[3]) >= 2]


def agrupar_farois(pontos: list[tuple[float, float]]) -> list[tuple[float, float]]:
    grupos: list[list[float]] = []
    for u, v in pontos:
        for grupo in grupos:
            if abs(u - grupo[0]) < 0.05 and abs(v - grupo[1]) < 0.08:
                n = grupo[2]
                grupo[0] = (grupo[0] * n + u) / (n + 1)
                grupo[1] = (grupo[1] * n + v) / (n + 1)
                grupo[2] = n + 1
                break
        else:
            grupos.append([u, v, 1.0])
    return [(grupo[0], grupo[1]) for grupo in grupos if grupo[2] >= 2]


def _grade(
    imagem: np.ndarray, horizonte: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    altura, largura = imagem.shape[:2]
    xs = np.linspace(-LARGURA_M / 2 + 0.25, LARGURA_M / 2 - 0.25, _NX)
    zs = np.linspace(RECUO_M + 0.3, RECUO_M + ALCANCE_M * 0.86, _NZ)
    rua = np.zeros((_NZ, _NX), dtype=bool)
    calcada = np.zeros_like(rua)
    verde = np.zeros_like(rua)
    agua = np.zeros_like(rua)
    brilho = np.zeros((_NZ, _NX), dtype=np.float32)
    for iz, z in enumerate(zs):
        for ix, x in enumerate(xs):
            u, v = _mundo_imagem(float(x), float(z), horizonte)
            if not 0.02 <= u <= 0.98 or not horizonte < v <= 0.995:
                continue
            pixel = imagem[min(altura - 1, int(v * altura)), min(largura - 1, int(u * largura))]
            classe, valor = _classe(pixel)
            brilho[iz, ix] = valor
            if classe == "rua":
                rua[iz, ix] = True
            elif classe == "calcada":
                calcada[iz, ix] = True
            elif classe == "verde":
                verde[iz, ix] = True
            elif classe == "agua":
                agua[iz, ix] = True
    return rua, calcada, verde, agua, brilho


def _classe(pixel: np.ndarray) -> tuple[str, float]:
    r, g, b = (int(pixel[0]), int(pixel[1]), int(pixel[2]))
    maior = max(r, g, b)
    menor = min(r, g, b)
    saturacao = 0.0 if maior == 0 else (maior - menor) / maior
    if g > r + 12 and g > b + 8 and saturacao > 0.18 and g > 40:
        return "verde", float(maior)
    if b > r + 18 and b > g + 8 and saturacao > 0.2 and b > 70:
        return "agua", float(maior)
    if saturacao < 0.22 and 28 <= maior <= 115:
        return "rua", float(maior)
    if saturacao < 0.38 and maior >= 105:
        return "calcada", float(maior)
    return "outro", float(maior)


def _superficies(
    rua: np.ndarray, calcada: np.ndarray, verde: np.ndarray, agua: np.ndarray
) -> tuple[list, list, list, list, list]:
    piso = rua | calcada
    if int(rua.sum()) < max(12, int(0.08 * piso.sum() if piso.any() else 0)):
        return _passeio(piso, verde, agua)
    longas = _blocos(rua.mean(axis=0) >= 0.42, 2)
    largas = _blocos(rua.mean(axis=1) >= 0.42, 2)
    ruas: list[tuple[float, float, float, float]] = []
    eixos: list[tuple[str, float, float, float]] = []
    for i0, i1 in longas:
        x0, x1 = _borda_x(i0), _borda_x(i1 + 1)
        z0, z1 = _borda_z(0), _borda_z(_NZ)
        ruas.append((x0, x1, z0, z1))
        eixos.append(("z", (x0 + x1) / 2, z0, z1))
    for i0, i1 in largas:
        z0, z1 = _borda_z(i0), _borda_z(i1 + 1)
        x0, x1 = _borda_x(0), _borda_x(_NX)
        ruas.append((x0, x1, z0, z1))
        eixos.append(("x", (z0 + z1) / 2, x0, x1))
    if not ruas:
        return _passeio(piso, verde, agua)
    ocupada = np.zeros_like(rua)
    for x0, x1, z0, z1 in ruas:
        ocupada[_dentro(x0, x1, z0, z1)] = True
    return ruas, _retangulos(calcada & ~ocupada), _bandas(verde), _bandas(agua), eixos


def _passeio(
    piso: np.ndarray, verde: np.ndarray, agua: np.ndarray
) -> tuple[list, list, list, list, list]:
    colunas = np.where(piso.mean(axis=0) >= 0.35)[0]
    if colunas.size < 4:
        x0, x1 = -2.4, 2.6
    else:
        x0, x1 = _borda_x(int(colunas[0])), _borda_x(int(colunas[-1]) + 1)
    z0, z1 = RECUO_M, COMPRIMENTO_M - RECUO_M
    miolo = round(x0 + 0.22 * (x1 - x0), 2)
    meio = round(x0 + 0.72 * (x1 - x0), 2)
    ruas = [(miolo, meio, z0, z1)]
    calcadas = [(x0, miolo, z0, z1), (meio, x1, z0, z1)]
    return ruas, calcadas, _bandas(verde), _bandas(agua), [("z", (miolo + meio) / 2, z0, z1)]


def _faixas(brilho: np.ndarray, ruas: list[tuple[float, float, float, float]]) -> list[tuple]:
    achados = []
    for x0, x1, z0, z1 in ruas:
        ix0, ix1, iz0, iz1 = _indices(x0, x1, z0, z1)
        if ix1 - ix0 < 6 or iz1 - iz0 < 3:
            continue
        alonga_z = (z1 - z0) >= (x1 - x0)
        if alonga_z:
            for iz in range(iz0, iz1):
                if _zebrada(brilho[iz, ix0:ix1]):
                    achados.append((x0, x1, _borda_z(iz), _borda_z(iz + 1), "z"))
        else:
            for ix in range(ix0, ix1):
                if _zebrada(brilho[iz0:iz1, ix]):
                    achados.append((_borda_x(ix), _borda_x(ix + 1), z0, z1, "x"))
    return _unir_faixas(achados)


def _zebrada(valores: np.ndarray) -> bool:
    faixa = valores[valores > 0]
    if faixa.size < 8:
        return False
    indices = np.flatnonzero(faixa >= 200)
    if indices.size < 4:
        return False
    runs = []
    inicio = int(indices[0])
    fim = inicio
    for indice in indices[1:]:
        atual = int(indice)
        if atual == fim + 1:
            fim = atual
            continue
        runs.append((inicio, fim))
        inicio = fim = atual
    runs.append((inicio, fim))
    if len(runs) < 4 or runs[-1][1] - runs[0][0] < 0.55 * faixa.size:
        return False
    buracos = 0
    for (_, fim_a), (inicio_b, _) in zip(runs, runs[1:]):
        intervalo = faixa[fim_a + 1 : inicio_b]
        if intervalo.size and float(intervalo.min()) <= 130:
            buracos += 1
    if buracos < 3:
        return False
    passos = np.diff(np.array([item[0] for item in runs], dtype=np.float32))
    return float(passos.std()) <= 0.55 * float(passos.mean())


def _bandas(mascara: np.ndarray) -> list[tuple[float, float, float, float]]:
    saida = []
    for x0, x1, z0, z1 in _retangulos(mascara):
        largura = x1 - x0
        comprimento = z1 - z0
        longa = comprimento >= 6 and largura >= 1.2
        larga = largura >= 6 and comprimento >= 1.2
        if longa or larga:
            saida.append((x0, x1, z0, z1))
    return saida


def _unir_faixas(faixas: list[tuple]) -> list[tuple]:
    if not faixas:
        return []
    grupos: list[list[tuple]] = []
    for faixa in faixas:
        for grupo in grupos:
            base = grupo[0]
            if faixa[4] == base[4] and abs(faixa[2] - base[3]) < 1.2 and abs(faixa[0] - base[0]) < 0.4:
                grupo.append(faixa)
                break
            if faixa[4] == base[4] and abs(faixa[0] - base[1]) < 1.2 and abs(faixa[2] - base[2]) < 0.4:
                grupo.append(faixa)
                break
        else:
            grupos.append([faixa])
    saida = []
    for grupo in grupos:
        x0 = min(item[0] for item in grupo)
        x1 = max(item[1] for item in grupo)
        z0 = min(item[2] for item in grupo)
        z1 = max(item[3] for item in grupo)
        if x1 - x0 < 1.4 or z1 - z0 < 1.4:
            continue
        saida.append((x0, x1, z0, z1, grupo[0][4]))
    return saida


def _poste(u: float, v: float, horizonte: float, ruas: list[tuple[float, float, float, float]]) -> dict[str, float]:
    x, z = _imagem_mundo(u, v, horizonte)
    x = min(7.2, max(-7.2, x))
    z = min(COMPRIMENTO_M - RECUO_M, max(RECUO_M, z))
    for x0, x1, z0, z1 in ruas:
        if x0 <= x <= x1 and z0 <= z <= z1:
            esquerda = abs(x - x0)
            direita = abs(x1 - x)
            x = x0 - 0.7 if esquerda <= direita else x1 + 0.7
            break
    return {"x": round(x, 2), "z": round(z, 2)}


def _mundo_imagem(x: float, z: float, horizonte: float) -> tuple[float, float]:
    t = min(1.0, max(0.0, (z - RECUO_M) / ALCANCE_M))
    v = (1.0 - t) * _PERTO + t * (horizonte + 0.02)
    encolhe = max(0.12, 1.0 - t * _ENCOLHE)
    u = 0.5 + (x / LARGURA_M) * encolhe
    return u, v


def _imagem_mundo(u: float, v: float, horizonte: float) -> tuple[float, float]:
    longe = horizonte + 0.02
    t = (_PERTO - v) / max(0.05, _PERTO - longe)
    t = min(1.0, max(0.0, t))
    z = RECUO_M + t * ALCANCE_M
    encolhe = max(0.12, 1.0 - t * _ENCOLHE)
    x = (u - 0.5) * LARGURA_M / encolhe
    return x, z


def _borda_x(indice: int) -> float:
    centros = np.linspace(-LARGURA_M / 2 + 0.25, LARGURA_M / 2 - 0.25, _NX)
    passo = float(centros[1] - centros[0])
    if indice <= 0:
        return round(float(centros[0]) - passo / 2, 2)
    if indice >= _NX:
        return round(float(centros[-1]) + passo / 2, 2)
    return round(float(centros[indice]) - passo / 2, 2)


def _borda_z(indice: int) -> float:
    centros = np.linspace(RECUO_M + 0.3, RECUO_M + ALCANCE_M * 0.86, _NZ)
    passo = float(centros[1] - centros[0])
    if indice <= 0:
        return round(RECUO_M, 2)
    if indice >= _NZ:
        return round(COMPRIMENTO_M - RECUO_M, 2)
    return round(float(centros[indice]) - passo / 2, 2)


def _blocos(mascara: np.ndarray, minimo: int) -> list[tuple[int, int]]:
    blocos = []
    inicio = None
    for i, ligado in enumerate(np.append(mascara, False)):
        if ligado and inicio is None:
            inicio = i
        elif not ligado and inicio is not None:
            if i - inicio >= minimo:
                blocos.append((inicio, i - 1))
            inicio = None
    return blocos


def _retangulos(mascara: np.ndarray) -> list[tuple[float, float, float, float]]:
    if not mascara.any():
        return []
    visitado = np.zeros_like(mascara, dtype=bool)
    saida = []
    for iz in range(_NZ):
        for ix in range(_NX):
            if not mascara[iz, ix] or visitado[iz, ix]:
                continue
            fila = [(iz, ix)]
            visitado[iz, ix] = True
            celulas = []
            while fila:
                cz, cx = fila.pop()
                celulas.append((cz, cx))
                for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nz, nx = cz + dz, cx + dx
                    if 0 <= nz < _NZ and 0 <= nx < _NX and mascara[nz, nx] and not visitado[nz, nx]:
                        visitado[nz, nx] = True
                        fila.append((nz, nx))
            if len(celulas) < 8:
                continue
            ixs = [item[1] for item in celulas]
            izs = [item[0] for item in celulas]
            saida.append((_borda_x(min(ixs)), _borda_x(max(ixs) + 1), _borda_z(min(izs)), _borda_z(max(izs) + 1)))
    return saida


def _dentro(x0: float, x1: float, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    xs = np.linspace(-LARGURA_M / 2 + 0.25, LARGURA_M / 2 - 0.25, _NX)
    zs = np.linspace(RECUO_M + 0.3, RECUO_M + ALCANCE_M * 0.86, _NZ)
    return (zs[:, None] >= z0) & (zs[:, None] <= z1) & (xs[None, :] >= x0) & (xs[None, :] <= x1)


def _indices(x0: float, x1: float, z0: float, z1: float) -> tuple[int, int, int, int]:
    xs = np.linspace(-LARGURA_M / 2 + 0.25, LARGURA_M / 2 - 0.25, _NX)
    zs = np.linspace(RECUO_M + 0.3, RECUO_M + ALCANCE_M * 0.86, _NZ)
    ix = np.where((xs >= x0) & (xs <= x1))[0]
    iz = np.where((zs >= z0) & (zs <= z1))[0]
    if ix.size == 0 or iz.size == 0:
        return 0, 0, 0, 0
    return int(ix[0]), int(ix[-1]) + 1, int(iz[0]), int(iz[-1]) + 1


def _poligono(caixa: tuple[float, float, float, float]) -> dict[str, list]:
    x0, x1, z0, z1 = caixa
    return {"pontos": [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]}


def _faixa(caixa: tuple) -> dict[str, float | str]:
    x0, x1, z0, z1, barras = caixa
    return {"x0": x0, "x1": x1, "z0": z0, "z1": z1, "barras": barras}


def _eixo(item: tuple) -> dict[str, float | str]:
    sentido, meio, a, b = item
    if sentido == "z":
        return {"sentido": "z", "x": round(meio, 2), "z0": a, "z1": b}
    return {"sentido": "x", "z": round(meio, 2), "x0": a, "x1": b}


_PNX = 72
_PNZ = 48


def _e_planta(imagem: np.ndarray) -> bool:
    altura = imagem.shape[0]
    topo = imagem[: max(2, altura // 12)]
    vermelho = topo[:, :, 0].astype(np.int16)
    azul = topo[:, :, 2].astype(np.int16)
    ceu = (azul > vermelho + 18) & (azul > 80)
    return float(ceu.mean()) < 0.2


def _ler_planta(
    imagem: np.ndarray,
    farois: list[tuple[float, float]],
    objetos: list[tuple[str, float, float]],
) -> dict[str, list]:
    miolo = _miolo(imagem)
    altura, largura = miolo.shape[:2]
    classe = _grade_planta(miolo)
    rua = classe == "rua"
    calcada = classe == "calcada"
    verde = classe == "verde"
    branco = classe == "branco"
    vertical = bool((rua.mean(axis=0) >= 0.4).any())
    esquerda = np.zeros(rua.shape[1], dtype=bool)
    esquerda[: int(0.32 * rua.shape[1])] = True
    esquerda[int(0.68 * rua.shape[1]) :] = True
    horizontal = bool((rua[:, esquerda].mean(axis=1) >= 0.22).any()) if esquerda.any() else False
    travessia = _travessia_planta(branco, rua)
    return {
        "ruas": [_poligono(item) for item in _tiras(rua, 1.0, 3)],
        "calcadas": [_poligono(item) for item in _tiras(calcada, 0.4, 2)],
        "verdes": [_poligono(item) for item in _tiras(verde, 1.2, 3)],
        "aguas": [],
        "travessias": [_faixa(travessia)] if travessia else [],
        "farois": [_marca_uv(u, v) for u, v in farois],
        "eixos": _eixos_planta(rua, vertical, horizontal),
        "postes": _postes_planta(miolo, rua, calcada | verde, travessia, _bloco_largo(rua.mean(axis=0) >= 0.55)),
        "arvores": _arvores_planta(miolo, verde),
        "bancos": _bancos_planta(miolo, calcada),
        "marcas": [_marca(classe_nome, u, v) for classe_nome, u, v in objetos],
        "vista": "planta",
        "bracos": int(vertical) + int(horizontal),
    }


def _miolo(imagem: np.ndarray) -> np.ndarray:
    passo = max(1, imagem.shape[1] // 640)
    return np.ascontiguousarray(imagem[::passo, ::passo])


def _grade_planta(imagem: np.ndarray) -> np.ndarray:
    vermelho = imagem[:, :, 0].astype(np.int16)
    verde = imagem[:, :, 1].astype(np.int16)
    azul = imagem[:, :, 2].astype(np.int16)
    maior = np.maximum(np.maximum(vermelho, verde), azul)
    menor = np.minimum(np.minimum(vermelho, verde), azul)
    grama = (maior < 115) & (verde + 6 >= vermelho) & (azul + 10 < verde)
    marca = (maior >= 220) & (maior - menor < 48)
    asfalto = (maior >= 148) & ((vermelho - azul) < 34) & (maior - menor < 58) & ~grama & ~marca
    passeio = (maior >= 140) & ~asfalto & ~grama & ~marca
    classe = np.full(imagem.shape[:2], "outro", dtype=object)
    classe[grama] = "verde"
    classe[passeio] = "calcada"
    classe[asfalto] = "rua"
    classe[marca] = "branco"
    return classe


def _tiras(mascara: np.ndarray, minimo: float, celulas: int) -> list[tuple[float, float, float, float]]:
    altura, largura = mascara.shape
    bloco_y = max(1, altura // _PNZ)
    bloco_x = max(1, largura // _PNX)
    grade = np.zeros((_PNZ, _PNX), dtype=bool)
    for iz in range(_PNZ):
        y0, y1 = iz * bloco_y, min(altura, (iz + 1) * bloco_y)
        for ix in range(_PNX):
            x0, x1 = ix * bloco_x, min(largura, (ix + 1) * bloco_x)
            if y1 <= y0 or x1 <= x0:
                continue
            grade[iz, ix] = float(mascara[y0:y1, x0:x1].mean()) >= 0.45
    faixas = []
    for iz in range(_PNZ):
        for i0, i1 in _blocos(grade[iz], celulas):
            u0, u1 = i0 / _PNX, (i1 + 1) / _PNX
            v0, v1 = iz / _PNZ, (iz + 1) / _PNZ
            x0, z1 = _uv_mundo(u0, v0)
            x1, z0 = _uv_mundo(u1, v1)
            caixa = (min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1))
            if max(caixa[1] - caixa[0], caixa[3] - caixa[2]) >= minimo:
                faixas.append(tuple(round(valor, 2) for valor in caixa))
    return faixas


def _uv_mundo(u: float, v: float) -> tuple[float, float]:
    return (u - 0.5) * LARGURA_M, (1.0 - v) * COMPRIMENTO_M


def _marca_uv(u: float, v: float) -> dict[str, float]:
    x, z = _uv_mundo(u, v)
    return {"x": round(x, 2), "z": round(z, 2)}


def _marca(classe: str, u: float, v: float) -> dict[str, float | str]:
    ponto = _marca_uv(u, v)
    ponto["classe"] = classe
    return ponto


def _eixos_planta(rua: np.ndarray, vertical: bool, horizontal: bool) -> list[dict[str, float | str]]:
    eixos = []
    if vertical:
        colunas = np.where(rua.mean(axis=0) >= 0.4)[0]
        if colunas.size:
            u = float((colunas[0] + colunas[-1] + 1) / 2) / rua.shape[1]
            x, _ = _uv_mundo(u, 0.5)
            eixos.append({"sentido": "z", "x": round(x, 2), "z0": 0.4, "z1": round(COMPRIMENTO_M - 0.4, 2)})
    if horizontal:
        esquerda = rua[:, : max(1, rua.shape[1] // 3)].mean(axis=1)
        direita = rua[:, -max(1, rua.shape[1] // 3) :].mean(axis=1)
        perfil = np.maximum(esquerda, direita)
        if float(perfil.max()) > 0:
            v = (float(np.argmax(perfil)) + 0.5) / rua.shape[0]
            _, z = _uv_mundo(0.5, v)
            eixos.append({"sentido": "x", "z": round(z, 2), "x0": round(-LARGURA_M / 2 + 0.4, 2), "x1": round(LARGURA_M / 2 - 0.4, 2)})
    return eixos


def _travessia_planta(branco: np.ndarray, rua: np.ndarray) -> tuple | None:
    faixa = _bloco_largo(rua.mean(axis=0) >= 0.55)
    if faixa is None:
        return None
    x0, x1 = faixa
    miolo = branco[:, x0:x1]
    if miolo.shape[1] < 8:
        return None
    mudancas = np.sum(miolo[:, 1:] != miolo[:, :-1], axis=1)
    linhas = _bloco_alto(mudancas >= 6)
    if linhas is None:
        return None
    y0, y1 = linhas
    if y1 - y0 < 10:
        return None
    pedaco = branco[y0:y1, x0:x1]
    colunas = np.where(pedaco.any(axis=0))[0]
    if colunas.size < 4:
        return None
    u0 = (x0 + int(colunas[0])) / branco.shape[1]
    u1 = (x0 + int(colunas[-1]) + 1) / branco.shape[1]
    v0 = y0 / branco.shape[0]
    v1 = y1 / branco.shape[0]
    mundo_x0, mundo_z1 = _uv_mundo(u0, v0)
    mundo_x1, mundo_z0 = _uv_mundo(u1, v1)
    return (
        round(min(mundo_x0, mundo_x1), 2),
        round(max(mundo_x0, mundo_x1), 2),
        round(min(mundo_z0, mundo_z1), 2),
        round(max(mundo_z0, mundo_z1), 2),
        "x",
    )


def _bloco_largo(mascara: np.ndarray) -> tuple[int, int] | None:
    melhor = None
    inicio = None
    for indice, ligado in enumerate(np.append(mascara, False)):
        if ligado and inicio is None:
            inicio = indice
        elif not ligado and inicio is not None:
            if melhor is None or indice - inicio > melhor[1] - melhor[0]:
                melhor = (inicio, indice)
            inicio = None
    if melhor is None or melhor[1] - melhor[0] < 8:
        return None
    return melhor


def _bloco_alto(mascara: np.ndarray) -> tuple[int, int] | None:
    indices = np.flatnonzero(mascara)
    if indices.size == 0:
        return None
    melhor = None
    inicio = int(indices[0])
    anterior = inicio
    for bruto in list(indices[1:]) + [indices[-1] + 100]:
        indice = int(bruto)
        if indice <= anterior + 4:
            anterior = indice
            continue
        if melhor is None or anterior + 1 - inicio > melhor[1] - melhor[0]:
            melhor = (inicio, anterior + 1)
        inicio = anterior = indice
    if melhor is None or melhor[1] - melhor[0] < 10:
        return None
    return melhor


def _postes_planta(
    imagem: np.ndarray,
    rua: np.ndarray,
    borda: np.ndarray,
    travessia: tuple | None,
    rua_x: tuple[int, int] | None,
) -> list[dict[str, float]]:
    altura, largura = imagem.shape[:2]
    escala = (largura / 640) ** 2
    cinza = imagem.astype(np.float32).mean(axis=2)
    claro = cinza >= 205
    candidatos = []
    for celulas in _componentes(claro):
        area = len(celulas)
        if not 4 * escala <= area <= 80 * escala:
            continue
        ys = [item[0] for item in celulas]
        xs = [item[1] for item in celulas]
        alto = max(ys) - min(ys) + 1
        largo = max(xs) - min(xs) + 1
        if max(alto, largo) > 2.4 * max(1, min(alto, largo)):
            continue
        y = int(sum(ys) / area)
        x = int(sum(xs) / area)
        if y < 6 or x < 6 or y >= altura - 6 or x >= largura - 6:
            continue
        if rua_x and not rua_x[0] - 42 <= x <= rua_x[1] + 42:
            continue
        if not _na_guia(y, x, rua, borda, 10):
            continue
        volta = cinza[max(0, y - 8) : y + 9, max(0, x - 8) : x + 9]
        meio = float(np.median(volta))
        if not 125 <= meio <= 198 or float(cinza[y, x]) < meio + 28:
            continue
        ponto = _marca_uv((x + 0.5) / largura, (y + 0.5) / altura)
        if travessia and travessia[0] - 0.3 <= ponto["x"] <= travessia[1] + 0.3 and travessia[2] - 0.3 <= ponto["z"] <= travessia[3] + 0.3:
            continue
        candidatos.append((float(cinza[y, x] - meio), ponto))
    candidatos.sort(key=lambda item: item[0], reverse=True)
    return _espalhar([item[1] for item in candidatos], 0.55)[:28]


def _na_guia(y: int, x: int, rua: np.ndarray, borda: np.ndarray, raio: int = 10) -> bool:
    y0, y1 = max(0, y - raio), min(rua.shape[0], y + raio + 1)
    x0, x1 = max(0, x - raio), min(rua.shape[1], x + raio + 1)
    return bool(float(rua[y0:y1, x0:x1].mean()) >= 0.18 and float(borda[y0:y1, x0:x1].mean()) >= 0.18)


def _arvores_planta(imagem: np.ndarray, verde: np.ndarray) -> list[dict[str, float]]:
    altura, largura = imagem.shape[:2]
    escala = (largura / 640) ** 2
    escuro = (imagem.max(axis=2) < 78) & ~verde
    arvores = []
    for celulas in _componentes(escuro):
        area = len(celulas)
        if not 50 * escala <= area <= 1600 * escala:
            continue
        ys = [item[0] for item in celulas]
        xs = [item[1] for item in celulas]
        if min(ys) < 4 or min(xs) < 4 or max(ys) > altura - 5 or max(xs) > largura - 5:
            continue
        alto = max(ys) - min(ys) + 1
        largo = max(xs) - min(xs) + 1
        if max(alto, largo) > 2.8 * max(1, min(alto, largo)):
            continue
        y0, y1 = max(0, min(ys) - 8), min(altura, max(ys) + 9)
        x0, x1 = max(0, min(xs) - 8), min(largura, max(xs) + 9)
        if float(verde[y0:y1, x0:x1].mean()) < 0.4:
            continue
        arvores.append((area, _marca_uv((sum(xs) / area + 0.5) / largura, (sum(ys) / area + 0.5) / altura)))
    arvores.sort(key=lambda item: item[0], reverse=True)
    return _espalhar([item[1] for item in arvores], 1.1)[:12]


def _bancos_planta(imagem: np.ndarray, calcada: np.ndarray) -> list[dict[str, float]]:
    altura, largura = imagem.shape[:2]
    escala = (largura / 640) ** 2
    vermelho = imagem[:, :, 0].astype(np.int16)
    verde = imagem[:, :, 1].astype(np.int16)
    azul = imagem[:, :, 2].astype(np.int16)
    marrom = (vermelho > 75) & (vermelho < 175) & (vermelho > verde + 8) & (verde > azul) & (vermelho - azul > 24)
    bancos = []
    for celulas in _componentes(marrom):
        area = len(celulas)
        if not 25 * escala <= area <= 700 * escala:
            continue
        ys = [item[0] for item in celulas]
        xs = [item[1] for item in celulas]
        alto = max(ys) - min(ys) + 1
        largo = max(xs) - min(xs) + 1
        if not 1.3 <= max(alto, largo) / max(1, min(alto, largo)) <= 6:
            continue
        y0, y1 = max(0, min(ys) - 4), min(altura, max(ys) + 5)
        x0, x1 = max(0, min(xs) - 4), min(largura, max(xs) + 5)
        if float(calcada[y0:y1, x0:x1].mean()) < 0.25:
            continue
        y = int(sum(ys) / area)
        x = int(sum(xs) / area)
        ponto = _marca_uv((x + 0.5) / largura, (y + 0.5) / altura)
        ponto["lado"] = "x" if largo >= alto else "z"
        bancos.append(ponto)
    return _espalhar(bancos, 0.7)[:14]


def _espalhar(pontos: list[dict[str, float]], distancia: float) -> list[dict[str, float]]:
    aceitos: list[dict[str, float]] = []
    for ponto in pontos:
        if any(abs(ponto["x"] - outro["x"]) < distancia and abs(ponto["z"] - outro["z"]) < distancia for outro in aceitos):
            continue
        aceitos.append(ponto)
    return aceitos


def _componentes(mascara: np.ndarray) -> list[list[tuple[int, int]]]:
    visto = np.zeros(mascara.shape, dtype=bool)
    grupos = []
    ys, xs = np.nonzero(mascara)
    altura, largura = mascara.shape
    for y, x in zip(ys.tolist(), xs.tolist()):
        if visto[y, x]:
            continue
        fila = [(int(y), int(x))]
        visto[y, x] = True
        celulas = []
        while fila:
            cy, cx = fila.pop()
            celulas.append((cy, cx))
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < altura and 0 <= nx < largura and mascara[ny, nx] and not visto[ny, nx]:
                    visto[ny, nx] = True
                    fila.append((ny, nx))
        grupos.append(celulas)
    return grupos
