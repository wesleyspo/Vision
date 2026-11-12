"""Grupos pela trajetória e o ajuste da altura pela imagem. Sem modelo."""

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.config import carregar  # noqa: E402
from vision.detection.tipos import Caixa  # noqa: E402
from vision.groups.juntos import Agrupador, limites_de  # noqa: E402
from vision.instalacao import AjusteAltura, da_cena  # noqa: E402


def _andar(agrupador: Agrupador, pontos: list[tuple[int, float, float]], segundos: float, dia: str = "2026-11-12") -> None:
    carimbo = 0.0
    while carimbo <= segundos + 1e-9:
        amostra = []
        for trilha_id, x, y, vx, vy in pontos:
            amostra.append((trilha_id, x + vx * carimbo, y + vy * carimbo))
        agrupador.observar(amostra, carimbo, dia)
        carimbo += 0.5


class TestGrupos(unittest.TestCase):
    def setUp(self) -> None:
        self.limites = limites_de(carregar(RAIZ / "config" / "grupos.yaml"))
        self.agrupador = Agrupador(self.limites)

    def test_quem_anda_junto_entra_no_grupo(self) -> None:
        _andar(
            self.agrupador,
            [
                (1, 0, 0, 20, 0),
                (2, 0, 30, 20, 0),
                (3, 400, 400, -20, 0),
            ],
            3,
        )
        grupo_a, tamanho_a = self.agrupador.membro(1)
        grupo_b, tamanho_b = self.agrupador.membro(2)
        grupo_c, tamanho_c = self.agrupador.membro(3)
        self.assertIsNotNone(grupo_a)
        self.assertEqual(grupo_a, grupo_b)
        self.assertEqual(tamanho_a, 2)
        self.assertEqual(tamanho_b, 2)
        self.assertIsNone(grupo_c)
        self.assertEqual(tamanho_c, 1)

    def test_sentido_oposto_nao_junta(self) -> None:
        _andar(
            self.agrupador,
            [
                (1, 0, 0, 20, 0),
                (2, 40, 20, -20, 0),
            ],
            3,
        )
        self.assertIsNone(self.agrupador.membro(1)[0])
        self.assertIsNone(self.agrupador.membro(2)[0])

    def test_velocidade_diferente_nao_junta(self) -> None:
        _andar(
            self.agrupador,
            [
                (1, 0, 0, 20, 0),
                (2, 0, 20, 80, 0),
            ],
            3,
        )
        self.assertIsNone(self.agrupador.membro(1)[0])

    def test_o_grupo_nao_passa_de_um_dia(self) -> None:
        _andar(self.agrupador, [(1, 0, 0, 20, 0), (2, 0, 30, 20, 0)], 3, dia="2026-11-12")
        self.assertIsNotNone(self.agrupador.membro(1)[0])
        self.agrupador.observar([(1, 0, 0), (2, 0, 30)], 0.0, "2026-11-13")
        self.assertIsNone(self.agrupador.membro(1)[0])

    def test_velocidade_relativa_usa_a_escala(self) -> None:
        self.agrupador.observar([(1, 0, 0)], 0.0, "2026-11-12")
        self.agrupador.observar([(1, 140, 0)], 1.0, "2026-11-12")
        self.assertIsNone(self.agrupador.velocidade_relativa(1))
        self.agrupador.escala_m_px = 0.01
        self.assertAlmostEqual(self.agrupador.velocidade_relativa(1), 1.0)
        self.assertEqual(self.agrupador.parou(1, 0.15), 0)
        parado = Agrupador(self.limites)
        parado.escala_m_px = 0.01
        parado.observar([(4, 10, 10)], 0.0, "2026-11-12")
        parado.observar([(4, 10, 10)], 1.0, "2026-11-12")
        self.assertEqual(parado.parou(4, 0.15), 1)


class TestAltura(unittest.TestCase):
    def test_pessoa_de_lado_ajusta_a_altura(self) -> None:
        ajuste = AjusteAltura(da_cena({}))
        caixas = [Caixa(0, 0, 40, 100) for _ in range(8)]
        ajuste.observar(caixas, 200)
        self.assertEqual(ajuste.atual.altura_m, 3.0)
        self.assertAlmostEqual(ajuste.atual.escala_m_px, 1.7 / 100)

    def test_vista_de_cima_guarda_os_4_metros(self) -> None:
        ajuste = AjusteAltura(da_cena({"altura_m": 4, "ajuste": "automatico"}))
        ajuste.observar([Caixa(0, 0, 80, 40) for _ in range(8)], 200)
        self.assertEqual(ajuste.atual.altura_m, 4)
        self.assertAlmostEqual(ajuste.atual.escala_m_px, 0.5 / 80)

    def test_ajuste_fixo_ignora_a_imagem(self) -> None:
        ajuste = AjusteAltura(da_cena({"altura_m": 3.5, "ajuste": "fixo"}))
        ajuste.observar([Caixa(0, 0, 40, 100) for _ in range(8)], 200)
        self.assertEqual(ajuste.atual.altura_m, 3.5)
        self.assertIsNone(ajuste.atual.escala_m_px)

    def test_poucas_caixas_nao_mexem_no_palpite(self) -> None:
        ajuste = AjusteAltura(da_cena({}))
        ajuste.observar([Caixa(0, 0, 40, 100) for _ in range(7)], 200)
        self.assertEqual(ajuste.atual.altura_m, 4)
        self.assertIsNone(ajuste.atual.escala_m_px)
