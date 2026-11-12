"""PNG cifrado, visor e a cópia espacial. Não fala com o PostgreSQL das portas 5432 e 5433."""

import json
import sys
import tempfile
import unittest
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.painel.chao import Pino  # noqa: E402
from vision.painel.estado import EstadoPainel  # noqa: E402
from vision.painel.servir import Midia, Servico  # noqa: E402
from vision.slot import Lugar  # noqa: E402
from vision.storage.espacial import Espacial, abrir  # noqa: E402
from vision.storage.foto import salvar  # noqa: E402
from vision.storage.transito import colecao  # noqa: E402


def _imagem(largura: int, altura: int) -> bytes:
    return bytes([30, 40, 50]) * (largura * altura)


class TestEspacial(unittest.TestCase):
    def test_recusa_as_portas_do_outro_servico(self) -> None:
        for porta in (5432, 5433):
            with self.assertRaises(ValueError):
                Espacial("127.0.0.1", porta, "vision", "vision", "segredo")
        with self.assertRaises(ValueError):
            abrir(RAIZ / "data", {"espacial_porta": 5432})

    def test_grava_o_ponto_em_postgis(self) -> None:
        from vision.config import carregar

        configuracao = carregar(RAIZ / "config" / "aplicacao.yaml")
        try:
            espacial = abrir(RAIZ / "data", configuracao)
        except Exception as erro:
            self.skipTest(f"cluster espacial indisponível: {erro}")
        if espacial is None:
            self.skipTest("cluster espacial ainda sem senha")
        foto = "teste/nao-permanece.png"
        pino = Pino("teste", "ida", 4, "pessoa", "pessoa", "pessoa", 0.8, 1.5, 6.25, 1.7, 0.28, "ida")
        try:
            quadro = espacial.gravar("teste", datetime(2026, 11, 12, 12, 0, tzinfo=timezone.utc), foto, colecao([pino]))
            self.assertEqual(espacial.pontos(quadro), [(1.5, 6.25)])
            from zoneinfo import ZoneInfo

            from vision.painel.linha_tempo import consultar

            agora = datetime(2026, 11, 12, 12, 30, tzinfo=timezone.utc)
            achados = consultar(ZoneInfo("America/Sao_Paulo"), "09", espacial, (), Path("ausente"), None, agora=agora)
            self.assertEqual(achados["origem"], "espacial")
            self.assertEqual(achados["quadros"][0]["foto"], foto)
            from vision.painel.chao import PASSEIO_A, PASSEIO_B

            objeto = achados["quadros"][0]["objetos"][0]
            self.assertGreater(objeto["x"], PASSEIO_A)
            self.assertLess(objeto["x"], PASSEIO_B)
            self.assertEqual(objeto["z"], 6.25)
            vazio = consultar(ZoneInfo("America/Sao_Paulo"), "10", espacial, (), Path("ausente"), None, agora=agora)
            self.assertEqual(vazio["quadros"], [])
        finally:
            espacial.apagar_foto(foto)
            espacial.fechar()


class TestVisor(unittest.TestCase):
    def test_a_pagina_le_o_png_e_o_outro_lado_nao(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            fotos = raiz / "snapshots"
            chave = raiz / "visor.key"
            pino = Pino("rua", "ida", 3, "pessoa", "pessoa", "pessoa", 0.66, -0.4, 8.0, 1.7, 0.28, "volta")
            from vision.storage.selo import carregar_chave

            salvar(
                _imagem(16, 12),
                16,
                12,
                fotos,
                "rua/quadro.png",
                transito=colecao([pino]),
                chave=carregar_chave(chave),
            )
            servico = Servico(
                Lugar(),
                EstadoPainel(),
                "127.0.0.1",
                0,
                Midia(raiz / "recordings", fotos, chave=chave),
            )
            servico.iniciar()
            try:
                base = f"http://127.0.0.1:{servico.porta}"
                with urllib.request.urlopen(base + "/fotos/rua/quadro.png") as resposta:
                    corpo = resposta.read()
                    self.assertEqual(resposta.headers["Content-Type"], "image/png")
                self.assertTrue(corpo.startswith(b"\x89PNG"))
                self.assertNotIn(b"FeatureCollection", corpo)
                with urllib.request.urlopen(base + "/transito/rua/quadro.png") as resposta:
                    documento = json.loads(resposta.read().decode())
                self.assertEqual(documento["features"][0]["geometry"]["coordinates"], [-0.4, 8.0])
                self.assertEqual(documento["features"][0]["properties"]["sentido"], "volta")
                from zoneinfo import ZoneInfo

                from vision.painel.linha_tempo import consultar

                evento = (
                    "2026-11-12T15:30:00+00:00",
                    "volta",
                    1,
                    None,
                    "pessoa",
                    "calcadao",
                    "rua/quadro.png",
                    "rua",
                )
                lido = consultar(
                    ZoneInfo("America/Sao_Paulo"),
                    "12",
                    None,
                    (evento,),
                    fotos,
                    chave,
                    agora=datetime(2026, 11, 12, 15, 30, tzinfo=timezone.utc),
                )
                self.assertEqual(lido["origem"], "indice")
                self.assertEqual(lido["quadros"][0]["objetos"][0]["z"], 8.0)
                self.assertEqual(lido["quadros"][0]["objetos"][0]["sentido"], "volta")

                def linha(hora: str | None) -> dict[str, object]:
                    return {"hora": hora or "12", "fuso": "America/Sao_Paulo", "origem": "espacial", "total": 1, "quadros": lido["quadros"]}

                servico.fechar()
                outro = Servico(
                    Lugar(),
                    EstadoPainel(),
                    "127.0.0.1",
                    0,
                    Midia(raiz / "recordings", fotos, chave=chave, linha_tempo=linha),
                )
                outro.iniciar()
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{outro.porta}/linha-do-tempo?hora=12") as resposta:
                        corpo = json.loads(resposta.read().decode())
                    self.assertEqual(corpo["quadros"][0]["foto"], "rua/quadro.png")
                    self.assertEqual(corpo["quadros"][0]["objetos"][0]["camera"], "rua")
                finally:
                    outro.fechar()
            finally:
                servico.fechar()
