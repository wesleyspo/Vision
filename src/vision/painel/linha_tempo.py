"""PNGs de uma hora, com os objetos que o banco já guardou.

A cópia espacial responde primeiro. Se ela não tiver a hora, o índice do
dia entrega o caminho e o selo cifrado do PNG completa os objetos. A
chave não sai deste processo.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from vision.painel.chao import encaixar_x

TETO = 48


def vazio() -> dict[str, object]:
    return {"hora": "", "fuso": "", "origem": "", "recorte": False, "total": 0, "quadros": []}


def objetos_de(documento: dict[str, object]) -> list[dict[str, object]]:
    saida: list[dict[str, object]] = []
    features = documento.get("features")
    if not isinstance(features, list):
        return saida
    for feature in features:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") if isinstance(feature.get("properties"), dict) else {}
        geometry = feature.get("geometry") if isinstance(feature.get("geometry"), dict) else {}
        coordenadas = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if not isinstance(coordenadas, list) or len(coordenadas) < 2:
            coordenadas = [0, 0]
        if not isinstance(props, dict):
            props = {}
        saida.append(
            {
                "camera": str(props.get("camera") or ""),
                "id": props.get("id") or 0,
                "classe": str(props.get("classe") or ""),
                "categoria": str(props.get("categoria") or ""),
                "rotulo": str(props.get("rotulo") or props.get("classe") or "objeto"),
                "sentido": str(props.get("sentido") or ""),
                "confianca": props.get("confianca") or 0,
                "x": round(encaixar_x(float(coordenadas[0]), str(props.get("classe") or "")), 2),
                "z": coordenadas[1],
                "altura": props.get("altura_m") or 1.6,
                "raio": props.get("raio_m") or 0.28,
            }
        )
    return saida


def consultar(
    fuso: ZoneInfo,
    hora: str | None,
    espacial: object | None,
    eventos: tuple[tuple, ...],
    fotos: Path,
    chave: Path | None,
    agora: datetime | None = None,
) -> dict[str, object]:
    dia = _meia_noite(fuso, agora)
    if hora is None or not str(hora).strip().isdigit():
        hora_i = _hora_com_imagem(fuso, espacial, eventos, dia, agora)
    else:
        hora_i = int(hora) % 24
    inicio = dia + timedelta(hours=hora_i)
    fim = inicio + timedelta(hours=1)
    linhas = _linhas_espaciais(espacial, inicio, fim)
    if linhas:
        quadros = [quadro for quadro in (_quadro_espacial(linha, fuso) for linha in linhas) if quadro]
        origem = "espacial"
    else:
        quadros = _do_indice(eventos, fuso, hora_i, fotos, chave)
        origem = "indice" if quadros or linhas is None else "espacial"
    recorte = len(quadros) > TETO
    return {
        "hora": f"{hora_i:02d}",
        "fuso": str(fuso),
        "origem": origem,
        "recorte": recorte,
        "total": TETO if recorte else len(quadros),
        "quadros": quadros[:TETO],
    }


def _meia_noite(fuso: ZoneInfo, agora: datetime | None) -> datetime:
    momento = agora or datetime.now(fuso)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(fuso).replace(hour=0, minute=0, second=0, microsecond=0)


def _hora_com_imagem(
    fuso: ZoneInfo,
    espacial: object | None,
    eventos: tuple[tuple, ...],
    dia: datetime,
    agora: datetime | None,
) -> int:
    ultimo = getattr(espacial, "ultimo_instante", None)
    if ultimo is not None:
        try:
            instante = ultimo(dia.astimezone(timezone.utc), (dia + timedelta(days=1)).astimezone(timezone.utc))
        except Exception:
            instante = None
        if isinstance(instante, datetime):
            if instante.tzinfo is None:
                instante = instante.replace(tzinfo=timezone.utc)
            return instante.astimezone(fuso).hour
    melhor: datetime | None = None
    for evento in eventos:
        foto = str(evento[6]) if len(evento) > 6 and evento[6] else ""
        if not foto.endswith(".png"):
            continue
        momento = _momento(str(evento[0]), fuso)
        if momento is None:
            continue
        if melhor is None or momento > melhor:
            melhor = momento
    if melhor is not None:
        return melhor.hour
    momento = agora or datetime.now(fuso)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(fuso).hour


def _linhas_espaciais(espacial: object | None, inicio: datetime, fim: datetime) -> list[dict[str, object]] | None:
    listar = getattr(espacial, "listar", None)
    if listar is None:
        return None
    try:
        linhas = listar(inicio.astimezone(timezone.utc), fim.astimezone(timezone.utc), TETO + 1)
    except Exception:
        return None
    if isinstance(linhas, list):
        return linhas
    return None


def _quadro_espacial(linha: dict[str, object], fuso: ZoneInfo) -> dict[str, object] | None:
    foto = str(linha.get("foto") or "")
    if not foto.endswith(".png"):
        return None
    instante = linha.get("instante")
    if isinstance(instante, datetime):
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)
        hora = instante.astimezone(fuso).strftime("%H:%M:%S")
        iso = instante.isoformat()
    else:
        iso = str(instante or "")
        lido = _momento(iso, fuso)
        hora = lido.strftime("%H:%M:%S") if lido is not None else iso
    documento = linha.get("geojson")
    if isinstance(documento, str):
        import json

        documento = json.loads(documento)
    if not isinstance(documento, dict):
        documento = {}
    return {
        "foto": foto,
        "camera": str(linha.get("camera") or ""),
        "instante": iso,
        "hora": hora,
        "objetos": objetos_de(documento),
    }


def _do_indice(
    eventos: tuple[tuple, ...],
    fuso: ZoneInfo,
    hora_i: int,
    fotos: Path,
    chave: Path | None,
) -> list[dict[str, object]]:
    segredo = _chave(chave)
    quadros: list[dict[str, object]] = []
    for evento in eventos:
        if len(evento) < 7:
            continue
        foto = str(evento[6] or "")
        if not foto.endswith(".png"):
            continue
        momento = _momento(str(evento[0]), fuso)
        if momento is None or momento.hour != hora_i:
            continue
        documento = _selo(fotos, foto, segredo)
        quadros.append(
            {
                "foto": foto,
                "camera": str(evento[7]) if len(evento) > 7 else "",
                "instante": momento.astimezone(timezone.utc).isoformat(),
                "hora": momento.strftime("%H:%M:%S"),
                "objetos": objetos_de(documento or {}),
            }
        )
        if len(quadros) > TETO:
            break
    return quadros


def _momento(texto: str, fuso: ZoneInfo) -> datetime | None:
    if not texto:
        return None
    try:
        momento = datetime.fromisoformat(texto)
    except ValueError:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(fuso)


def _chave(caminho: Path | None) -> bytes | None:
    if caminho is None or not caminho.is_file():
        return None
    bruto = caminho.read_bytes()
    if len(bruto) != 32:
        return None
    return bruto


def _selo(fotos: Path, relativo: str, chave: bytes | None) -> dict[str, object] | None:
    if chave is None:
        return None
    from vision.painel.midia import abrir_seguro
    from vision.storage.selo import decifrar, ler_selo

    caminho = abrir_seguro(fotos, relativo, (".png",))
    if caminho is None:
        return None
    try:
        selo = ler_selo(caminho)
    except OSError:
        return None
    if selo is None:
        return None
    try:
        return decifrar(selo, chave)
    except ValueError:
        return None
