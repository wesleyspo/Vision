"""Página e WebSocket no mesmo porto, só com o quadro já borrado."""

import asyncio
import email.utils
import json
import threading
from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, unquote

from vision.painel.estado import EstadoPainel
from vision.painel.midia import abrir_seguro, ler_faixa, listar_videos, recorte
from vision.painel.vista import Vista, mensagem
from vision.painel.rede import normalizar_host
from vision.scoring.indicadores import vazio
from vision.slot import Lugar

_PAGINA = (Path(__file__).parent / "pagina.html").read_text(encoding="utf-8")


class Midia:
    def __init__(
        self,
        gravacoes: Path,
        fotos: Path,
        indicadores: Callable[[], dict[str, object]] | None = None,
        chave: Path | None = None,
        linha_tempo: Callable[[str | None], dict[str, object]] | None = None,
        fontes: dict[str, Path] | None = None,
    ) -> None:
        self.gravacoes = gravacoes
        self.fotos = fotos
        self.indicadores = indicadores
        self.chave = chave
        self.linha_tempo = linha_tempo
        self.fontes = {papel: caminho for papel, caminho in (fontes or {}).items() if papel in {"ida", "volta"}}
        self._medidas: dict[str, tuple[float, float]] = {}
        self.modelos: dict[str, object] = {}
        self._amostras: dict[str, object] = {}
        self._modelo_thread: threading.Thread | None = None

    def preparar_amostras(self) -> None:
        if not self.fontes or self._modelo_thread is not None:
            return

        def trabalho() -> None:
            from vision.painel.modelo import ler_amostras

            for papel, caminho in self.fontes.items():
                try:
                    self._amostras[papel] = ler_amostras(caminho, 20, 1280)
                except (OSError, ValueError, RuntimeError) as erro:
                    print(f"modelo {papel} recusado: {erro}", flush=True)

        self._modelo_thread = threading.Thread(target=trabalho, name="modelo", daemon=True)
        self._modelo_thread.start()

    def concluir_modelos(self, detector: object) -> None:
        if self._modelo_thread is not None:
            self._modelo_thread.join(timeout=180)
        from vision.painel.modelo import caixas_de, de_quadros

        for papel, quadros in list(self._amostras.items()):
            if papel in self.modelos:
                continue
            try:
                self.modelos[papel] = de_quadros(quadros, lambda imagem, det=detector: caixas_de(det, imagem))
                print(f"modelo {papel} pronto", flush=True)
            except (OSError, ValueError, RuntimeError) as erro:
                print(f"modelo {papel} recusado: {erro}", flush=True)


def _resposta(status: int, body: bytes, content_type: str, extra: tuple[tuple[str, str], ...] = ()) -> object:
    from websockets.datastructures import Headers
    from websockets.http11 import Response

    codigo = HTTPStatus(status)
    headers = Headers(
        [
            ("Date", email.utils.formatdate(usegmt=True)),
            ("Connection", "close"),
            ("Content-Length", str(len(body))),
            ("Content-Type", content_type),
            ("Cache-Control", "no-store"),
            *extra,
        ]
    )
    return Response(codigo.value, codigo.phrase, headers, body)


