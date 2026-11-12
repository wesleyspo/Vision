"""Segmentos de vídeo com o rosto visível, codificados pelo ffmpeg do sistema.

A GPU fica com a detecção. Aqui entra o libx264, em software.
Depois de cada segmento fechado, a cota apaga a mídia mais antiga.
"""

import json
import subprocess
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from vision.sources.ffmpeg import achar_binario
from vision.storage.cota import COTA_PADRAO, liberar


@dataclass(frozen=True)
class Segmento:
    caminho: Path
    camera: str
    inicio: str
    fim: str
    quadros: int
    largura: int
    altura: int
    fps: float


def comando_de_gravacao(ffmpeg: str, largura: int, altura: int, fps: float, destino: Path) -> list[str]:
    if largura < 2 or altura < 2 or largura % 2 or altura % 2:
        raise ValueError("o segmento precisa de largura e altura pares")
    if fps <= 0:
        raise ValueError("fps de gravação tem de ser positivo")
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{largura}x{altura}",
        "-r",
        f"{fps:.3f}",
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "28",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(destino),
    ]


def redimensionar(imagem: bytes, largura: int, altura: int, largura_max: int) -> tuple[bytes, int, int]:
    if largura <= 0 or altura <= 0 or len(imagem) != largura * altura * 3:
        raise ValueError("quadro de gravação inválido")
    if largura_max < 2:
        raise ValueError("largura máxima pequena demais")
    from PIL import Image

    foto = Image.frombytes("RGB", (largura, altura), imagem)
    if foto.width > largura_max:
        nova_largura = largura_max - largura_max % 2
        nova_altura = max(2, round(foto.height * nova_largura / foto.width))
        foto = foto.resize((nova_largura, nova_altura), Image.Resampling.BILINEAR)
    largura_par = foto.width - foto.width % 2
    altura_par = foto.height - foto.height % 2
    if largura_par < 2 or altura_par < 2:
        raise ValueError("quadro de gravação pequeno demais")
    if (largura_par, altura_par) != (foto.width, foto.height):
        foto = foto.crop((0, 0, largura_par, altura_par))
    return foto.tobytes(), foto.width, foto.height


def _camera_segura(camera: str) -> str:
    limpo = "".join(caractere if caractere.isalnum() or caractere in "-_" else "-" for caractere in camera)
    return limpo or "camera"


