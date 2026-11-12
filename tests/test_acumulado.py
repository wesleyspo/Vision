"""Elemento, sentido e tempo na cena, sem modelo."""

import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.painel.acumulado import Memoria  # noqa: E402
from vision.painel.chao import Pino  # noqa: E402


def _pino(**ajustes: object) -> Pino:
    base: dict[str, object] = dict(
        camera="ida",
        papel="ida",
        id=1,
        classe="pessoa",
        categoria="pessoa",
        rotulo="pessoa",
        confianca=0.9,
        x=1.0,
        z=2.0,
        altura=1.7,
        raio=0.28,
        sentido="ida",
    )
    base.update(ajustes)
    return Pino(**base)  # type: ignore[arg-type]


class TestMemoria(unittest.TestCase):
    def test_ida_e_volta_somam_o_tempo_na_cena(self) -> None:
        memoria = Memoria("ida")
        memoria.observar([_pino(sentido="ida")], 0.0)
        memoria.observar([_pino(sentido="ida", z=4.0)], 1.0)
        memoria.observar([_pino(sentido="volta", z=8.0)], 36.0)
        linhas = memoria.observar([_pino(sentido="volta", z=10.0)], 37.0)
        self.assertEqual(len(linhas), 1)
        elemento = linhas[0]
        self.assertEqual(elemento.rotulo, "Pessoa")
        self.assertEqual(elemento.tipo, "pessoa")
        self.assertEqual(elemento.sentido, "ida 1× · volta 1×")
        self.assertEqual(elemento.ida, 1)
        self.assertEqual(elemento.volta, 1)
        self.assertAlmostEqual(elemento.tempo_s, 37.0)
        self.assertEqual(elemento.companhia, "sozinho")
        self.assertEqual(elemento.parada, "em movimento")
        self.assertEqual([item[0] for item in elemento.passagens], ["ida", "volta"])
        self.assertEqual(elemento.passagens[0][1], 1.0)
        self.assertEqual(elemento.passagens[1][1], 37.0)

    def test_um_quadro_ainda_nao_conta_o_sentido(self) -> None:
        linhas = Memoria("ida").observar([_pino()], 3.0)
        self.assertEqual(linhas[0].sentido, "ida 0× · volta 0×")
        self.assertEqual(linhas[0].tempo_s, 0.0)

    def test_carro_e_passaro_entram_antes_dos_dados_da_pessoa(self) -> None:
        memoria = Memoria("ida")
        pinos = [
            _pino(id=2, classe="carro", categoria="veiculo", rotulo="carro", sentido="ida", x=2.0),
            _pino(id=3, classe="passaro", categoria="animal", rotulo="pássaro", sentido="parado", x=-2.0),
        ]
        memoria.observar(pinos, 0.0)
        linhas = memoria.observar(pinos, 1.0)
        self.assertEqual([item.rotulo for item in linhas], ["Pássaro", "Carro"])
        self.assertEqual(linhas[0].tipo, "animal")
        self.assertEqual(linhas[1].tipo, "veículo")
        self.assertEqual(linhas[1].sentido, "ida 1× · volta 0×")
        self.assertEqual(linhas[1].companhia, "—")
        self.assertEqual(linhas[1].parada, "—")

    def test_a_mensagem_leva_o_elemento(self) -> None:
        from vision.painel.vista import mensagem, montar

        imagem = bytes([8, 16, 24]) * 8
        linhas = Memoria("ida").observar([_pino()], 1.0)
        vista = montar(imagem, 2, 4, 1.0, "ida", [], [], (), (), 1.0, largura_max=8, acumulado=linhas)
        carga = json.loads(mensagem(vista))
        self.assertEqual(carga["acumulado"][0]["rotulo"], "Pessoa")
        self.assertEqual(carga["acumulado"][0]["sentido"], "ida 0× · volta 0×")
        self.assertIn("tempo_s", carga["acumulado"][0])
        self.assertIn("posicao", carga)
