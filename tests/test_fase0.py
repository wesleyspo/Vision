"""Lógica sem modelo: laço, carimbo, descarte e ritmo."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from vision.medir import Medicao, avaliar, medir  # noqa: E402
from vision.quadro import Quadro  # noqa: E402
from vision.slot import SlotRecente  # noqa: E402
from vision.sources.arquivo import FonteArquivo  # noqa: E402
from vision.sources.bruto import escrever  # noqa: E402
from vision.sources.ffmpeg import achar_binario  # noqa: E402


class RelogioManual:
    def __init__(self, instante: float = 0.0) -> None:
        self.t = instante

    def agora(self) -> float:
        return self.t

    def esperar_ate(self, instante: float) -> None:
        if instante > self.t:
            self.t = instante


class LeitorMemoria:
    def __init__(self, quantidade: int, fps: float = 10, relogio: RelogioManual | None = None) -> None:
        self.quantidade = quantidade
        self.fps = fps
        self.largura = 2
        self.altura = 2
        self.indice = 0
        self.relogio = relogio
        self._encerrar = False
        self._salto = 0.0

    def ler(self) -> bytes | None:
        if self.relogio is not None and self._salto:
            self.relogio.t += self._salto
            self._salto = 0.0
        if self._encerrar or self.indice >= self.quantidade:
            return None
        self.indice += 1
        return bytes((self.indice & 255,)) + bytes(self.largura * self.altura * 3 - 1)

    def reabrir(self) -> None:
        self.indice = 0

    def fechar(self) -> None:
        self._encerrar = True


class TestQuadro(unittest.TestCase):
    def test_repr_nao_mostra_pixels(self) -> None:
        quadro = Quadro(imagem=b"\xff" * 12, largura=2, altura=2, carimbo=1.25, camera="rua")
        texto = repr(quadro)
        self.assertNotIn("xff", texto)
        self.assertIn("rua", texto)
        self.assertLess(len(texto), 80)

    def test_tamanho_errado(self) -> None:
        with self.assertRaises(ValueError):
            Quadro(imagem=b"123", largura=2, altura=2, carimbo=0, camera="rua")


class TestSlot(unittest.TestCase):
    def test_quadro_novo_substitui_o_nao_lido(self) -> None:
        slot = SlotRecente()
        primeiro = Quadro(b"\x01" * 12, 2, 2, 0.0, "rua")
        segundo = Quadro(b"\x02" * 12, 2, 2, 1.0, "rua")
        slot.publicar(primeiro)
        slot.publicar(segundo)
        self.assertEqual(slot.descartados, 1)
        self.assertEqual(slot.pegar(0.1), segundo)
        self.assertIsNone(slot.pegar(0.01))


class TestFonte(unittest.TestCase):
    def test_laco_mantem_o_carimbo_crescente(self) -> None:
        relogio = RelogioManual()
        fonte = FonteArquivo(LeitorMemoria(3, fps=10), "rua", relogio=relogio)
        quadros = []
        for quadro in fonte:
            quadros.append(quadro)
            if len(quadros) == 7:
                break
        carimbos = [quadro.carimbo for quadro in quadros]
        for obtido, esperado in zip(carimbos, (i / 10 for i in range(7))):
            self.assertAlmostEqual(obtido, esperado, places=9)
        self.assertEqual(fonte.reaberturas, 2)
        self.assertTrue(all(b > a for a, b in zip(carimbos, carimbos[1:])))
        self.assertAlmostEqual(quadros[0].posicao, 0.0)
        self.assertAlmostEqual(quadros[3].posicao, 0.0)
        self.assertAlmostEqual(quadros[4].posicao, 0.1)

    def test_sem_laco_para_no_fim(self) -> None:
        fonte = FonteArquivo(
            LeitorMemoria(3, fps=10),
            "rua",
            laco=False,
            relogio=RelogioManual(),
        )
        self.assertEqual(len(list(fonte)), 3)
        self.assertEqual(fonte.reaberturas, 0)

    def test_arquivo_vazio_nao_trava(self) -> None:
        fonte = FonteArquivo(LeitorMemoria(0), "rua", relogio=RelogioManual())
        self.assertEqual(list(fonte), [])

    def test_quadro_atrasado_e_descartado(self) -> None:
        relogio = RelogioManual()
        leitor = LeitorMemoria(6, fps=10, relogio=relogio)
        leitor._salto = 1.0
        fonte = FonteArquivo(leitor, "rua", laco=False, relogio=relogio)
        primeiro = next(iter(fonte))
        self.assertEqual(fonte.descartados, 1)
        self.assertGreater(primeiro.carimbo, 1.0)
        self.assertAlmostEqual(primeiro.posicao, 0.1)


class TestCriterio(unittest.TestCase):
    def _medicao(self, **ajustes: object) -> Medicao:
        base = dict(
            camera="rua",
            fps_fonte=10.0,
            quadros=100,
            duracao_parede=10.0,
            carimbo_inicial=100.0,
            carimbo_final=110.0,
            monotonico=True,
            descartados_slot=0,
            descartados_fonte=0,
            largura=2,
            altura=2,
            voltas=1,
        )
        base.update(ajustes)
        return Medicao(**base)  # type: ignore[arg-type]

    def test_ritmo_certo_passa(self) -> None:
        self.assertTrue(avaliar(self._medicao()).passou)

    def test_carimbo_fora_de_ordem_reprova(self) -> None:
        veredito = avaliar(self._medicao(monotonico=False))
        self.assertFalse(veredito.passou)

    def test_ritmo_lento_reprova(self) -> None:
        veredito = avaliar(self._medicao(quadros=20, carimbo_final=102.0))
        self.assertFalse(veredito.passou)


class TestRitmoEmArquivo(unittest.TestCase):
    def test_arquivo_em_laco_no_relogio_real(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.vraw"
            escrever(caminho, 160, 90, 20, 40)
            antes = {
                nome: sorted(p.name for p in (RAIZ / "data" / nome).iterdir())
                for nome in ("snapshots", "recordings", "db")
            }
            fonte = FonteArquivo(caminho_leitor(caminho), "teste")
            medicao = medir(fonte, 5)
            veredito = avaliar(medicao)
            self.assertTrue(veredito.passou, veredito.motivos)
            self.assertGreaterEqual(medicao.voltas, 2)
            self.assertEqual(medicao.largura, 160)
            self.assertEqual(medicao.descartados_fonte, 0)
            depois = {
                nome: sorted(p.name for p in (RAIZ / "data" / nome).iterdir())
                for nome in ("snapshots", "recordings", "db")
            }
            self.assertEqual(antes, depois)

    def test_cli_no_arquivo_bruto(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.vraw"
            escrever(caminho, 32, 18, 20, 40)
            ambiente = os.environ.copy()
            ambiente["PYTHONPATH"] = str(RAIZ / "src")
            resultado = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "vision",
                    "medir",
                    str(caminho),
                    "--segundos",
                    "3",
                    "--camera",
                    "teste",
                ],
                cwd=RAIZ,
                env=ambiente,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
            self.assertIn("critério: passou", resultado.stdout)
            self.assertNotIn(str(caminho), resultado.stderr)

    def test_mp4_sem_ffmpeg_falha_sem_gravar(self) -> None:
        if achar_binario("ffmpeg") and achar_binario("ffprobe"):
            self.skipTest("ffmpeg está instalado")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "vazio.mp4"
            caminho.write_bytes(b"")
            ambiente = os.environ.copy()
            ambiente["PYTHONPATH"] = str(RAIZ / "src")
            resultado = subprocess.run(
                [sys.executable, "-m", "vision", "medir", str(caminho), "--segundos", "1"],
                cwd=RAIZ,
                env=ambiente,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(resultado.returncode, 2)
            self.assertIn("ffmpeg", resultado.stderr.lower())


def caminho_leitor(caminho: Path):
    from vision.sources.bruto import LeitorBruto

    return LeitorBruto(caminho)


if __name__ == "__main__":
    unittest.main()
