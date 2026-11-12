"""Linha de comando: medir a leitura em laço e contar cruzamentos."""

import argparse
import sys
from pathlib import Path

from vision.config import carregar
from vision.medir import avaliar, medir, texto
from vision.sources.arquivo import FonteArquivo
from vision.sources.bruto import LeitorBruto
from vision.sources.ffmpeg import ErroDecodificacao, LeitorFfmpeg


def _leitor(caminho: Path) -> LeitorBruto | LeitorFfmpeg:
    if caminho.suffix.lower() == ".vraw":
        return LeitorBruto(caminho)
    return LeitorFfmpeg(caminho)


def main(argv: list[str] | None = None) -> int:
    configuracao = carregar()
    parser = argparse.ArgumentParser(
        prog="vision",
        description="Lê um vídeo em laço, no ritmo real, e mede o relógio.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)
    medir_cmd = sub.add_parser("medir", help="mede a fonte por alguns segundos")
    medir_cmd.add_argument("video", type=Path)
    medir_cmd.add_argument(
        "--segundos",
        type=float,
        default=float(configuracao.get("medicao_segundos") or 20),
    )
    medir_cmd.add_argument(
        "--camera",
        default=str(configuracao.get("camera") or "rua"),
    )
    medir_cmd.add_argument(
        "--sem-laco",
        action="store_true",
        help="para no fim do arquivo em vez de recomeçar",
    )
    contar_cmd = sub.add_parser("contar", help="detecta, rastreia e conta cruzamentos")
    contar_cmd.add_argument("video", type=Path)
    contar_cmd.add_argument("--cena", type=Path, required=True)
    contar_cmd.add_argument("--modelo", choices=("nano", "small", "medium", "large"))
    contar_cmd.add_argument("--limiar", type=float)
    contar_cmd.add_argument("--cada", type=int, default=1)
    contar_cmd.add_argument("--quadros", type=int)
    contar_cmd.add_argument("--detalhe", action="store_true")
    contar_cmd.add_argument("--progresso", action="store_true")
    painel_cmd = sub.add_parser("painel", help="abre o vídeo anotado no navegador")
    painel_cmd.add_argument("video", type=Path)
    painel_cmd.add_argument("--cena", type=Path, required=True)
    painel_cmd.add_argument("--modelo", choices=("nano", "small", "medium", "large"))
    painel_cmd.add_argument("--limiar", type=float)
    painel_cmd.add_argument("--segundos", type=float, default=0)
    painel_cmd.add_argument("--porta", type=int)
    painel_cmd.add_argument("--volta", type=Path)
    painel_cmd.add_argument("--cena-volta", type=Path)
    args = parser.parse_args(argv)
    if args.comando == "painel":
        return _painel(args, configuracao)
    if args.comando == "contar":
        return _contar(args)
    if not args.video.is_file():
        print(f"arquivo não encontrado: {args.video}", file=sys.stderr)
        return 2
    try:
        leitor = _leitor(args.video)
    except (ErroDecodificacao, OSError, ValueError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    fonte = FonteArquivo(leitor, args.camera, laco=not args.sem_laco)
    try:
        medicao = medir(fonte, args.segundos)
    except (ErroDecodificacao, OSError, ValueError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    veredito = avaliar(medicao)
    print(texto(medicao, veredito))
    return 0 if veredito.passou else 1


def _contar(args: argparse.Namespace) -> int:
    from vision.contar import contar_video, detalhe, texto as texto_contagem

    if not args.video.is_file():
        print(f"arquivo não encontrado: {args.video}", file=sys.stderr)
        return 2
    if not args.cena.is_file():
        print(f"cena não encontrada: {args.cena}", file=sys.stderr)
        return 2
    cena = carregar(args.cena)
    try:
        resultado = contar_video(
            args.video,
            cena,
            modelo=args.modelo,
            limiar=args.limiar,
            cada=args.cada,
            max_quadros=args.quadros,
            progresso=args.progresso,
        )
    except (ErroDecodificacao, OSError, ValueError, RuntimeError) as erro:
        print(str(erro), file=sys.stderr)
        return 2
    relatorio, passou = texto_contagem(resultado, cena)
    print(relatorio)
    if args.detalhe:
        print(detalhe(resultado))
    if passou is None:
        return 3
    return 0 if passou else 1


def _espacial(configuracao: dict[str, object]) -> object | None:
    from vision.storage.espacial import abrir

    try:
        return abrir(Path(str(configuracao.get("dados") or "data")), configuracao)
    except ValueError:
        raise
    except Exception as erro:
        print(f"espacial indisponível: {erro}", file=sys.stderr)
        return None


def _painel(args: argparse.Namespace, configuracao: dict[str, object]) -> int:
    from vision.ao_vivo import executar

    if not args.video.is_file():
        print(f"arquivo não encontrado: {args.video}", file=sys.stderr)
        return 2
    if not args.cena.is_file():
        print(f"cena não encontrada: {args.cena}", file=sys.stderr)
        return 2
    cena_volta = None
    if args.volta is not None or args.cena_volta is not None:
        if args.volta is None or args.cena_volta is None:
            print("a junção pede --volta e --cena-volta juntos", file=sys.stderr)
            return 2
        if not args.volta.is_file():
            print(f"arquivo não encontrado: {args.volta}", file=sys.stderr)
            return 2
        if not args.cena_volta.is_file():
            print(f"cena não encontrada: {args.cena_volta}", file=sys.stderr)
            return 2
        cena_volta = carregar(args.cena_volta)
    host = str(configuracao.get("painel_host") or "127.0.0.1")
    porta = int(args.porta if args.porta is not None else configuracao.get("painel_porta") or 8765)
    banco = Path(str(configuracao.get("banco") or "data/db/vision.sqlite"))
    try:
        from vision.storage.cota import COTA_PADRAO

        return executar(
            args.video,
            carregar(args.cena),
            banco=banco,
            fuso_nome=str(configuracao.get("fuso") or "America/Sao_Paulo"),
            host=host,
            porta=porta,
            largura_max=int(configuracao.get("painel_largura") or 960),
            modelo=args.modelo,
            limiar=args.limiar,
            segundos=args.segundos,
            fps_rastreador=float(configuracao.get("painel_fps_rastreador") or 5),
            raiz=Path(str(configuracao.get("dados") or "data")),
            cota=int(configuracao.get("cota_bytes") or COTA_PADRAO),
            segmento_segundos=float(configuracao.get("segmento_segundos") or 30),
            fps_gravacao=float(configuracao.get("gravacao_fps") or configuracao.get("painel_fps_rastreador") or 5),
            perfil=Path(str(configuracao.get("perfil") or "config/perfis/salgados.yaml")),
            grupos=Path(str(configuracao.get("grupos") or "config/grupos.yaml")),
            video_volta=args.volta,
            cena_volta=cena_volta,
            espacial=_espacial(configuracao),
        )
    except (OSError, ValueError, RuntimeError) as erro:
        print(str(erro), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
