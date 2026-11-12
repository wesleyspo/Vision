"""Lógica sem modelo: recorte, supressão e cruzamento de linha."""

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.detection.mosaico import deslocar, recortes, suprimir  # noqa: E402
from vision.detection.tipos import Caixa, Deteccao  # noqa: E402
from vision.tracking.trilha import Trilha  # noqa: E402
from vision.zones.linha import (  # noqa: E402
    Linha,
    comparar,
    linhas_da_cena,
    totais,
)
from vision.zones.linha import ContadorLinha  # noqa: E402


def _pessoa(identificador: int, x: float, y: float = 100) -> Trilha:
    caixa = Caixa(x - 4, y - 4, x + 4, y + 4)
    return Trilha(identificador, "pessoa", 0.9, caixa, ((x, y),))


def _linha() -> Linha:
    return Linha(
        "faixa",
        (100, 0),
        (100, 200),
        frozenset({"pessoa"}),
        "esquerda",
        "direita",
        margem=10,
    )


class TestRecortes(unittest.TestCase):
    def test_quadro_inteiro(self) -> None:
        self.assertEqual(recortes(80, 40, 0, 0), [(0, 0, 80, 40)])

    def test_cobre_os_cantos(self) -> None:
        janelas = recortes(100, 80, 40, 30)
        self.assertIn((0, 0, 40, 40), janelas)
        self.assertTrue(any(x2 == 100 and y2 == 80 for _, _, x2, y2 in janelas))
        self.assertTrue(any(x1 == 0 and y2 == 80 for x1, _, _, y2 in janelas))

    def test_passo_maior_que_o_lado(self) -> None:
        with self.assertRaises(ValueError):
            recortes(100, 80, 40, 50)


class TestSupressao(unittest.TestCase):
    def test_fica_a_mais_confiante(self) -> None:
        fraca = Deteccao("pessoa", 0.4, Caixa(0, 0, 10, 10))
        forte = Deteccao("pessoa", 0.9, Caixa(1, 1, 11, 11))
        carro = Deteccao("carro", 0.2, Caixa(0, 0, 10, 10))
        saida = suprimir([fraca, forte, carro], 0.5)
        pessoas = [item for item in saida if item.classe == "pessoa"]
        self.assertEqual(len(pessoas), 1)
        self.assertEqual(pessoas[0].confianca, 0.9)
        self.assertEqual(len(saida), 2)

    def test_desloca_para_o_quadro(self) -> None:
        deteccao = Deteccao("pessoa", 0.5, Caixa(1, 2, 3, 4))
        movida = deslocar(deteccao, 10, 20)
        self.assertEqual(movida.caixa, Caixa(11, 22, 13, 24))


class TestLinha(unittest.TestCase):
    def test_um_cruzamento_por_passagem(self) -> None:
        contador = ContadorLinha([_linha()])
        contador.observar([_pessoa(1, 50)], 0.0)
        contador.observar([_pessoa(1, 95)], 0.1)
        contador.observar([_pessoa(1, 105)], 0.2)
        ida = contador.observar([_pessoa(1, 150)], 0.3)
        tremedeira = contador.observar([_pessoa(1, 140)], 0.4)
        self.assertEqual(len(ida), 1)
        self.assertEqual(ida[0].direcao, "direita")
        self.assertEqual(tremedeira, [])

    def test_volta_no_outro_sentido(self) -> None:
        contador = ContadorLinha([_linha()])
        contador.observar([_pessoa(1, 50)], 0.0)
        contador.observar([_pessoa(1, 150)], 0.2)
        volta = contador.observar([_pessoa(1, 40)], 0.4)
        self.assertEqual([evento.direcao for evento in volta], ["esquerda"])

    def test_fora_do_segmento_nao_conta(self) -> None:
        linha = Linha(
            "faixa",
            (100, 80),
            (100, 120),
            frozenset({"pessoa"}),
            "esquerda",
            "direita",
            margem=5,
        )
        contador = ContadorLinha([linha])
        contador.observar([_pessoa(1, 40, 10)], 0.0)
        fora = contador.observar([_pessoa(1, 160, 10)], 0.2)
        self.assertEqual(fora, [])
        contador.observar([_pessoa(1, 160, 100)], 0.3)
        dentro = contador.observar([_pessoa(1, 40, 100)], 0.4)
        self.assertEqual(len(dentro), 1)

    def test_duas_pessoas_e_um_carro(self) -> None:
        contador = ContadorLinha([_linha()])
        carro = Trilha(3, "carro", 0.8, Caixa(46, 96, 54, 104), ((50, 100),))
        contador.observar([_pessoa(1, 50), _pessoa(2, 50), carro], 0.0)
        eventos = contador.observar([_pessoa(1, 150), _pessoa(2, 160), Trilha(3, "carro", 0.8, Caixa(146, 96, 154, 104), ())], 0.2)
        self.assertEqual(totais(eventos), {("faixa", "pessoa", "direita"): 2})

    def test_esquece_trilha_sumida(self) -> None:
        contador = ContadorLinha([_linha()], sumir_apos=1)
        contador.observar([_pessoa(1, 50)], 0.0)
        contador.observar([], 2.0)
        reapareceu = contador.observar([_pessoa(1, 150)], 2.2)
        self.assertEqual(reapareceu, [])

    def test_linha_invalida(self) -> None:
        with self.assertRaises(ValueError):
            Linha("faixa", (0, 0), (0, 0), frozenset({"pessoa"}), "a", "b")

    def test_cena_normalizada(self) -> None:
        linhas, ancora = linhas_da_cena(
            {
                "ancora": "centro",
                "linhas": [
                    {
                        "nome": "faixa",
                        "a": [0.5, 0.0],
                        "b": [0.5, 1.0],
                        "classes": ["pessoa"],
                        "sentido_positivo": "esquerda",
                        "sentido_negativo": "direita",
                    }
                ],
            },
            200,
            100,
        )
        self.assertEqual(ancora, "centro")
        self.assertEqual(linhas[0].a, (100, 0))
        self.assertEqual(linhas[0].b, (100, 100))


class TestCriterio(unittest.TestCase):
    def test_cinco_por_cento(self) -> None:
        from vision.zones.linha import EntradaGabarito

        contagem = {("faixa", "pessoa", "direita"): 19}
        gabarito = [EntradaGabarito("faixa", "pessoa", "direita", 20)]
        self.assertTrue(comparar(contagem, gabarito)[0].passou)
        contagem = {("faixa", "pessoa", "direita"): 18}
        self.assertFalse(comparar(contagem, gabarito)[0].passou)

    def test_zero_manual_so_passa_com_zero(self) -> None:
        from vision.zones.linha import EntradaGabarito

        gabarito = [EntradaGabarito("faixa", "carro", "direita", 0)]
        self.assertTrue(comparar({}, gabarito)[0].passou)
        self.assertFalse(comparar({("faixa", "carro", "direita"): 1}, gabarito)[0].passou)


if __name__ == "__main__":
    unittest.main()
