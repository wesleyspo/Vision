"""Perfil salgados recalculável e indicadores do dia. Sem eixo de sexo ou idade."""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.scoring.indicadores import montar  # noqa: E402
from vision.scoring.perfil import aplicar, carregar_perfil  # noqa: E402
from vision.storage.registro import Registro, inicio_do_dia  # noqa: E402
from vision.zones.linha import Cruzamento  # noqa: E402

FUSO = ZoneInfo("America/Sao_Paulo")


def _chaves(valor: object):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            yield chave
            yield from _chaves(item)
    elif isinstance(valor, list):
        for item in valor:
            yield from _chaves(item)


class TestPerfil(unittest.TestCase):
    def test_a_nota_muda_com_o_yaml_sem_video(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "vision.sqlite"
            registro = Registro(caminho)
            meio_dia = datetime(2026, 11, 12, 15, 0, tzinfo=timezone.utc)
            madrugada = datetime(2026, 11, 12, 6, 0, tzinfo=timezone.utc)
            registro.gravar(
                "rua",
                Cruzamento(1, "pessoa", "faixa", "direita", 1),
                meio_dia,
                velocidade_relativa=0.4,
                parou_na_zona=1,
                tamanho_grupo=1,
            )
            registro.gravar(
                "rua",
                Cruzamento(2, "carro", "via", "esquerda", 2),
                madrugada,
                velocidade_relativa=2.0,
                parou_na_zona=0,
                tamanho_grupo=1,
            )
            perfil = carregar_perfil(RAIZ / "config" / "perfis" / "salgados.yaml")
            self.assertIn("hipótese", perfil.rotulo.lower())
            aplicar(registro, perfil, FUSO, "rua")
            notas = {
                linha[0]: linha[1]
                for linha in __import__("sqlite3").connect(caminho).execute(
                    "SELECT classe, pontuacao_cliente FROM passagem"
                )
            }
            self.assertAlmostEqual(notas["pessoa"], 0.9125)
            self.assertAlmostEqual(notas["carro"], 0.0125)
            outro = Path(pasta) / "so-horario.yaml"
            outro.write_text(
                "nome: salgados\n"
                "rotulo: Hipótese só pelo horário.\n"
                "limiar_lento: 0.6\n"
                "limiar_parada: 0.15\n"
                "fluxo_cheio: 8\n"
                "nota_minima: 0.55\n"
                "horarios:\n"
                "  - inicio: '11:00'\n"
                "    fim: '14:30'\n"
                "pesos:\n"
                "  horario: 1\n",
                encoding="utf-8",
            )
            aplicar(registro, carregar_perfil(outro), FUSO, "rua")
            notas = {
                linha[0]: linha[1]
                for linha in __import__("sqlite3").connect(caminho).execute(
                    "SELECT classe, pontuacao_cliente FROM passagem"
                )
            }
            self.assertEqual(notas["pessoa"], 1)
            self.assertEqual(notas["carro"], 0)
            registro.fechar()


class TestIndicadores(unittest.TestCase):
    def test_hora_direcao_grupo_e_hipotese_sem_sexo(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            registro = Registro(Path(pasta) / "vision.sqlite")
            quando = datetime(2026, 11, 12, 15, 0, tzinfo=timezone.utc)
            registro.gravar(
                "rua",
                Cruzamento(1, "pessoa", "faixa", "direita", 1),
                quando,
                tamanho_grupo=2,
                grupo_id=7,
            )
            registro.gravar(
                "rua",
                Cruzamento(2, "pessoa", "faixa", "esquerda", 2),
                quando,
                tamanho_grupo=1,
                foto="rua/passagem.jpg",
            )
            registro.gravar_notas(((1, "salgados", 0.8), (2, "salgados", 0.2)))
            desde = inicio_do_dia(FUSO, quando)
            painel = montar(registro.ler_para_indicadores("rua", desde), FUSO, 0.55)
            registro.fechar()
        texto = json.dumps(painel, ensure_ascii=False)
        self.assertNotIn("sexo", list(_chaves(painel)))
        self.assertNotIn("faixa_etaria", list(_chaves(painel)))
        self.assertIn("hipótese", painel["aviso"])
        hora_12 = next(item for item in painel["horas"] if item["hora"] == "12")
        self.assertEqual(hora_12["total"], 2)
        self.assertEqual({item["rotulo"]: item["total"] for item in painel["direcoes"]}, {"direita": 1, "esquerda": 1})
        self.assertEqual({item["rotulo"]: item["total"] for item in painel["companhia"]}, {"sozinho": 1, "em grupo": 1})
        self.assertEqual(painel["potencial"][0]["total"], 1)
        self.assertEqual(painel["potencial"][1]["total"], 1)
        self.assertEqual(len(painel["eventos"]), 2)
        self.assertEqual(painel["eventos"][1]["foto"], "rua/passagem.jpg")
        self.assertEqual(painel["eventos"][1]["hora_cheia"], "12")
        self.assertEqual(painel["eventos"][1]["classe"], "pessoa")
        self.assertNotIn("sexo", texto)
