"""Um evento por passagem, em SQLite, fora do git.

A foto, quando existe, é o caminho do JPEG já borrado. Este módulo não recebe a imagem.
"""

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from vision.zones.linha import Cruzamento

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS passagem (
    id INTEGER PRIMARY KEY,
    camera TEXT NOT NULL,
    inicio TEXT NOT NULL,
    fim TEXT NOT NULL,
    carimbo REAL NOT NULL,
    classe TEXT NOT NULL,
    direcao TEXT NOT NULL,
    linha_cruzada TEXT NOT NULL,
    trilha_id INTEGER NOT NULL,
    sexo TEXT NOT NULL DEFAULT 'indefinido',
    confianca_sexo REAL,
    faixa_etaria TEXT NOT NULL DEFAULT 'indefinido',
    confianca_idade REAL,
    grupo_id INTEGER,
    tamanho_grupo INTEGER,
    velocidade_relativa REAL,
    parou_na_zona INTEGER,
    pontuacao_cliente REAL,
    perfil TEXT,
    foto TEXT
);
CREATE INDEX IF NOT EXISTS passagem_camera_inicio ON passagem (camera, inicio);
"""


def inicio_do_dia(fuso: ZoneInfo, agora: datetime | None = None) -> str:
    momento = agora or datetime.now(fuso)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=fuso)
    meia_noite = momento.astimezone(fuso).replace(hour=0, minute=0, second=0, microsecond=0)
    return meia_noite.astimezone(timezone.utc).isoformat(timespec="seconds")


class Registro:
    def __init__(self, caminho: Path) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self.caminho = caminho
        self._trava = threading.Lock()
        self._conexao = sqlite3.connect(caminho, timeout=5, check_same_thread=False)
        self._conexao.row_factory = sqlite3.Row
        self._conexao.execute("PRAGMA journal_mode=WAL")
        self._conexao.execute("PRAGMA synchronous=NORMAL")
        self._conexao.executescript(_ESQUEMA)

    def gravar(
        self,
        camera: str,
        cruzamento: Cruzamento,
        observado: datetime | None = None,
        *,
        foto: str | None = None,
        grupo_id: int | None = None,
        tamanho_grupo: int | None = None,
        velocidade_relativa: float | None = None,
        parou_na_zona: int | None = None,
    ) -> int:
        momento = observado or datetime.now(timezone.utc)
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=timezone.utc)
        texto = momento.astimezone(timezone.utc).isoformat(timespec="seconds")
        with self._trava:
            cursor = self._conexao.execute(
                """
                INSERT INTO passagem (
                    camera, inicio, fim, carimbo, classe, direcao,
                    linha_cruzada, trilha_id, foto, grupo_id, tamanho_grupo,
                    velocidade_relativa, parou_na_zona
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    camera,
                    texto,
                    texto,
                    cruzamento.carimbo,
                    cruzamento.classe,
                    cruzamento.direcao,
                    cruzamento.linha,
                    cruzamento.trilha_id,
                    foto,
                    grupo_id,
                    tamanho_grupo,
                    velocidade_relativa,
                    parou_na_zona,
                ),
            )
            self._conexao.commit()
            return int(cursor.lastrowid)

    def totais(self, camera: str, desde: str) -> tuple[tuple[str, int], ...]:
        with self._trava:
            linhas = self._conexao.execute(
                """
                SELECT classe, direcao, COUNT(*) AS total
                FROM passagem
                WHERE camera = ? AND inicio >= ?
                GROUP BY classe, direcao
                ORDER BY classe, direcao
                """,
                (camera, desde),
            ).fetchall()
        return tuple((f"{linha['classe']} · {linha['direcao']}", int(linha["total"])) for linha in linhas)

    def pessoas_mapeadas(self, desde: str) -> tuple[int, int, int]:
        """Pessoas diferentes no dia. A mesma trilha, na mesma câmera, conta uma vez."""
        with self._trava:
            linhas = self._conexao.execute(
                """
                SELECT camera, COUNT(DISTINCT trilha_id) AS total
                FROM passagem
                WHERE classe = 'pessoa' AND inicio >= ?
                GROUP BY camera
                """,
                (desde,),
            ).fetchall()
        por_camera = {str(linha["camera"]): int(linha["total"]) for linha in linhas}
        entrada = por_camera.get("ida", 0)
        saida = por_camera.get("volta", 0)
        outras = sum(valor for camera, valor in por_camera.items() if camera not in {"ida", "volta"})
        return entrada, saida, entrada + saida + outras

    def recentes(
        self, camera: str, limite: int, fuso: ZoneInfo
    ) -> tuple[tuple[str, str, str, str, str, str, str, str, str], ...]:
        with self._trava:
            linhas = self._conexao.execute(
                """
                SELECT inicio, classe, direcao, linha_cruzada, sexo, faixa_etaria,
                       foto, pontuacao_cliente, tamanho_grupo
                FROM passagem
                WHERE camera = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (camera, limite),
            ).fetchall()
        eventos = []
        for linha in linhas:
            hora = datetime.fromisoformat(linha["inicio"]).astimezone(fuso).strftime("%H:%M:%S")
            nota = linha["pontuacao_cliente"]
            tamanho = linha["tamanho_grupo"]
            eventos.append(
                (
                    hora,
                    linha["classe"],
                    linha["direcao"],
                    linha["linha_cruzada"],
                    linha["sexo"],
                    linha["faixa_etaria"],
                    linha["foto"] or "",
                    "" if nota is None else f"{float(nota):.2f}",
                    "" if tamanho is None else str(int(tamanho)),
                )
            )
        return tuple(eventos)

    def eventos_para_nota(
        self, camera: str
    ) -> tuple[tuple[int, str, str, float | None, int | None], ...]:
        with self._trava:
            linhas = self._conexao.execute(
                """
                SELECT id, inicio, classe, velocidade_relativa, parou_na_zona
                FROM passagem
                WHERE camera = ?
                ORDER BY id
                """,
                (camera,),
            ).fetchall()
        return tuple(
            (
                int(linha["id"]),
                linha["inicio"],
                linha["classe"],
                None if linha["velocidade_relativa"] is None else float(linha["velocidade_relativa"]),
                None if linha["parou_na_zona"] is None else int(linha["parou_na_zona"]),
            )
            for linha in linhas
        )

    def gravar_notas(self, itens: tuple[tuple[int, str, float], ...] | list[tuple[int, str, float]]) -> None:
        with self._trava:
            self._conexao.executemany(
                "UPDATE passagem SET perfil = ?, pontuacao_cliente = ? WHERE id = ?",
                [(perfil, nota, identificador) for identificador, perfil, nota in itens],
            )
            self._conexao.commit()

    def ler_para_indicadores(
        self, camera: str | tuple[str, ...] | list[str], desde: str
    ) -> tuple[tuple[str, str, int | None, float | None, str, str, str, str], ...]:
        cameras = (camera,) if isinstance(camera, str) else tuple(camera)
        if not cameras:
            return ()
        marcas = ",".join("?" * len(cameras))
        with self._trava:
            linhas = self._conexao.execute(
                f"""
                SELECT inicio, direcao, tamanho_grupo, pontuacao_cliente,
                       classe, linha_cruzada, foto, camera
                FROM passagem
                WHERE camera IN ({marcas}) AND inicio >= ?
                ORDER BY inicio
                """,
                (*cameras, desde),
            ).fetchall()
        return tuple(
            (
                linha["inicio"],
                linha["direcao"],
                None if linha["tamanho_grupo"] is None else int(linha["tamanho_grupo"]),
                None if linha["pontuacao_cliente"] is None else float(linha["pontuacao_cliente"]),
                linha["classe"],
                linha["linha_cruzada"],
                linha["foto"] or "",
                linha["camera"],
            )
            for linha in linhas
        )

    def fechar(self) -> None:
        with self._trava:
            self._conexao.close()
