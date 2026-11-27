"""Foto no evento, segmento de vídeo e a página que os entrega."""

import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.painel.estado import EstadoPainel  # noqa: E402
from vision.painel.midia import abrir_seguro, limitar_faixa, recorte  # noqa: E402
from vision.painel.servir import Midia, Servico  # noqa: E402
from vision.privacy.cabeca import borrar_cabecas  # noqa: E402
from vision.detection.tipos import Caixa  # noqa: E402
from vision.slot import Lugar  # noqa: E402
from vision.sources.ffmpeg import achar_binario  # noqa: E402
from vision.storage.foto import salvar  # noqa: E402
from vision.storage.gravacao import Gravador, comando_de_gravacao  # noqa: E402
from vision.storage.registro import Registro  # noqa: E402
from vision.zones.linha import Cruzamento  # noqa: E402


def _imagem(largura: int, altura: int, valor: int = 40) -> bytes:
    return bytes([valor, 80, 120]) * (largura * altura)


class TestFoto(unittest.TestCase):
    def test_grava_png_com_transito_cifrado(self) -> None:
        from vision.painel.chao import Pino
        from vision.storage.selo import decifrar, ler_selo
        from vision.storage.transito import colecao

        largura, altura = 40, 30
        original = _imagem(largura, altura, 200)
        borrado = borrar_cabecas(original, largura, altura, [Caixa(4, 2, 30, 28)])
        pino = Pino("rua", "ida", 7, "pessoa", "pessoa", "marca-unica-7f3a", 0.91, 1.2, 4.5, 1.7, 0.28, "ida")
        documento = colecao([pino])
        chave = b"k" * 32
        with tempfile.TemporaryDirectory() as pasta:
            nome = salvar(
                borrado,
                largura,
                altura,
                Path(pasta),
                "rua/passagem.png",
                largura_max=32,
                transito=documento,
                chave=chave,
            )
            caminho = Path(pasta) / nome
            bruto = caminho.read_bytes()
            self.assertTrue(bruto.startswith(b"\x89PNG"))
            self.assertNotIn(b"marca-unica-7f3a", bruto)
            self.assertNotIn(b"FeatureCollection", bruto)
            lido = decifrar(ler_selo(caminho) or "", chave)
            self.assertEqual(lido["features"][0]["properties"]["rotulo"], "marca-unica-7f3a")
            with self.assertRaises(ValueError):
                decifrar(ler_selo(caminho) or "", b"x" * 32)
            registro = Registro(Path(pasta) / "vision.sqlite")
            registro.gravar(
                "rua",
                Cruzamento(3, "pessoa", "faixa", "direita", 1.0),
                datetime(2026, 11, 12, 15, 0, tzinfo=timezone.utc),
                foto=nome,
                tamanho_grupo=1,
            )
            with __import__("sqlite3").connect(Path(pasta) / "vision.sqlite") as conexao:
                foto = conexao.execute("SELECT foto FROM passagem").fetchone()[0]
            self.assertEqual(foto, "rua/passagem.png")
            registro.fechar()

    def test_recusa_caminho_fora_da_pasta(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            with self.assertRaises(ValueError):
                salvar(_imagem(8, 8), 8, 8, Path(pasta), "../fora.jpg")


class TestGravacao(unittest.TestCase):
    def test_comando_usa_libx264(self) -> None:
        comando = comando_de_gravacao("ffmpeg", 32, 18, 5, Path("trecho.mp4"))
        self.assertIn("libx264", comando)
        self.assertNotIn("h264_nvenc", comando)
        self.assertNotIn("nvenc", " ".join(comando))

    def test_segmento_chama_a_cota(self) -> None:
        if not achar_binario("ffmpeg"):
            self.skipTest("ffmpeg não está instalado")
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            velho = raiz / "snapshots" / "velho.jpg"
            velho.parent.mkdir()
            velho.write_bytes(b"a" * 80_000)
            agora = time.time()
            os.utime(velho, (agora - 100, agora - 100))
            gravador = Gravador(
                raiz / "recordings",
                raiz,
                "rua",
                fps=5,
                largura_max=32,
                segmento_segundos=30,
                cota=50_000,
            )
            quadro = _imagem(32, 18)
            for indice in range(3):
                gravador.escrever(quadro, 32, 18, indice * 0.2)
            gravador.fechar()
            self.assertFalse(gravador.erro, gravador.erro)
            self.assertEqual(len(gravador.fechados), 1)
            arquivo = gravador.fechados[0].caminho
            self.assertTrue(arquivo.is_file())
            self.assertIn(b"ftyp", arquivo.read_bytes()[:64])
            self.assertTrue(arquivo.with_suffix(".json").is_file())
            self.assertFalse(velho.exists())


class TestEntrega(unittest.TestCase):
    def test_pagina_lista_e_serve_o_video(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            video = raiz / "recordings" / "rua" / "rua-trecho.mp4"
            video.parent.mkdir(parents=True)
            video.write_bytes(b"0123456789abcdef")
            video.with_suffix(".json").write_text(
                json.dumps({"camera": "rua", "inicio": "2026-11-12T15:00:00+00:00", "fim": "2026-11-12T15:00:30+00:00", "quadros": 4}),
                encoding="utf-8",
            )
            lugar = Lugar()
            estado = EstadoPainel()
            estado.definir(carregando=False, camera="rua")
            servico = Servico(lugar, estado, "127.0.0.1", 0, Midia(raiz / "recordings", raiz / "snapshots"))
            servico.iniciar()
            try:
                base = f"http://127.0.0.1:{servico.porta}"
                with urllib.request.urlopen(base + "/") as resposta:
                    html = resposta.read().decode()
                self.assertIn("<video", html)
                self.assertIn('id="fonte-ida"', html)
                self.assertIn('id="tabela-analise"', html)
                self.assertIn(">Elemento<", html)
                self.assertIn('id="lista-videos"', html)
                self.assertIn('id="ind-hora"', html)
                self.assertIn('id="latencia"', html)
                self.assertNotIn("cdn.", html)
                self.assertNotIn("http://", html)
                with urllib.request.urlopen(base + "/gravacoes") as resposta:
                    lista = json.loads(resposta.read().decode())
                self.assertEqual(lista[0]["arquivo"], "rua/rua-trecho.mp4")
                pedido = urllib.request.Request(base + "/gravacoes/rua/rua-trecho.mp4", headers={"Range": "bytes=0-3"})
                with urllib.request.urlopen(pedido) as resposta:
                    self.assertEqual(resposta.status, 206)
                    self.assertEqual(resposta.read(), b"0123")
                    self.assertEqual(resposta.headers["Content-Type"], "video/mp4")
                with self.assertRaises(urllib.error.HTTPError) as erro:
                    urllib.request.urlopen(base + "/gravacoes/../segredo.mp4")
                self.assertEqual(erro.exception.code, 404)
            finally:
                servico.fechar()

    def test_fonte_continua_so_entrega_o_arquivo_da_analise(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            video = raiz / "ida.mp4"
            video.write_bytes(b"0123456789abcdef")
            (raiz / "segredo.mp4").write_bytes(b"segredo-secreto")
            lugar = Lugar()
            estado = EstadoPainel()
            servico = Servico(
                lugar,
                estado,
                "127.0.0.1",
                0,
                Midia(
                    raiz / "recordings",
                    raiz / "snapshots",
                    fontes={"ida": video, "volta": raiz / "ausente.mp4", "outro": video},
                ),
            )
            servico.iniciar()
            try:
                base = f"http://127.0.0.1:{servico.porta}"
                with urllib.request.urlopen(base + "/fontes") as resposta:
                    corpo = resposta.read().decode()
                lista = json.loads(corpo)
                self.assertEqual([item["papel"] for item in lista], ["ida"])
                self.assertNotIn(str(video), corpo)
                self.assertNotIn("segredo", corpo)
                pedido = urllib.request.Request(base + "/fonte/ida", headers={"Range": "bytes=0-3"})
                with urllib.request.urlopen(pedido) as resposta:
                    self.assertEqual(resposta.status, 206)
                    self.assertEqual(resposta.read(), b"0123")
                for endereco in ("/fonte/volta", "/fonte/../segredo.mp4", "/fonte/ida/extra"):
                    with self.assertRaises(urllib.error.HTTPError) as erro:
                        urllib.request.urlopen(base + endereco)
                    self.assertEqual(erro.exception.code, 404)
            finally:
                servico.fechar()

    def test_recorte_e_caminho(self) -> None:
        self.assertEqual(recorte(16, "bytes=0-3"), (0, 4))
        self.assertIsNone(recorte(16, None))
        self.assertEqual(limitar_faixa(0, 100, 100, 8), (0, 8))
        self.assertEqual(limitar_faixa(10, 20, 100, 8), (10, 18))
        self.assertEqual(limitar_faixa(90, 100, 100, 8), (90, 98))
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "rua" / "a.mp4"
            arquivo.parent.mkdir()
            arquivo.write_bytes(b"x")
            self.assertEqual(abrir_seguro(raiz, "rua/a.mp4", (".mp4",)), arquivo.resolve())
            self.assertIsNone(abrir_seguro(raiz, "../a.mp4", (".mp4",)))
            self.assertIsNone(abrir_seguro(raiz, "rua/a.jpg", (".mp4",)))
