"""GeoJSON local do calçadão. Coordenadas em metros, sem identidade e sem biometria."""

from vision.painel.chao import Pino

_CRS = "vision:calcadao-metros"


def colecao(pinos: list[Pino] | tuple[Pino, ...]) -> dict[str, object]:
    return {
        "type": "FeatureCollection",
        "name": _CRS,
        "crs": {"type": "name", "properties": {"name": _CRS}},
        "features": [_feature(pino) for pino in pinos],
    }


def _feature(pino: Pino) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [round(pino.x, 2), round(pino.z, 2)],
        },
        "properties": {
            "camera": pino.camera,
            "papel": pino.papel,
            "id": pino.id,
            "classe": pino.classe,
            "categoria": pino.categoria,
            "rotulo": pino.rotulo,
            "confianca": round(pino.confianca, 3),
            "altura_m": pino.altura,
            "raio_m": pino.raio,
            "sentido": pino.sentido,
        },
    }
