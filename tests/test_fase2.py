"""Lógica sem modelo: borrão, banco, quadro do painel e a página."""

import asyncio
import base64
import json
import sqlite3
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.ao_vivo import executar  # noqa: E402
from vision.painel.rede import enderecos_da_casa, normalizar_host  # noqa: E402
from vision.instalacao import da_cena  # noqa: E402
from vision.storage.cota import COTA_PADRAO, liberar  # noqa: E402
from vision.detection.tipos import Caixa  # noqa: E402
from vision.painel.estado import EstadoPainel  # noqa: E402
from vision.painel.servir import Servico  # noqa: E402
from vision.painel.vista import mensagem, montar  # noqa: E402
from vision.privacy.cabeca import ErroAnonimizacao, borrar_cabecas  # noqa: E402
from vision.slot import Lugar  # noqa: E402
from vision.storage.registro import Registro, inicio_do_dia  # noqa: E402
from vision.tracking.trilha import Trilha  # noqa: E402
from vision.zones.linha import Cruzamento  # noqa: E402


def _imagem(largura: int, altura: int) -> bytes:
    pixels = bytearray(largura * altura * 3)
    for y in range(altura):
        for x in range(largura):
            i = (y * largura + x) * 3
            pixels[i] = (x * 3) % 256
            pixels[i + 1] = (y * 5) % 256
            pixels[i + 2] = (x + y) % 256
    return bytes(pixels)


def _pixel(imagem: bytes, largura: int, x: int, y: int) -> bytes:
    i = (y * largura + x) * 3
    return imagem[i : i + 3]


class TestBorrao(unittest.TestCase):
    def test_cabeca_muda_e_o_corpo_fica(self) -> None:
        largura, altura = 80, 60
        original = _imagem(largura, altura)
        saida = borrar_cabecas(original, largura, altura, [Caixa(10, 10, 50, 50)])
        self.assertEqual(len(saida), len(original))
        self.assertNotEqual(_pixel(saida, largura, 30, 12), _pixel(original, largura, 30, 12))
        self.assertEqual(_pixel(saida, largura, 30, 40), _pixel(original, largura, 30, 40))
        self.assertEqual(_pixel(saida, largura, 2, 2), _pixel(original, largura, 2, 2))

    def test_sem_pessoa_a_imagem_permanece(self) -> None:
        original = _imagem(20, 12)
        self.assertEqual(borrar_cabecas(original, 20, 12, []), original)

    def test_o_mosaico_continua_visivel_depois_de_encolher(self) -> None:
        from vision.privacy.cabeca import bloco_para_saida

        self.assertEqual(bloco_para_saida(3840, 960), 48)
        self.assertEqual(bloco_para_saida(320, 960), 12)
        largura, altura = 80, 40
        original = _imagem(largura, altura)
        saida = borrar_cabecas(
            original, largura, altura, [Caixa(10, 4, 50, 36)], bloco=bloco_para_saida(largura, 20)
        )
        self.assertEqual(_pixel(saida, largura, 12, 6), _pixel(saida, largura, 28, 14))
        self.assertEqual(_pixel(saida, largura, 30, 30), _pixel(original, largura, 30, 30))

    def test_caixa_sem_area_recusa(self) -> None:
        with self.assertRaises(ErroAnonimizacao):
            borrar_cabecas(_imagem(20, 12), 20, 12, [Caixa(10, 10, 10, 20)])


class TestRegistro(unittest.TestCase):
    def test_evento_sem_foto_e_sem_atributo(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "vision.sqlite"
            registro = Registro(caminho)
            quando = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)
            registro.gravar("rua", Cruzamento(7, "pessoa", "faixa", "direita", 1.5), quando)
            fuso = ZoneInfo("America/Sao_Paulo")
            self.assertEqual(registro.totais("rua", inicio_do_dia(fuso, quando)), (("pessoa · direita", 1),))
            recente = registro.recentes("rua", 5, fuso)[0]
            self.assertEqual(recente[0], "12:00:00")
            self.assertEqual(recente[4], "indefinido")
            self.assertEqual(recente[5], "indefinido")
            with sqlite3.connect(caminho) as conexao:
                foto = conexao.execute("SELECT foto FROM passagem").fetchone()
            self.assertIsNone(foto[0])
            registro.gravar("ida", Cruzamento(1, "pessoa", "calcadao", "ida", 2.0), quando)
            registro.gravar("ida", Cruzamento(1, "pessoa", "calcadao", "volta", 3.0), quando)
            registro.gravar("ida", Cruzamento(2, "pessoa", "calcadao", "ida", 4.0), quando)
            registro.gravar("volta", Cruzamento(1, "pessoa", "calcadao", "volta", 5.0), quando)
            self.assertEqual(registro.pessoas_mapeadas(inicio_do_dia(fuso, quando)), (2, 1, 4))
            registro.fechar()