class Servico:
    def __init__(
        self,
        lugar: Lugar,
        estado: EstadoPainel,
        host: str,
        porta: int,
        midia: Midia | None = None,
    ) -> None:
        self.lugar = lugar
        self.estado = estado
        self.host = normalizar_host(host)
        self.porta = porta
        self._clientes: set[object] = set()
        self._loop = asyncio.new_event_loop()
        self._pronto = threading.Event()
        self._erro: BaseException | None = None
        self.midia = midia
        self._thread = threading.Thread(target=self._rodar, name="painel", daemon=True)
        self._servidor: object | None = None
        self._tarefa: asyncio.Task[None] | None = None

    def iniciar(self) -> None:
        self._thread.start()
        if not self._pronto.wait(5):
            raise TimeoutError("o painel não abriu a porta")
        if self._erro is not None:
            raise self._erro

    def _rodar(self) -> None:
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._subir())
        except BaseException as erro:
            self._erro = erro
            self._pronto.set()
            if not self._loop.is_closed():
                self._loop.close()
            return
        self._pronto.set()
        try:
            self._loop.run_forever()
        finally:
            pendentes = [tarefa for tarefa in asyncio.all_tasks(self._loop) if not tarefa.done()]
            for tarefa in pendentes:
                tarefa.cancel()
            if pendentes:
                self._loop.run_until_complete(asyncio.gather(*pendentes, return_exceptions=True))
            self._loop.close()

    async def _subir(self) -> None:
        import websockets

        self._servidor = await websockets.serve(
            self._receber,
            self.host,
            self.porta,
            process_request=self._http,
            compression=None,
            max_size=8_000_000,
            ping_interval=20,
            ping_timeout=20,
        )
        soquetes = self._servidor.sockets
        if not soquetes:
            raise RuntimeError("painel sem soquete")
        self.porta = soquetes[0].getsockname()[1]
        self._tarefa = self._loop.create_task(self._emitir())

    async def _http(self, conexao: object, pedido: object) -> object | None:
        bruto = unquote(str(getattr(pedido, "path", "/")))
        caminho, _, consulta = bruto.partition("?")
        parametros = parse_qs(consulta)
        if caminho == "/":
            resposta = conexao.respond(200, _PAGINA)
            resposta.headers["Content-Type"] = "text/html; charset=utf-8"
            return resposta
        if caminho == "/estado":
            resposta = conexao.respond(200, json.dumps(self.estado.como_dict(), ensure_ascii=False))
            resposta.headers["Content-Type"] = "application/json"
            return resposta
        if caminho == "/modelo":
            return _resposta(
                200,
                json.dumps(self._ficha_modelo(), ensure_ascii=False).encode(),
                "application/json; charset=utf-8",
            )
        if caminho.startswith("/modelo/"):
            return self._modelo(caminho[len("/modelo/") :])
        if caminho == "/fontes":
            return _resposta(
                200,
                json.dumps(self._ficha_fontes(), ensure_ascii=False).encode(),
                "application/json; charset=utf-8",
            )
        if caminho == "/gravacoes":
            if self.midia is None:
                corpo: list[dict[str, object]] = []
            else:
                corpo = await asyncio.to_thread(listar_videos, self.midia.gravacoes)
            return _resposta(
                200,
                json.dumps(corpo, ensure_ascii=False).encode(),
                "application/json; charset=utf-8",
            )
        if caminho == "/indicadores":
            consulta_fn = self.midia.indicadores if self.midia is not None else None
            dados = vazio() if consulta_fn is None else consulta_fn()
            return _resposta(
                200,
                json.dumps(dados, ensure_ascii=False).encode(),
                "application/json; charset=utf-8",
            )
        if caminho == "/linha-do-tempo":
            from vision.painel.linha_tempo import vazio as linha_vazia

            linha = self.midia.linha_tempo if self.midia is not None else None
            hora = (parametros.get("hora") or [None])[0]
            quadros = linha_vazia() if linha is None else await asyncio.to_thread(linha, hora)
            return _resposta(
                200,
                json.dumps(quadros, ensure_ascii=False).encode(),
                "application/json; charset=utf-8",
            )
        if caminho.startswith("/fonte/"):
            return await asyncio.to_thread(self._fonte, caminho[len("/fonte/") :], pedido)
        if caminho.startswith("/gravacoes/"):
            return await asyncio.to_thread(self._arquivo, "gravacoes", caminho[len("/gravacoes/") :], pedido, (".mp4",))
        if caminho.startswith("/fotos/"):
            return await asyncio.to_thread(
                self._arquivo, "fotos", caminho[len("/fotos/") :], pedido, (".png", ".jpg", ".jpeg")
            )
        if caminho.startswith("/transito/"):
            return await asyncio.to_thread(self._transito, caminho[len("/transito/") :])
        if caminho == "/ao-vivo":
            return None
        return conexao.respond(404, "não encontrado")

    def _arquivo(self, tipo: str, relativo: str, pedido: object, sufixos: tuple[str, ...]) -> object:
        if self.midia is None:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        pasta = self.midia.gravacoes if tipo == "gravacoes" else self.midia.fotos
        caminho = abrir_seguro(pasta, relativo, sufixos)
        if caminho is None:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        return self._entregar(caminho, pedido)

    def _ficha_modelo(self) -> dict[str, object]:
        if self.midia is None:
            return {"pronto": False, "cenas": []}
        cenas = []
        for papel in ("ida", "volta"):
            placa = self.midia.modelos.get(papel)
            if placa is None:
                continue
            cenas.append(
                {
                    "papel": papel,
                    "horizonte": round(float(placa.horizonte), 3),
                    "largura": int(placa.largura),
                    "altura": int(placa.altura),
                    "chao": placa.chao or {},
                }
            )
        return {"pronto": bool(cenas), "cenas": cenas}

    def _modelo(self, papel: str) -> object:
        if self.midia is None or papel not in {"ida", "volta"}:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        placa = self.midia.modelos.get(papel)
        if placa is None:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        return _resposta(200, placa.jpeg, "image/jpeg")

    def _ficha_fontes(self) -> list[dict[str, object]]:
        if self.midia is None:
            return []
        ficha: list[dict[str, object]] = []
        for papel in ("ida", "volta"):
            caminho = self.midia.fontes.get(papel)
            if caminho is None or not caminho.is_file():
                continue
            duracao, fps = self._medir(papel, caminho)
            ficha.append({"papel": papel, "duracao_s": round(duracao, 3), "fps": round(fps, 3)})
        return ficha

    def _medir(self, papel: str, caminho: Path) -> tuple[float, float]:
        guardado = self.midia._medidas.get(papel) if self.midia is not None else None
        if guardado is not None:
            return guardado
        from vision.sources.ffmpeg import medir_arquivo

        medida = medir_arquivo(caminho)
        if self.midia is not None:
            self.midia._medidas[papel] = medida
        return medida

    def _fonte(self, papel: str, pedido: object) -> object:
        if self.midia is None or papel not in {"ida", "volta"}:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        caminho = self.midia.fontes.get(papel)
        if caminho is None or not caminho.is_file():
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        return self._entregar(caminho.resolve(), pedido)

    def _entregar(self, caminho: Path, pedido: object) -> object:
        tamanho = caminho.stat().st_size
        cabecalhos = getattr(pedido, "headers", None)
        faixa = None
        if cabecalhos is not None and "Range" in cabecalhos:
            faixa = cabecalhos["Range"]
        try:
            intervalo = recorte(tamanho, faixa)
        except ValueError:
            return _resposta(
                416,
                b"",
                "application/octet-stream",
                (("Content-Range", f"bytes */{tamanho}"),),
            )
        inicio, fim, tamanho, corpo = ler_faixa(caminho, intervalo)
        if caminho.suffix == ".mp4":
            tipo_midia = "video/mp4"
        elif caminho.suffix == ".png":
            tipo_midia = "image/png"
        else:
            tipo_midia = "image/jpeg"
        if intervalo is None:
            return _resposta(200, corpo, tipo_midia, (("Accept-Ranges", "bytes"),))
        return _resposta(
            206,
            corpo,
            tipo_midia,
            (
                ("Accept-Ranges", "bytes"),
                ("Content-Range", f"bytes {inicio}-{fim - 1}/{tamanho}"),
            ),
        )

    def _transito(self, relativo: str) -> object:
        if self.midia is None or self.midia.chave is None:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        caminho = abrir_seguro(self.midia.fotos, relativo, (".png",))
        if caminho is None:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        from vision.storage.selo import carregar_chave, decifrar, ler_selo

        selo = ler_selo(caminho)
        if selo is None:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        try:
            dados = decifrar(selo, carregar_chave(self.midia.chave))
        except ValueError:
            return _resposta(404, "não encontrado".encode(), "text/plain; charset=utf-8")
        return _resposta(
            200,
            json.dumps(dados, ensure_ascii=False).encode(),
            "application/json; charset=utf-8",
        )

    async def _receber(self, conexao: object) -> None:
        self._clientes.add(conexao)
        self.estado.definir(clientes=len(self._clientes))
        try:
            async for cru in conexao:
                try:
                    dados = json.loads(cru)
                except json.JSONDecodeError:
                    continue
                if "atraso_ms" in dados:
                    self.estado.anotar_atraso(float(dados["atraso_ms"]))
        finally:
            self._clientes.discard(conexao)
            self.estado.definir(clientes=len(self._clientes))

    async def _emitir(self) -> None:
        while True:
            vista = await asyncio.to_thread(self.lugar.pegar, 0.3)
            if not isinstance(vista, Vista):
                continue
            texto = mensagem(vista)
            for conexao in list(self._clientes):
                try:
                    await asyncio.wait_for(conexao.send(texto), timeout=0.3)
                except Exception:
                    self._clientes.discard(conexao)
            self.estado.definir(clientes=len(self._clientes))

    def fechar(self) -> None:
        if self._loop.is_running():
            futuro = asyncio.run_coroutine_threadsafe(self._encerrar(), self._loop)
            try:
                futuro.result(timeout=2)
            except Exception:
                pass
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=2)

    async def _encerrar(self) -> None:
        if self._tarefa is not None:
            self._tarefa.cancel()
            try:
                await self._tarefa
            except asyncio.CancelledError:
                pass
        servidor = self._servidor
        if servidor is not None:
            servidor.close()
            await servidor.wait_closed()
