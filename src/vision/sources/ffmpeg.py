"""Decodifica arquivo com o ffmpeg do sistema.

O binário não faz parte do projeto. As rodas do PyAV ficam de fora porque
empacotam um ffmpeg de licença copyleft.
"""

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path


class ErroDecodificacao(RuntimeError):
    pass


def achar_binario(nome: str) -> str | None:
    explicito = os.environ.get("VISION_FFMPEG")
    if nome == "ffmpeg" and explicito:
        return explicito
    if nome == "ffprobe" and explicito:
        irmao = Path(explicito).with_name("ffprobe")
        if irmao.is_file():
            return str(irmao)
    encontrado = shutil.which(nome)
    if encontrado:
        return encontrado
    caseiro = Path.home() / ".local" / "bin" / nome
    if caseiro.is_file():
        return str(caseiro)
    return None


def _fps_de(texto: str) -> float | None:
    if not texto or texto in {"0/0", "N/A"}:
        return None
    if "/" in texto:
        numerador, denominador = texto.split("/", 1)
        baixo = float(denominador)
        if baixo == 0:
            return None
        return float(numerador) / baixo
    return float(texto)


def medir_arquivo(caminho: Path, ffprobe: str | None = None) -> tuple[float, float]:
    """Duração em segundos e fps. Devolve (0, 0) se a sonda falhar."""
    binario = ffprobe or achar_binario("ffprobe")
    if not binario or not caminho.is_file():
        return 0.0, 0.0
    comando = [
        binario,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=avg_frame_rate,r_frame_rate",
        "-select_streams",
        "v:0",
        "-of",
        "json",
        str(caminho),
    ]
    try:
        resultado = subprocess.run(comando, check=False, capture_output=True, text=True)
    except OSError:
        return 0.0, 0.0
    if resultado.returncode != 0:
        return 0.0, 0.0
    try:
        carga = json.loads(resultado.stdout or "{}")
    except json.JSONDecodeError:
        return 0.0, 0.0
    duracao = float((carga.get("format") or {}).get("duration") or 0)
    fluxos = carga.get("streams") or []
    fluxo = fluxos[0] if fluxos else {}
    fps = _fps_de(str(fluxo.get("avg_frame_rate") or "")) or _fps_de(str(fluxo.get("r_frame_rate") or "")) or 0.0
    if duracao < 0 or fps < 0:
        return 0.0, 0.0
    return duracao, fps


def sondar(caminho: Path, ffprobe: str) -> tuple[int, int, float]:
    comando = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate,r_frame_rate",
        "-of",
        "json",
        str(caminho),
    ]
    resultado = subprocess.run(
        comando,
        check=False,
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        detalhe = (resultado.stderr or resultado.stdout).strip()
        raise ErroDecodificacao(detalhe or f"ffprobe falhou em {caminho}")
    fluxos = json.loads(resultado.stdout or "{}").get("streams") or []
    if not fluxos:
        raise ErroDecodificacao(f"{caminho} não tem faixa de vídeo")
    fluxo = fluxos[0]
    largura = int(fluxo.get("width") or 0)
    altura = int(fluxo.get("height") or 0)
    fps = _fps_de(str(fluxo.get("avg_frame_rate") or "")) or _fps_de(
        str(fluxo.get("r_frame_rate") or "")
    )
    if largura <= 0 or altura <= 0 or not fps or fps <= 0:
        raise ErroDecodificacao(f"não deu para ler tamanho ou fps de {caminho}")
    return largura, altura, fps


class LeitorFfmpeg:
    def __init__(self, caminho: Path, ffmpeg: str | None = None, ffprobe: str | None = None) -> None:
        self.caminho = caminho
        self.ffmpeg = ffmpeg or achar_binario("ffmpeg")
        self.ffprobe = ffprobe or achar_binario("ffprobe")
        if not self.ffmpeg or not self.ffprobe:
            raise ErroDecodificacao(
                "ffmpeg não encontrado. Instale o pacote do sistema ou defina VISION_FFMPEG."
            )
        if not caminho.is_file():
            raise ErroDecodificacao(f"arquivo não encontrado: {caminho}")
        self.largura, self.altura, self.fps = sondar(caminho, self.ffprobe)
        self._tamanho = self.largura * self.altura * 3
        self._encerrar = False
        self._stderr = bytearray()
        self._proc: subprocess.Popen[bytes] | None = None
        self._abrir()

    def _abrir(self) -> None:
        processo = subprocess.Popen(
            [
                self.ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(self.caminho),
                "-map",
                "0:v:0",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "pipe:1",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self._proc = processo
        self._stderr = bytearray()
        self._dreno = threading.Thread(
            target=self._guardar_erro,
            args=(processo, self._stderr),
            daemon=True,
        )
        self._dreno.start()

    @staticmethod
    def _guardar_erro(processo: subprocess.Popen[bytes], destino: bytearray) -> None:
        if processo.stderr is None:
            return
        bloco = processo.stderr.read()
        if bloco:
            destino.extend(bloco[-4000:])

    def ler(self) -> bytes | None:
        if self._encerrar or self._proc is None or self._proc.stdout is None:
            return None
        faltam = self._tamanho
        partes: list[bytes] = []
        while faltam:
            pedaco = self._proc.stdout.read(faltam)
            if not pedaco:
                break
            partes.append(pedaco)
            faltam -= len(pedaco)
        dados = b"".join(partes)
        if len(dados) == self._tamanho:
            return dados
        if self._encerrar or not dados:
            return None
        if self._dreno is not None:
            self._dreno.join(timeout=1)
        texto = self._stderr.decode("utf-8", "replace").strip()
        raise ErroDecodificacao(texto or f"quadro incompleto em {self.caminho}")

    def reabrir(self) -> None:
        if self._encerrar:
            return
        self._matar()
        self._abrir()

    def fechar(self) -> None:
        self._encerrar = True
        self._matar()

    def _matar(self) -> None:
        processo = self._proc
        self._proc = None
        if processo is None:
            return
        if processo.poll() is None:
            processo.kill()
        if processo.stdout is not None:
            processo.stdout.close()
        try:
            processo.wait(timeout=2)
        except subprocess.TimeoutExpired:
            processo.kill()