class TestLugar(unittest.TestCase):
    def test_o_valor_novo_descarta_o_antigo(self) -> None:
        lugar = Lugar()
        lugar.publicar("antigo")
        lugar.publicar("novo")
        self.assertEqual(lugar.descartados, 1)
        self.assertEqual(lugar.pegar(0.1), "novo")


class TestVista(unittest.TestCase):
    def test_jpeg_nao_e_o_quadro_e_a_caixa_acompanha_a_escala(self) -> None:
        imagem = _imagem(200, 100)
        trilha = Trilha(4, "pessoa", 0.8, Caixa(100, 10, 140, 80), ((110.0, 40.0),))
        vista = montar(
            imagem, 200, 100, time.perf_counter(), "rua", [trilha], [], (), (), 1.5, largura_max=100
        )
        self.assertEqual(vista.largura, 100)
        self.assertEqual(vista.altura, 50)
        self.assertAlmostEqual(vista.caixas[0].x1, 50)
        self.assertEqual(vista.caixas[0].categoria, "pessoa")
        self.assertNotEqual(vista.jpeg, imagem)
        self.assertTrue(vista.jpeg.startswith(b"\xff\xd8"))
        carga = json.loads(mensagem(vista))
        self.assertNotIn("imagem", carga)
        self.assertEqual(carga["caixas"][0]["categoria"], "pessoa")
        self.assertEqual(carga["caixas"][0]["rotulo"], "pessoa")
        self.assertLess(len(base64.b64decode(carga["jpeg"])), len(imagem))

    def test_o_mapa_separa_pessoa_veiculo_e_animal(self) -> None:
        from vision.detection.tipos import (
            ANIMAIS,
            CLASSES_COCO_INGLES,
            NOME_POR_ID,
            VEICULOS,
            categoria_de,
            classes_conhecidas,
        )

        self.assertEqual(categoria_de("carro"), "veiculo")
        self.assertEqual(categoria_de("cachorro"), "animal")
        self.assertEqual(categoria_de("banco"), "objeto")
        self.assertIn("pessoa", classes_conhecidas())
        self.assertTrue(VEICULOS <= classes_conhecidas())
        self.assertTrue(ANIMAIS <= classes_conhecidas())
        self.assertEqual(set(NOME_POR_ID), set(CLASSES_COCO_INGLES))
        self.assertEqual(len(classes_conhecidas()), 80)
        imagem = _imagem(200, 120)
        trilhas = [
            Trilha(4, "pessoa", 0.8, Caixa(100, 10, 140, 40), ()),
            Trilha(5, "cachorro", 0.7, Caixa(10, 50, 40, 90), ()),
            Trilha(6, "carro", 0.9, Caixa(40, 70, 90, 110), ()),
        ]
        vista = montar(imagem, 200, 120, time.perf_counter(), "rua", trilhas, [], (), (), 1, largura_max=100)
        por_id = {caixa.id: caixa for caixa in vista.caixas}
        self.assertEqual(por_id[5].categoria, "animal")
        self.assertEqual(por_id[5].rotulo, "cachorro")
        self.assertEqual(por_id[6].categoria, "veiculo")
        self.assertEqual(por_id[6].rotulo, "carro")
        carga = json.loads(mensagem(vista))
        self.assertIn("mapa", carga)
        self.assertEqual(carga["mapa"]["comprimento_m"], 18)
        self.assertEqual(carga["mapa"]["formato"], "calcadao")

    def test_as_duas_cameras_entram_no_mesmo_chao(self) -> None:
        from vision.painel.chao import COMPRIMENTO_M, RECUO_M, pinos_de, texto_juncao
        from vision.painel.vista import combinar, com_mapa

        ida = Trilha(1, "pessoa", 0.9, Caixa(80, 40, 120, 200), ((100, 180), (100, 80)))
        volta = Trilha(2, "pessoa", 0.8, Caixa(80, 40, 120, 200), ((100, 180), (100, 80)))
        longe = Trilha(3, "pessoa", 0.7, Caixa(70, 0, 110, 0), ((90, 20), (90, 4)))
        pinos_ida = pinos_de([ida], 200, 200, "ida", "ida")
        pinos_volta = pinos_de([volta], 200, 200, "volta", "volta")
        pinos_longe = pinos_de([longe], 200, 200, "ida", "ida")
        self.assertLess(pinos_ida[0].z, 8)
        self.assertGreater(pinos_volta[0].z, COMPRIMENTO_M - 4)
        self.assertAlmostEqual(pinos_longe[0].z, COMPRIMENTO_M - RECUO_M, delta=0.05)
        self.assertEqual(pinos_ida[0].sentido, "ida")
        self.assertEqual(pinos_volta[0].sentido, "volta")
        texto = texto_juncao(pinos_ida + pinos_volta)
        self.assertIn("1 pessoa no sentido ida", texto)
        self.assertIn("1 pessoa no sentido volta", texto)
        self.assertIn("Não identifica", texto)
        self.assertIn("18 m", texto)
        base = montar(_imagem(40, 20), 40, 20, time.perf_counter(), "ida", [ida], [], (), (), 1, largura_max=40)
        outra = montar(_imagem(40, 20), 40, 20, time.perf_counter(), "volta", [volta], [], (), (), 1, largura_max=40)
        junto = combinar([com_mapa(base, pinos_ida, "ida"), com_mapa(outra, pinos_volta, "volta")])
        carga = json.loads(mensagem(junto))
        self.assertEqual(len(carga["cameras"]), 2)
        self.assertEqual({item["papel"] for item in carga["cameras"]}, {"ida", "volta"})
        self.assertEqual(len(carga["mapa"]["objetos"]), 2)
        self.assertEqual(carga["mapa"]["resumo"], {"ida": 1, "volta": 1})
        self.assertEqual(carga["mapa"]["objetos"][0]["raio"], 0.28)
        self.assertEqual(carga["cameras"][0]["caixas"][0]["id"], 1)
        self.assertEqual(carga["cameras"][1]["caixas"][0]["id"], 2)
        self.assertIn("linhas", carga["cameras"][0])
        self.assertLess(carga["mapa"]["passeio_b"], carga["mapa"]["rua_a"])
        self.assertLess(carga["mapa"]["rua_b"], carga["mapa"]["palmeira_a"])

    def test_pessoa_fica_no_passeio_e_carro_na_rua(self) -> None:
        from vision.painel.chao import MAR_B, PASSEIO_A, PASSEIO_B, RUA_A, RUA_B, pinos_de

        pessoa = pinos_de(
            [Trilha(1, "pessoa", 0.9, Caixa(80, 40, 120, 200), ((100, 180), (100, 80)))],
            200,
            200,
            "ida",
            "ida",
        )[0]
        carro = pinos_de(
            [Trilha(2, "carro", 0.8, Caixa(80, 40, 120, 160), ((100, 140), (100, 80)))],
            200,
            200,
            "ida",
            "ida",
        )[0]
        barco = pinos_de(
            [Trilha(3, "barco", 0.7, Caixa(10, 10, 40, 30), ((20, 20), (20, 12)))],
            200,
            200,
            "ida",
            "ida",
        )[0]
        self.assertGreater(pessoa.x, PASSEIO_A)
        self.assertLess(pessoa.x, PASSEIO_B)
        self.assertAlmostEqual(pessoa.u, 0.5)
        self.assertAlmostEqual(pessoa.v, 1.0)
        self.assertGreater(carro.x, RUA_A)
        self.assertLess(carro.x, RUA_B)
        self.assertLess(barco.x, MAR_B)
        from vision.painel.chao import encaixar_x

        self.assertEqual(encaixar_x(pessoa.x, "pessoa"), pessoa.x)
        self.assertGreater(encaixar_x(1.5, "pessoa"), PASSEIO_A)
        self.assertLess(encaixar_x(1.5, "pessoa"), PASSEIO_B)
        self.assertGreater(encaixar_x(-2.0, "carro"), RUA_A)
        self.assertLess(encaixar_x(-2.0, "carro"), RUA_B)