class Gravador:
    def __init__(
        self,
        pasta: Path,
        raiz: Path,
        camera: str,
        *,
        fps: float = 5,
        largura_max: int = 960,
        segmento_segundos: float = 30,
        cota: int = COTA_PADRAO,
    ) -> None:
        if segmento_segundos <= 0:
            raise ValueError("o segmento tem de durar algum tempo")
        self.pasta = pasta
        self.raiz = raiz
        self.camera = _camera_segura(camera)
        self.fps = fps
        self.largura_max = largura_max
        self.segmento_segundos = segmento_segundos
        self.cota = cota
        self.ffmpeg = achar_binario("ffmpeg")
        self.ativo = self.ffmpeg is not None
        self.erro = "" if self.ffmpeg else "ffmpeg não encontrado"
        self.fechados: list[Segmento] = []
        self._indice = 0
        self._proc: subprocess.Popen[bytes] | None = None
        self._stderr = bytearray()
        self._dreno: threading.Thread | None = None
        self._destino: Path | None = None
        self._inicio_carimbo = 0.0
        self._fim_carimbo = 0.0
        self._inicio_iso = ""
        self._saida = (0, 0)
        self._quadros = 0

    def escrever(self, imagem: bytes, largura: int, altura: int, carimbo: float) -> None:
        if not self.ativo or self.erro:
            return
        try:
            rgb, largura_saida, altura_saida = redimensionar(imagem, largura, altura, self.largura_max)
        except (OSError, ValueError) as erro:
            self._falhar(str(erro))
            return
        if self._proc is not None and (
            carimbo - self._inicio_carimbo >= self.segmento_segundos
            or (largura_saida, altura_saida) != self._saida
        ):
            self._fechar_segmento()
            if not self.ativo:
                return
        if self._proc is None:
            self._abrir(largura_saida, altura_saida, carimbo)
        if self._proc is None or self._proc.stdin is None:
            return
        try:
            self._proc.stdin.write(rgb)
        except OSError as erro:
            self._falhar(str(erro))
            return
        self._quadros += 1
        self._fim_carimbo = carimbo

    def fechar(self) -> None:
        self._fechar_segmento()

    def _abrir(self, largura: int, altura: int, carimbo: float) -> None:
        if not self.ffmpeg:
            self._falhar("ffmpeg não encontrado")
            return
        agora = datetime.now(timezone.utc)
        self._indice += 1
        selo = agora.strftime("%Y%m%dT%H%M%SZ")
        destino = self.pasta / self.camera / f"{self.camera}-{selo}-{self._indice:02d}.mp4"
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            comando = comando_de_gravacao(self.ffmpeg, largura, altura, self.fps, destino)
        except ValueError as erro:
            self._falhar(str(erro))
            return
        processo = subprocess.Popen(
            comando,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        stderr = bytearray()
        dreno = threading.Thread(target=_guardar_erro, args=(processo, stderr), daemon=True)
        dreno.start()
        self._proc = processo
        self._stderr = stderr
        self._dreno = dreno
        self._destino = destino
        self._inicio_carimbo = carimbo
        self._fim_carimbo = carimbo
        self._inicio_iso = agora.isoformat(timespec="seconds")
        self._saida = (largura, altura)
        self._quadros = 0

    def _fechar_segmento(self) -> None:
        processo = self._proc
        destino = self._destino
        quadros = self._quadros
        self._proc = None
        self._destino = None
        self._quadros = 0
        if processo is None or destino is None:
            return
        if processo.stdin is not None and not processo.stdin.closed:
            processo.stdin.close()
        try:
            processo.wait(timeout=30)
        except subprocess.TimeoutExpired:
            processo.kill()
            try:
                processo.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            self._fechar_canos(processo)
            destino.unlink(missing_ok=True)
            self._falhar("ffmpeg não fechou o segmento")
            return
        self._fechar_canos(processo)
        if processo.returncode != 0 or quadros < 1 or not destino.is_file():
            destino.unlink(missing_ok=True)
            detalhe = self._stderr.decode("utf-8", "replace").strip()
            self._falhar(detalhe or "ffmpeg recusou o segmento")
            return
        fim = datetime.now(timezone.utc).isoformat(timespec="seconds")
        largura, altura = self._saida
        segmento = Segmento(
            caminho=destino,
            camera=self.camera,
            inicio=self._inicio_iso,
            fim=fim,
            quadros=quadros,
            largura=largura,
            altura=altura,
            fps=self.fps,
        )
        destino.with_suffix(".json").write_text(
            json.dumps(
                {
                    "camera": segmento.camera,
                    "inicio": segmento.inicio,
                    "fim": segmento.fim,
                    "quadros": segmento.quadros,
                    "largura": segmento.largura,
                    "altura": segmento.altura,
                    "fps": segmento.fps,
                    "arquivo": destino.name,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.fechados.append(segmento)
        liberar(self.raiz, self.cota)

    def _fechar_canos(self, processo: subprocess.Popen[bytes]) -> None:
        if self._dreno is not None:
            self._dreno.join(timeout=1)
            self._dreno = None
        for canal in (processo.stdin, processo.stderr, processo.stdout):
            if canal is not None and not canal.closed:
                canal.close()

    def _falhar(self, texto: str) -> None:
        self.erro = texto
        self.ativo = False
        processo = self._proc
        self._proc = None
        if processo is None:
            return
        if processo.poll() is None:
            if processo.stdin is not None and not processo.stdin.closed:
                try:
                    processo.stdin.close()
                except OSError:
                    pass
            processo.kill()
            try:
                processo.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        self._fechar_canos(processo)


def _guardar_erro(processo: subprocess.Popen[bytes], destino: bytearray) -> None:
    if processo.stderr is None:
        return
    bloco = processo.stderr.read()
    if bloco:
        destino.extend(bloco[-4000:])
