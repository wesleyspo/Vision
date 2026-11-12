"""Cópia espacial no PostgreSQL deste projeto.

As portas 5432 e 5433 pertencem a outro serviço e não são usadas.
O PostGIS instalado no sistema entra só como extensão desta base, no mesmo
espírito do ffmpeg: o repositório não distribui o binário.
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

PORTAS_ALHEIAS = frozenset({5432, 5433})

_ESQUEMA = (
    "CREATE EXTENSION IF NOT EXISTS postgis",
    """
    CREATE TABLE IF NOT EXISTS quadro_transito (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        camera text NOT NULL,
        instante timestamptz NOT NULL,
        foto text,
        geojson jsonb NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS objeto_transito (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        quadro_id bigint NOT NULL REFERENCES quadro_transito (id),
        trilha_id integer NOT NULL,
        classe text NOT NULL,
        sentido text NOT NULL,
        confianca double precision NOT NULL,
        geom geometry(Point, 0) NOT NULL
    )
    """,
)


class Espacial:
    def __init__(self, host: str, porta: int, base: str, usuario: str, senha: str) -> None:
        if int(porta) in PORTAS_ALHEIAS:
            raise ValueError("as portas 5432 e 5433 são de outro serviço")
        if host not in {"127.0.0.1", "localhost"}:
            raise ValueError("o banco espacial escuta só neste computador")
        import pg8000.native

        self._conexao = pg8000.native.Connection(
            usuario,
            password=senha,
            host=host,
            port=int(porta),
            database=base,
        )
        self._trava = threading.Lock()

    def gravar(
        self,
        camera: str,
        instante: datetime,
        foto: str | None,
        documento: dict[str, object],
    ) -> int:
        if documento.get("type") != "FeatureCollection":
            raise ValueError("transito sem coleção")
        momento = instante if instante.tzinfo is not None else instante.replace(tzinfo=timezone.utc)
        with self._trava:
            return self._gravar(camera, momento, foto, documento)

    def _gravar(
        self,
        camera: str,
        momento: datetime,
        foto: str | None,
        documento: dict[str, object],
    ) -> int:
        linhas = self._conexao.run(
            """
            INSERT INTO quadro_transito (camera, instante, foto, geojson)
            VALUES (:camera, :instante, :foto, CAST(:geojson AS jsonb))
            RETURNING id
            """,
            camera=camera,
            instante=momento,
            foto=foto,
            geojson=json.dumps(documento, separators=(",", ":"), ensure_ascii=False),
        )
        quadro_id = int(linhas[0][0])
        for feature in documento.get("features") or []:
            if not isinstance(feature, dict):
                continue
            geometry = feature.get("geometry") or {}
            props = feature.get("properties") or {}
            if not isinstance(geometry, dict) or not isinstance(props, dict):
                continue
            coordenadas = geometry.get("coordinates")
            if not isinstance(coordenadas, list) or len(coordenadas) < 2:
                continue
            self._conexao.run(
                """
                INSERT INTO objeto_transito
                    (quadro_id, trilha_id, classe, sentido, confianca, geom)
                VALUES (
                    :quadro, :trilha, :classe, :sentido, :confianca,
                    ST_SetSRID(ST_GeomFromGeoJSON(:geom), 0)
                )
                """,
                quadro=quadro_id,
                trilha=int(props.get("id") or 0),
                classe=str(props.get("classe") or ""),
                sentido=str(props.get("sentido") or ""),
                confianca=float(props.get("confianca") or 0),
                geom=json.dumps(
                    {"type": "Point", "coordinates": [float(coordenadas[0]), float(coordenadas[1])]}
                ),
            )
        return quadro_id

    def listar(self, inicio: datetime, fim: datetime, limite: int = 48) -> list[dict[str, object]]:
        momento_inicio = inicio if inicio.tzinfo is not None else inicio.replace(tzinfo=timezone.utc)
        momento_fim = fim if fim.tzinfo is not None else fim.replace(tzinfo=timezone.utc)
        with self._trava:
            linhas = self._conexao.run(
                """
                SELECT camera, instante, foto, CAST(geojson AS text)
                FROM quadro_transito
                WHERE instante >= :inicio AND instante < :fim
                  AND foto IS NOT NULL
                ORDER BY instante
                LIMIT :limite
                """,
                inicio=momento_inicio,
                fim=momento_fim,
                limite=max(1, int(limite)),
            )
        saida: list[dict[str, object]] = []
        for camera, instante, foto, geojson in linhas:
            if isinstance(geojson, str):
                documento = json.loads(geojson)
            elif isinstance(geojson, dict):
                documento = geojson
            else:
                continue
            saida.append(
                {
                    "camera": str(camera),
                    "instante": instante,
                    "foto": str(foto),
                    "geojson": documento,
                }
            )
        return saida

    def ultimo_instante(self, inicio: datetime, fim: datetime) -> datetime | None:
        momento_inicio = inicio if inicio.tzinfo is not None else inicio.replace(tzinfo=timezone.utc)
        momento_fim = fim if fim.tzinfo is not None else fim.replace(tzinfo=timezone.utc)
        with self._trava:
            linhas = self._conexao.run(
                """
                SELECT instante
                FROM quadro_transito
                WHERE instante >= :inicio AND instante < :fim
                  AND foto IS NOT NULL
                ORDER BY instante DESC
                LIMIT 1
                """,
                inicio=momento_inicio,
                fim=momento_fim,
            )
        if not linhas or linhas[0][0] is None:
            return None
        valor = linhas[0][0]
        if isinstance(valor, datetime):
            if valor.tzinfo is None:
                return valor.replace(tzinfo=timezone.utc)
            return valor
        texto = str(valor)
        momento = datetime.fromisoformat(texto)
        if momento.tzinfo is None:
            return momento.replace(tzinfo=timezone.utc)
        return momento

    def pontos(self, quadro_id: int) -> list[tuple[float, float]]:
        with self._trava:
            linhas = self._conexao.run(
            """
            SELECT ST_X(geom), ST_Y(geom)
            FROM objeto_transito
            WHERE quadro_id = :id
            ORDER BY trilha_id
            """,
                id=quadro_id,
            )
        return [(float(linha[0]), float(linha[1])) for linha in linhas]

    def apagar_foto(self, foto: str) -> None:
        with self._trava:
            self._conexao.run(
            """
            DELETE FROM objeto_transito
            WHERE quadro_id IN (SELECT id FROM quadro_transito WHERE foto = :foto)
            """,
                foto=foto,
            )
            self._conexao.run("DELETE FROM quadro_transito WHERE foto = :foto", foto=foto)

    def fechar(self) -> None:
        with self._trava:
            self._conexao.close()


def abrir(pasta: Path, configuracao: dict[str, object]) -> Espacial | None:
    porta = int(configuracao.get("espacial_porta") or 5434)
    if porta in PORTAS_ALHEIAS:
        raise ValueError("as portas 5432 e 5433 são de outro serviço")
    senha_arquivo = pasta / "db" / "pg" / "senha"
    if not senha_arquivo.is_file():
        return None
    return Espacial(
        str(configuracao.get("espacial_host") or "127.0.0.1"),
        porta,
        str(configuracao.get("espacial_base") or "vision"),
        str(configuracao.get("espacial_usuario") or "vision"),
        senha_arquivo.read_text(encoding="utf-8").strip(),
    )


def instalar(socket: Path, porta: int, senha: str) -> None:
    """Cria a base no cluster local. Quem chama precisa ser o superusuário do initdb."""
    if porta in PORTAS_ALHEIAS:
        raise ValueError("as portas 5432 e 5433 são de outro serviço")
    import pg8000.native

    admin = pg8000.native.Connection("wesley", unix_sock=str(socket), database="postgres")
    try:
        existe = admin.run("SELECT 1 FROM pg_roles WHERE rolname = 'vision'")
        if not existe:
            admin.run(f"CREATE ROLE vision LOGIN PASSWORD '{_senha_sql(senha)}'")
        base = admin.run("SELECT 1 FROM pg_database WHERE datname = 'vision'")
        if not base:
            admin.run("CREATE DATABASE vision OWNER vision")
    finally:
        admin.close()
    dono = pg8000.native.Connection("wesley", unix_sock=str(socket), database="vision")
    try:
        for comando in _ESQUEMA:
            dono.run(comando)
        dono.run("GRANT USAGE ON SCHEMA public TO vision")
        dono.run("GRANT SELECT, INSERT, DELETE ON quadro_transito, objeto_transito TO vision")
        dono.run("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO vision")
    finally:
        dono.close()


def _senha_sql(senha: str) -> str:
    if not senha or any(caractere in senha for caractere in "'\\;\n\r"):
        raise ValueError("senha espacial recusada")
    return senha