class TestPainel(unittest.TestCase):
    def test_pagina_local_e_um_quadro(self) -> None:
        lugar = Lugar()
        estado = EstadoPainel()
        estado.definir(carregando=False, camera="rua")
        servico = Servico(lugar, estado, "127.0.0.1", 0)
        servico.iniciar()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{servico.porta}/") as resposta:
                html = resposta.read().decode()
            self.assertIn('id="latencia"', html)
            self.assertIn('id="mapa"', html)
            self.assertIn("Mapeamento", html)
            self.assertIn("Câmera Entrada", html)
            self.assertIn("Mapeamento entrada", html)
            self.assertIn("Mapeamento saída", html)
            self.assertIn("aplicarInstante", html)
            self.assertIn("xNaVia", html)
            self.assertIn('id="nota-via"', html)
            self.assertIn('id="linha-unica"', html)
            self.assertIn(">Data e hora<", html)
            self.assertIn(">Entrada<", html)
            self.assertIn(">Saída<", html)
            self.assertIn('id="cena-volta"', html)
            self.assertIn('id="tabela-mapa"', html)
            self.assertIn('id="objetos"', html)
            self.assertIn('id="ocultar-registros"', html)
            self.assertIn('id="faixa-tempo"', html)
            self.assertIn('id="reproduzir-hora"', html)
            self.assertIn("quadro mais parado", html)
            self.assertIn("/modelo", html)
            self.assertIn("desenharCruzamento", html)
            self.assertIn("desenharLeitura", html)
            self.assertIn("desenharAvatar", html)
            self.assertIn('id="vista-perspectiva"', html)
            self.assertIn('id="vista-cima"', html)
            self.assertIn(">De cima<", html)
            self.assertIn('id="faixa-recortes"', html)
            self.assertIn("rosto visível", html)
            self.assertIn("/linha-do-tempo", html)
            self.assertNotIn('id="juncao"', html)
            self.assertNotIn("strokeRect", html)
            self.assertNotIn("cdn.", html)
            self.assertNotIn("http://", html)
            with urllib.request.urlopen(f"http://127.0.0.1:{servico.porta}/estado") as resposta:
                corpo = json.loads(resposta.read().decode())
            self.assertFalse(corpo["gravando"])
            self.assertEqual(corpo["camera"], "rua")
            vista = montar(
                _imagem(32, 18), 32, 18, time.perf_counter(), "rua", [], [], (), (), 0, largura_max=32
            )

            async def receber() -> str:
                import websockets

                async with websockets.connect(f"ws://127.0.0.1:{servico.porta}/ao-vivo") as conexao:
                    lugar.publicar(vista)
                    return await asyncio.wait_for(conexao.recv(), 2)

            carga = json.loads(asyncio.run(receber()))
            self.assertEqual(carga["tipo"], "quadro")
            self.assertTrue(carga["jpeg"])
            self.assertNotIn("imagem", carga)
        finally:
            servico.fechar()

    def test_nao_abre_fora_da_casa(self) -> None:
        with self.assertRaises(ValueError):
            executar(
                Path("ausente"),
                {},
                banco=Path("ausente.sqlite"),
                fuso_nome="America/Sao_Paulo",
                host="8.8.8.8",
                porta=9,
                largura_max=32,
            )


