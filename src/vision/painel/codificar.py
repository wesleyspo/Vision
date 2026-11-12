"""JPEG do quadro já borrado, no tamanho em que o navegador desenha."""

import io


def codificar(
    imagem: bytes,
    largura: int,
    altura: int,
    *,
    largura_max: int = 960,
    qualidade: int = 70,
) -> tuple[bytes, int, int, float]:
    if largura_max < 2:
        raise ValueError("largura máxima pequena demais")
    from PIL import Image

    foto = Image.frombytes("RGB", (largura, altura), imagem)
    escala = 1.0
    if foto.width > largura_max:
        nova_largura = largura_max
        nova_altura = max(1, round(foto.height * largura_max / foto.width))
        foto = foto.resize((nova_largura, nova_altura), Image.Resampling.BILINEAR)
        escala = nova_largura / largura
    buffer = io.BytesIO()
    foto.save(buffer, format="JPEG", quality=qualidade, optimize=False)
    return buffer.getvalue(), foto.width, foto.height, escala


def codificar_png(
    imagem: bytes,
    largura: int,
    altura: int,
    *,
    largura_max: int = 960,
    selo: str | None = None,
) -> tuple[bytes, int, int, float]:
    if largura_max < 2:
        raise ValueError("largura máxima pequena demais")
    from PIL import Image, PngImagePlugin

    foto = Image.frombytes("RGB", (largura, altura), imagem)
    escala = 1.0
    if foto.width > largura_max:
        nova_largura = largura_max
        nova_altura = max(1, round(foto.height * largura_max / foto.width))
        foto = foto.resize((nova_largura, nova_altura), Image.Resampling.BILINEAR)
        escala = nova_largura / largura
    info = PngImagePlugin.PngInfo()
    if selo:
        info.add_text("vision.transito", selo)
    buffer = io.BytesIO()
    foto.save(buffer, format="PNG", pnginfo=info, optimize=False)
    return buffer.getvalue(), foto.width, foto.height, escala