class TestCasa(unittest.TestCase):
    def test_host_da_rede_e_o_da_maquina(self) -> None:
        self.assertEqual(normalizar_host("0.0.0.0"), "0.0.0.0")
        self.assertEqual(normalizar_host("localhost"), "127.0.0.1")
        with self.assertRaises(ValueError):
            normalizar_host("8.8.8.8")
        for ip in enderecos_da_casa():
            self.assertFalse(ip.startswith("127."))

    def test_altura_padrao_e_ajustavel(self) -> None:
        instalacao = da_cena({})
        self.assertEqual(instalacao.altura_m, 4)
        self.assertEqual(instalacao.ajuste, "automatico")
        self.assertEqual(da_cena({"altura_m": 3.5, "ajuste": "fixo"}).altura_m, 3.5)

    def test_cota_apaga_a_midia_mais_antiga(self) -> None:
        import os

        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            fotos = raiz / "snapshots"
            fotos.mkdir()
            velho = fotos / "velho.jpg"
            novo = fotos / "novo.jpg"
            velho.write_bytes(b"a" * 50)
            novo.write_bytes(b"b" * 50)
            agora = time.time()
            os.utime(velho, (agora - 100, agora - 100))
            os.utime(novo, (agora, agora))
            apagados = liberar(raiz, cota=60)
            self.assertEqual(apagados, (velho,))
            self.assertFalse(velho.exists())
            self.assertTrue(novo.exists())
            self.assertEqual(COTA_PADRAO, 100 * 1024**3)


class TestVia(unittest.TestCase):
    def test_objeto_parado_curva_a_via_e_pessoa_nao(self) -> None:
        from dataclasses import replace

        from vision.painel.curva import CENTRO_PASSEIO, Via, x_do_eixo

        via = Via()
        perto = Trilha(1, "banco", 0.9, Caixa(60, 160, 100, 190), ((80, 190), (82, 188)))
        meio = Trilha(2, "banco", 0.9, Caixa(140, 120, 180, 150), ((160, 150), (161, 148)))
        longe = Trilha(6, "vaso_planta", 0.8, Caixa(70, 90, 110, 120), ((90, 120), (91, 118)))
        pessoa = Trilha(3, "pessoa", 0.9, Caixa(10, 10, 40, 180), ((20, 180), (90, 30)))
        carro = Trilha(4, "carro", 0.9, Caixa(0, 40, 40, 160), tuple((x, 150) for x in range(0, 80, 10)))
        for _ in range(3):
            via.observar([perto, meio, longe, pessoa, carro], 200, 200, "ida")
        eixo = via.eixo()
        for _z, x in eixo:
            self.assertLess(abs(x - CENTRO_PASSEIO), 2.3)
        for (z0, x0), (z1, x1) in zip(eixo, eixo[1:]):
            self.assertLess(abs(x1 - x0), 0.4 * max(0.2, z1 - z0) + 0.05)
        reta = Via()
        alinhado = Trilha(5, "banco", 0.9, Caixa(85, 80, 105, 110), ((95, 110), (96, 108)))
        fundo = Trilha(7, "vaso_planta", 0.8, Caixa(80, 90, 100, 120), ((90, 120), (91, 118)))
        for _ in range(3):
            reta.observar([perto, alinhado, fundo], 200, 200, "ida")
        for _z, x in reta.eixo():
            self.assertLess(abs(x - CENTRO_PASSEIO), 2.3)
        vazia = Via()
        for _ in range(4):
            vazia.observar([pessoa, carro], 200, 200, "ida")
        self.assertEqual(vazia.eixo(), [])
        vista = replace(
            montar(_imagem(40, 20), 40, 20, time.perf_counter(), "ida", [], [], (), (), 1, largura_max=40),
            via=tuple(eixo),
        )
        carga = json.loads(mensagem(vista))
        self.assertIn("via", carga["mapa"])
        if eixo:
            self.assertGreaterEqual(len(carga["mapa"]["via"]), 2)
            self.assertIn("x", carga["mapa"]["via"][0])


class TestModelo(unittest.TestCase):
    def test_quadro_parado_perde_quem_passou(self) -> None:
        import numpy as np

        from vision.painel.modelo import horizonte_de, indice_menos_movido, retirar_ocupados

        base = np.zeros((40, 60, 3), dtype=np.uint8)
        base[:, :] = (40, 90, 70)
        base[:16, :] = (180, 200, 220)
        quadros = np.stack([base.copy() for _ in range(5)])
        quadros[2, 20:36, 24:36] = (240, 220, 200)
        quadros[0, :, :] = 10
        quadros[4, :, :] = 250
        self.assertEqual(indice_menos_movido(quadros), 2)
        ocupado = np.zeros((5, 40, 60), dtype=bool)
        ocupado[2, 20:36, 24:36] = True
        limpa = retirar_ocupados(quadros, 2, ocupado)
        self.assertLess(int(limpa[28, 30].max()), 140)
        self.assertEqual(tuple(int(v) for v in limpa[30, 4]), (40, 90, 70))
        quadros[1, 20:36, 24:36] = (240, 220, 200)
        quadros[3, 20:36, 24:36] = (240, 220, 200)
        ocupado[1, 20:36, 24:36] = True
        ocupado[3, 20:36, 24:36] = True
        parada = retirar_ocupados(quadros, 2, ocupado)
        self.assertLess(int(parada[28, 30, 0]), 180)
        self.assertGreater(horizonte_de(base), 0.25)
        self.assertLess(horizonte_de(base), 0.55)

    def test_rota_entrega_jpeg_da_cena(self) -> None:
        from vision.painel.modelo import Placa
        from vision.painel.servir import Midia

        midia = Midia(Path("."), Path("."))
        midia.modelos["ida"] = Placa(jpeg=b"\xff\xd8\xff\xd9", largura=8, altura=4, horizonte=0.41)
        servico = Servico(Lugar(), EstadoPainel(), "127.0.0.1", 0, midia)
        servico.iniciar()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{servico.porta}/modelo") as resposta:
                dados = json.loads(resposta.read().decode())
            self.assertTrue(dados["pronto"])
            self.assertEqual(dados["cenas"][0]["papel"], "ida")
            self.assertEqual(dados["cenas"][0]["horizonte"], 0.41)
            self.assertEqual(dados["cenas"][0]["chao"], {})
            with urllib.request.urlopen(f"http://127.0.0.1:{servico.porta}/modelo/ida") as resposta:
                self.assertEqual(resposta.headers.get_content_type(), "image/jpeg")
                self.assertTrue(resposta.read().startswith(b"\xff\xd8"))
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(f"http://127.0.0.1:{servico.porta}/modelo/volta")
        finally:
            servico.fechar()


class TestCruzamento(unittest.TestCase):
    def _chao(self, fills, horizonte=0.4, zebra=None, farois=None):
        import numpy as np

        from vision.painel.cruzamento import _imagem_mundo, ler

        altura, largura = 180, 320
        imagem = np.full((altura, largura, 3), (186, 176, 160), dtype=np.uint8)
        imagem[: int(horizonte * altura) + 1] = (170, 205, 225)
        for y in range(int(horizonte * altura) + 1, altura):
            v = (y + 0.5) / altura
            for x in range(largura):
                u = (x + 0.5) / largura
                mundo_x, mundo_z = _imagem_mundo(u, v, horizonte)
                for x0, x1, z0, z1, cor in fills:
                    if x0 <= mundo_x <= x1 and z0 <= mundo_z <= z1:
                        imagem[y, x] = cor
                if zebra and zebra(mundo_x, mundo_z):
                    imagem[y, x] = (245, 245, 240)
        return ler(imagem, horizonte, farois or [])

    def test_rua_reta_nao_inventa_faixa(self) -> None:
        chao = self._chao([(-1.2, 2.2, 1.2, 16.8, (60, 64, 70))])
        self.assertEqual(len(chao["ruas"]), 1)
        self.assertEqual(chao["eixos"][0]["sentido"], "z")
        self.assertEqual(chao["travessias"], [])
        self.assertEqual(chao["farois"], [])

    def test_cruzamento_mostra_as_duas_ruas(self) -> None:
        chao = self._chao(
            [(-1.0, 1.6, 1.2, 16.8, (55, 58, 64)), (-7.2, 7.2, 7.0, 10.5, (55, 58, 64))]
        )
        self.assertEqual(len(chao["ruas"]), 2)
        self.assertEqual({item["sentido"] for item in chao["eixos"]}, {"z", "x"})
        self.assertEqual(chao["travessias"], [])

    def test_vista_de_cima_le_calcada_poste_arvore_e_faixa(self) -> None:
        import numpy as np

        from vision.painel.cruzamento import ler

        altura, largura = 200, 360
        imagem = np.full((altura, largura, 3), (40, 80, 30), dtype=np.uint8)
        imagem[:, 140:220] = (160, 158, 150)
        imagem[90:130, :200] = (160, 158, 150)
        imagem[:, 112:140] = (210, 190, 155)
        imagem[:, 220:248] = (210, 190, 155)
        for x in range(150, 214, 8):
            imagem[40:88, x : x + 4] = (250, 250, 250)
        imagem[38:41, 133:136] = (255, 255, 255)
        imagem[98:101, 133:136] = (255, 255, 255)
        imagem[48:51, 222:225] = (255, 255, 255)
        imagem[20:38, 24:42] = (18, 22, 12)
        chao = ler(imagem, 0.4)
        self.assertEqual(chao["vista"], "planta")
        self.assertGreaterEqual(chao["bracos"], 2)
        self.assertGreaterEqual(len(chao["calcadas"]), 1)
        self.assertEqual(len(chao["travessias"]), 1)
        self.assertGreaterEqual(len(chao["postes"]), 1)
        self.assertGreaterEqual(len(chao["arvores"]), 1)

    def test_listra_vira_faixa_e_farol_sai_da_pista(self) -> None:
        chao = self._chao(
            [(-1.2, 2.2, 1.2, 16.8, (60, 64, 70))],
            zebra=lambda x, z: -1.2 <= x <= 2.2 and 8 <= z <= 10.4 and int((x + 1.2) / 0.4) % 2 == 0,
            farois=[(0.5, 0.7)],
        )
        self.assertEqual(len(chao["travessias"]), 1)
        self.assertEqual(chao["travessias"][0]["barras"], "z")
        self.assertTrue(chao["farois"][0]["x"] <= -1.2 or chao["farois"][0]["x"] >= 2.2)


if __name__ == "__main__":
    unittest.main()
