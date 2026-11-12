"""Laço ao vivo: o quadro mais recente vai para o painel, o disco e o banco.

O rosto permanece visível. A entrada e a saída se reconhecem pela imagem,
no vídeo e no recorte da pessoa. Não há vetor biométrico.
"""

import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from vision.config import carregar
from vision.groups.juntos import Agrupador, limites_de
from vision.instalacao import AjusteAltura, da_cena
from vision.painel.acumulado import Memoria
from vision.painel.estado import EstadoPainel
from vision.painel.rede import enderecos_da_casa, normalizar_host
from vision.painel.servir import Midia, Servico
from vision.painel.chao import pinos_de
from vision.painel.curva import Via
from vision.painel.vista import combinar, com_mapa, montar
from vision.scoring.indicadores import montar as montar_indicadores
from vision.scoring.perfil import Perfil, aplicar, carregar_perfil
from vision.slot import Lugar, SlotRecente
from vision.sources.arquivo import FonteArquivo
from vision.sources.ffmpeg import LeitorFfmpeg
from vision.storage.cota import COTA_PADRAO
from vision.storage.foto import salvar
from vision.storage.gravacao import Gravador
from vision.storage.registro import Registro, inicio_do_dia
from vision.zones.linha import linhas_da_cena


def executar(
    video: Path,
    cena: dict[str, object],
    *,
    banco: Path,
    fuso_nome: str,
    host: str,
    porta: int,
    largura_max: int,
    modelo: str | None = None,
    limiar: float | None = None,
    segundos: float = 0,
    fps_rastreador: float = 5,
    raiz: Path | None = None,
    cota: int | None = None,
    segmento_segundos: float = 30,
    fps_gravacao: float = 5,
    perfil: Path | None = None,
    grupos: Path | None = None,
    video_volta: Path | None = None,
    cena_volta: dict[str, object] | None = None,
    espacial: object | None = None,
) -> int:
    host = normalizar_host(host)
    fuso = ZoneInfo(fuso_nome)
    pasta = raiz or Path("data")
    limite = COTA_PADRAO if cota is None else cota
    camera = str(cena.get("camera") or "rua")
    perfil_carregado: Perfil | None = None
    if perfil is not None and perfil.is_file():
        perfil_carregado = carregar_perfil(perfil)
    registro = Registro(banco)
    parar = threading.Event()
    lugar_vista: Lugar = Lugar()
    estado = EstadoPainel()

    def consultar() -> dict[str, object]:
        desde = inicio_do_dia(fuso)
        minima = perfil_carregado.nota_minima if perfil_carregado is not None else 1.0
        cameras = [camera]
        if cena_volta is not None:
            cameras.append(str(cena_volta.get("camera") or "volta"))
        return montar_indicadores(registro.ler_para_indicadores(tuple(cameras), desde), fuso, minima)

    def consultar_linha(hora: str | None) -> dict[str, object]:
        from vision.painel.linha_tempo import consultar as consultar_quadros

        desde = inicio_do_dia(fuso)
        nomes = [camera]
        if cena_volta is not None:
            nomes.append(str(cena_volta.get("camera") or "volta"))
        return consultar_quadros(
            fuso,
            hora,
            espacial,
            registro.ler_para_indicadores(tuple(nomes), desde),
            pasta / "snapshots",
            pasta / "keys" / "visor.key",
        )

    fontes = {"ida": video.resolve()}
    if video_volta is not None:
        fontes["volta"] = video_volta.resolve()
    midia = Midia(
        pasta / "recordings",
        pasta / "snapshots",
        consultar,
        chave=pasta / "keys" / "visor.key",
        linha_tempo=consultar_linha,
        fontes=fontes,
    )
    midia.preparar_amostras()
    servico = Servico(lugar_vista, estado, host, porta, midia)
    servico.iniciar()
    print(f"painel em http://127.0.0.1:{servico.porta}", flush=True)
    if host == "0.0.0.0":
        for ip in enderecos_da_casa():
            print(f"painel na rede da casa: http://{ip}:{servico.porta}", flush=True)
    if segundos > 0:
        temporizador = threading.Timer(segundos, parar.set)
        temporizador.daemon = True
        temporizador.start()
    trabalhador = threading.Thread(
        target=_processar,
        kwargs={
            "video": video,
            "cena": cena,
            "fuso": fuso,
            "largura_max": largura_max,
            "modelo": modelo,
            "limiar": limiar,
            "fps_rastreador": fps_rastreador,
            "lugar_vista": lugar_vista,
            "estado": estado,
            "parar": parar,
            "registro": registro,
            "pasta": pasta,
            "cota": limite,
            "segmento_segundos": segmento_segundos,
            "fps_gravacao": fps_gravacao,
            "perfil_carregado": perfil_carregado,
            "grupos": grupos,
            "video_volta": video_volta,
            "cena_volta": cena_volta,
            "espacial": espacial,
            "midia": midia,
        },
        name="processar",
        daemon=True,
    )
    trabalhador.start()
    try:
        while not parar.wait(0.5):
            if estado.erro:
                break
    except KeyboardInterrupt:
        parar.set()
    finally:
        parar.set()
        trabalhador.join(timeout=8)
        servico.fechar()
        registro.fechar()
        fechar = getattr(espacial, "fechar", None)
        if fechar is not None:
            fechar()
    if estado.erro:
        print(estado.erro, flush=True)
        return 1
    return 0


def _processar(
    *,
    video: Path,
    cena: dict[str, object],
    fuso: ZoneInfo,
    largura_max: int,
    modelo: str | None,
    limiar: float | None,
    fps_rastreador: float,
    lugar_vista: Lugar,
    estado: EstadoPainel,
    parar: threading.Event,
    registro: Registro,
    pasta: Path,
    cota: int,
    segmento_segundos: float,
    fps_gravacao: float,
    perfil_carregado: Perfil | None,
    grupos: Path | None,
    video_volta: Path | None = None,
    cena_volta: dict[str, object] | None = None,
    espacial: object | None = None,
    midia: object | None = None,
) -> None:
    if video_volta is not None and cena_volta is not None:
        _processar_par(
            video=video,
            cena=cena,
            video_volta=video_volta,
            cena_volta=cena_volta,
            fuso=fuso,
            largura_max=largura_max,
            modelo=modelo,
            limiar=limiar,
            fps_rastreador=fps_rastreador,
            lugar_vista=lugar_vista,
            estado=estado,
            parar=parar,
            registro=registro,
            pasta=pasta,
            cota=cota,
            segmento_segundos=segmento_segundos,
            fps_gravacao=fps_gravacao,
            perfil_carregado=perfil_carregado,
            grupos=grupos,
            espacial=espacial,
            midia=midia,
        )
        return
    from vision.detection.rfdetr import DetectorRfDetr
    from vision.detection.tipos import classes_conhecidas
    from vision.tracking.bytetrack import RastreadorByteTrack
    from vision.zones.linha import ContadorLinha

    leitor: LeitorFfmpeg | None = None
    fonte: FonteArquivo | None = None
    publicador: threading.Thread | None = None
    gravador: Gravador | None = None
    try:
        camera = str(cena.get("camera") or "rua")
        tamanho = modelo or str(cena.get("modelo") or "small")
        limiar_deteccao = float(cena.get("limiar") if limiar is None else limiar)
        leitor = LeitorFfmpeg(video)
        linhas, ancora = linhas_da_cena(cena, leitor.largura, leitor.altura)
        classes_linha: set[str] = set()
        for linha in linhas:
            classes_linha.update(linha.classes)
        estado.definir(camera=camera, carregando=True, altura_m=da_cena(cena).altura_m)
        detector = DetectorRfDetr(
            tamanho=tamanho,
            limiar=limiar_deteccao,
            classes=classes_conhecidas(),
            lado=int(cena.get("lado_recorte") or 0),
            passo=int(cena.get("passo_recorte") or 0),
            limiar_nms=float(cena.get("limiar_nms") or 0.5),
            lote=int(cena.get("lote") or 4),
        )
        if parar.is_set():
            return
        if midia is not None:
            midia.concluir_modelos(detector)
        rastreador = RastreadorByteTrack(
            fps=fps_rastreador,
            ancora=ancora,
            limiar_trilha=float(cena.get("limiar_trilha") or 0.4),
            perdido=max(1, round(fps_rastreador)),
        )
        rastreador_mapa = RastreadorByteTrack(
            fps=fps_rastreador,
            ancora=ancora,
            limiar_trilha=float(cena.get("limiar_trilha") or 0.4),
            perdido=max(1, round(fps_rastreador)),
        )
        contador = ContadorLinha(linhas, ancora=ancora)
        ajuste = AjusteAltura(da_cena(cena))
        dados_grupo = carregar(grupos) if grupos is not None and grupos.is_file() else {}
        agrupador = Agrupador(limites_de(dados_grupo))
        limiar_parada = perfil_carregado.limiar_parada if perfil_carregado is not None else 0.15
        gravador = Gravador(
            pasta / "recordings",
            pasta,
            camera,
            fps=fps_gravacao,
            largura_max=largura_max,
            segmento_segundos=segmento_segundos,
            cota=cota,
        )
        lugar_quadro: SlotRecente = SlotRecente()
        fonte = FonteArquivo(leitor, camera, laco=True)
        memoria = Memoria(_papel(cena))

        def publicar() -> None:
            assert fonte is not None
            try:
                for quadro in fonte:
                    if parar.is_set():
                        break
                    lugar_quadro.publicar(quadro)
            finally:
                fonte.fechar()

        publicador = threading.Thread(target=publicar, name="fonte", daemon=True)
        publicador.start()
        estado.definir(carregando=False, gravando=gravador.ativo, gravacao="ligada" if gravador.ativo else "falhou")
        janela: deque[float] = deque(maxlen=20)
        quadros = 0
        contagens: tuple[tuple[str, int], ...] = ()
        eventos: tuple[tuple[str, ...], ...] = ()
        via = Via()
        while not parar.is_set():
            quadro = lugar_quadro.pegar(0.5)
            if quadro is None:
                continue
            achados = detector.detectar(quadro)
            trilhas = rastreador.atualizar([item for item in achados if item.classe in classes_linha])
            trilhas_mapa = rastreador_mapa.atualizar(achados)
            cruzamentos = contador.observar(trilhas, quadro.carimbo)
            pessoas = [item.caixa for item in achados if item.classe == "pessoa"]
            imagem = quadro.imagem
            dia = datetime.now(fuso).date().isoformat()
            ajuste.observar(pessoas, quadro.altura)
            agrupador.escala_m_px = ajuste.atual.escala_m_px
            agrupador.observar(
                [(trilha.id, *trilha.caixa.ancora(ancora)) for trilha in trilhas if trilha.classe == "pessoa"],
                quadro.carimbo,
                dia,
            )
            if cruzamentos:
                for cruzamento in cruzamentos:
                    grupo_id, tamanho_grupo = agrupador.membro(cruzamento.trilha_id)
                    foto = _foto_da_passagem(
                        imagem,
                        quadro.largura,
                        quadro.altura,
                        pasta / "snapshots",
                        camera,
                        cruzamento.trilha_id,
                        largura_max,
                        pinos_de(trilhas_mapa, quadro.largura, quadro.altura, camera, _papel(cena)),
                        pasta / "keys" / "visor.key",
                        espacial,
                    )
                    registro.gravar(
                        camera,
                        cruzamento,
                        foto=foto,
                        grupo_id=grupo_id,
                        tamanho_grupo=tamanho_grupo,
                        velocidade_relativa=agrupador.velocidade_relativa(cruzamento.trilha_id),
                        parou_na_zona=agrupador.parou(cruzamento.trilha_id, limiar_parada),
                    )
                    liberar_cota(pasta, cota)
                contagens, eventos = _atualizar_lista(registro, camera, fuso, perfil_carregado)
            gravador.escrever(imagem, quadro.largura, quadro.altura, quadro.carimbo)
            if gravador.erro and estado.gravacao != "falhou":
                print(f"gravação: {gravador.erro}", flush=True)
            try:
                janela.append(time.perf_counter())
                ritmo = 0.0
                if len(janela) >= 2:
                    ritmo = (len(janela) - 1) / (janela[-1] - janela[0])
                papel = _papel(cena)
                pinos = pinos_de(trilhas_mapa, quadro.largura, quadro.altura, camera, papel)
                via.observar(trilhas_mapa, quadro.largura, quadro.altura, papel)
                vista = montar(
                    imagem,
                    quadro.largura,
                    quadro.altura,
                    quadro.carimbo,
                    camera,
                    trilhas_mapa,
                    linhas,
                    contagens,
                    eventos,
                    ritmo,
                    largura_max=largura_max,
                    gravando=gravador.ativo and not gravador.erro,
                    gravacao="ligada" if gravador.ativo and not gravador.erro else "falhou",
                    posicao=quadro.posicao,
                    acumulado=memoria.observar(pinos, quadro.carimbo, quadro.posicao),
                )
                vista = _com_via(com_mapa(vista, pinos, papel), via)
            except Exception as erro:
                estado.definir(recusados=estado.recusados + 1)
                if estado.recusados == 1:
                    print(f"quadro recusado: {erro}", flush=True)
                continue
            lugar_vista.publicar(_com_pessoas(vista, registro, fuso))
            quadros += 1
            estado.definir(
                fps=ritmo,
                quadros=quadros,
                contagens=contagens,
                carregando=False,
                gravando=gravador.ativo and not gravador.erro,
                gravacao="ligada" if gravador.ativo and not gravador.erro else "falhou",
                altura_m=ajuste.atual.altura_m,
            )
            if quadros == 1 or quadros % 10 == 0:
                print(f"quadros {quadros}  ritmo {ritmo:.2f} fps", flush=True)
    except Exception as erro:
        estado.definir(erro=str(erro), carregando=False)
        parar.set()
    finally:
        parar.set()
        if gravador is not None:
            gravador.fechar()
        if publicador is not None:
            publicador.join(timeout=2)
        elif leitor is not None:
            leitor.fechar()


class _Posto:
    def __init__(self) -> None:
        self.cena: dict[str, object] = {}
        self.papel = "ida"
        self.camera = "ida"
        self.ancora = "base"
        self.classes_linha: set[str] = set()
        self.linhas: list = []
        self.rastreador: object
        self.rastreador_mapa: object
        self.contador: object
        self.ajuste: AjusteAltura
        self.agrupador: Agrupador
        self.gravador: Gravador
        self.lugar: SlotRecente
        self.leitor: LeitorFfmpeg
        self.fonte: FonteArquivo
        self.publicador: threading.Thread
        self.limiar_parada = 0.15
        self.contagens: tuple[tuple[str, int], ...] = ()
        self.eventos: tuple[tuple[str, ...], ...] = ()
        self.memoria = Memoria("ida")

    def fechar(self) -> None:
        gravador = getattr(self, "gravador", None)
        if gravador is not None:
            gravador.fechar()
        publicador = getattr(self, "publicador", None)
        if publicador is not None and publicador.ident is not None:
            publicador.join(timeout=2)
        else:
            leitor = getattr(self, "leitor", None)
            if leitor is not None:
                leitor.fechar()


def _abrir_posto(
    caminho: Path,
    cena: dict[str, object],
    *,
    fuso: ZoneInfo,
    largura_max: int,
    fps_rastreador: float,
    pasta: Path,
    cota: int,
    segmento_segundos: float,
    fps_gravacao: float,
    grupos: Path | None,
    perfil_carregado: Perfil | None,
    rastreador_cls: type,
    contador_cls: type,
) -> _Posto:
    posto = _Posto()
    posto.cena = cena
    posto.papel = _papel(cena)
    posto.camera = str(cena.get("camera") or posto.papel)
    posto.leitor = LeitorFfmpeg(caminho)
    posto.linhas, posto.ancora = linhas_da_cena(cena, posto.leitor.largura, posto.leitor.altura)
    for linha in posto.linhas:
        posto.classes_linha.update(linha.classes)
    posto.rastreador = rastreador_cls(
        fps=fps_rastreador,
        ancora=posto.ancora,
        limiar_trilha=float(cena.get("limiar_trilha") or 0.4),
        perdido=max(1, round(fps_rastreador)),
    )
    posto.rastreador_mapa = rastreador_cls(
        fps=fps_rastreador,
        ancora=posto.ancora,
        limiar_trilha=float(cena.get("limiar_trilha") or 0.4),
        perdido=max(1, round(fps_rastreador)),
    )
    posto.contador = contador_cls(posto.linhas, ancora=posto.ancora)
    posto.ajuste = AjusteAltura(da_cena(cena))
    dados_grupo = carregar(grupos) if grupos is not None and grupos.is_file() else {}
    posto.agrupador = Agrupador(limites_de(dados_grupo))
    posto.limiar_parada = perfil_carregado.limiar_parada if perfil_carregado is not None else 0.15
    posto.gravador = Gravador(
        pasta / "recordings",
        pasta,
        posto.camera,
        fps=fps_gravacao,
        largura_max=largura_max,
        segmento_segundos=segmento_segundos,
        cota=cota,
    )
    posto.lugar = SlotRecente()
    posto.fonte = FonteArquivo(posto.leitor, posto.camera, laco=True)
    posto.memoria = Memoria(posto.papel)

    def publicar() -> None:
        try:
            for quadro in posto.fonte:
                posto.lugar.publicar(quadro)
        finally:
            posto.fonte.fechar()

    posto.publicador = threading.Thread(target=publicar, name=posto.camera, daemon=True)
    return posto


def _quadro_do_posto(posto, quadro, detector, fuso, largura_max, registro, pasta, cota, perfil_carregado, espacial=None, via=None):
    achados = detector.detectar(quadro)
    trilhas = posto.rastreador.atualizar([item for item in achados if item.classe in posto.classes_linha])
    trilhas_mapa = posto.rastreador_mapa.atualizar(achados)
    cruzamentos = posto.contador.observar(trilhas, quadro.carimbo)
    pessoas = [item.caixa for item in achados if item.classe == "pessoa"]
    imagem = quadro.imagem
    dia = datetime.now(fuso).date().isoformat()
    posto.ajuste.observar(pessoas, quadro.altura)
    posto.agrupador.escala_m_px = posto.ajuste.atual.escala_m_px
    posto.agrupador.observar(
        [(trilha.id, *trilha.caixa.ancora(posto.ancora)) for trilha in trilhas if trilha.classe == "pessoa"],
        quadro.carimbo,
        dia,
    )
    if cruzamentos:
        for cruzamento in cruzamentos:
            grupo_id, tamanho_grupo = posto.agrupador.membro(cruzamento.trilha_id)
            foto = _foto_da_passagem(
                imagem,
                quadro.largura,
                quadro.altura,
                pasta / "snapshots",
                posto.camera,
                cruzamento.trilha_id,
                largura_max,
                pinos_de(trilhas_mapa, quadro.largura, quadro.altura, posto.camera, posto.papel),
                pasta / "keys" / "visor.key",
                espacial,
            )
            registro.gravar(
                posto.camera,
                cruzamento,
                foto=foto,
                grupo_id=grupo_id,
                tamanho_grupo=tamanho_grupo,
                velocidade_relativa=posto.agrupador.velocidade_relativa(cruzamento.trilha_id),
                parou_na_zona=posto.agrupador.parou(cruzamento.trilha_id, posto.limiar_parada),
            )
            liberar_cota(pasta, cota)
        posto.contagens, posto.eventos = _atualizar_lista(registro, posto.camera, fuso, perfil_carregado)
    posto.gravador.escrever(imagem, quadro.largura, quadro.altura, quadro.carimbo)
    pinos = pinos_de(trilhas_mapa, quadro.largura, quadro.altura, posto.camera, posto.papel)
    if via is not None:
        via.observar(trilhas_mapa, quadro.largura, quadro.altura, posto.papel)
    vista = montar(
        imagem,
        quadro.largura,
        quadro.altura,
        quadro.carimbo,
        posto.camera,
        trilhas_mapa,
        posto.linhas,
        posto.contagens,
        posto.eventos,
        0.0,
        largura_max=largura_max,
        gravando=posto.gravador.ativo and not posto.gravador.erro,
        gravacao="ligada" if posto.gravador.ativo and not posto.gravador.erro else "falhou",
        posicao=quadro.posicao,
        acumulado=posto.memoria.observar(pinos, quadro.carimbo, quadro.posicao),
    )
    return com_mapa(vista, pinos, posto.papel)


def _papel(cena: dict[str, object]) -> str:
    papel = str(cena.get("papel") or "ida")
    if papel not in {"ida", "volta"}:
        raise ValueError("papel da câmera é ida ou volta")
    return papel


def _processar_par(
    *,
    video: Path,
    cena: dict[str, object],
    video_volta: Path,
    cena_volta: dict[str, object],
    fuso: ZoneInfo,
    largura_max: int,
    modelo: str | None,
    limiar: float | None,
    fps_rastreador: float,
    lugar_vista: Lugar,
    estado: EstadoPainel,
    parar: threading.Event,
    registro: Registro,
    pasta: Path,
    cota: int,
    segmento_segundos: float,
    fps_gravacao: float,
    perfil_carregado: Perfil | None,
    grupos: Path | None,
    espacial: object | None = None,
    midia: object | None = None,
) -> None:
    from vision.detection.rfdetr import DetectorRfDetr
    from vision.detection.tipos import classes_conhecidas
    from vision.tracking.bytetrack import RastreadorByteTrack
    from vision.zones.linha import ContadorLinha

    postos: list[_Posto] = []
    try:
        tamanho = modelo or str(cena.get("modelo") or "small")
        limiar_deteccao = float(cena.get("limiar") if limiar is None else limiar)
        estado.definir(camera="ida + volta", carregando=True, altura_m=da_cena(cena).altura_m)
        detector = DetectorRfDetr(
            tamanho=tamanho,
            limiar=limiar_deteccao,
            classes=classes_conhecidas(),
            lado=int(cena.get("lado_recorte") or 0),
            passo=int(cena.get("passo_recorte") or 0),
            limiar_nms=float(cena.get("limiar_nms") or 0.5),
            lote=int(cena.get("lote") or 4),
        )
        if parar.is_set():
            return
        if midia is not None:
            midia.concluir_modelos(detector)
        for caminho, dados in ((video, cena), (video_volta, cena_volta)):
            postos.append(
                _abrir_posto(
                    caminho,
                    dados,
                    fuso=fuso,
                    largura_max=largura_max,
                    fps_rastreador=fps_rastreador,
                    pasta=pasta,
                    cota=cota,
                    segmento_segundos=segmento_segundos,
                    fps_gravacao=fps_gravacao,
                    grupos=grupos,
                    perfil_carregado=perfil_carregado,
                    rastreador_cls=RastreadorByteTrack,
                    contador_cls=ContadorLinha,
                )
            )
        for posto in postos:
            posto.publicador.start()
        estado.definir(carregando=False, gravando=all(p.gravador.ativo for p in postos))
        janela: deque[float] = deque(maxlen=20)
        quadros = 0
        via = Via()
        while not parar.is_set():
            vistas = []
            for indice, posto in enumerate(postos):
                quadro = posto.lugar.pegar(0.25 if indice == 0 else 0.02)
                if quadro is None:
                    continue
                vista = _quadro_do_posto(
                    posto,
                    quadro,
                    detector,
                    fuso,
                    largura_max,
                    registro,
                    pasta,
                    cota,
                    perfil_carregado,
                    espacial,
                    via,
                )
                if vista is not None:
                    vistas.append(vista)
            if not vistas:
                continue
            janela.append(time.perf_counter())
            ritmo = 0.0
            if len(janela) >= 2:
                ritmo = (len(janela) - 1) / (janela[-1] - janela[0])
            combinada = _com_pessoas(
                _com_via(combinar([replace_fps(item, ritmo) for item in vistas]), via),
                registro,
                fuso,
            )
            lugar_vista.publicar(combinada)
            quadros += 1
            estado.definir(
                fps=ritmo,
                quadros=quadros,
                contagens=combinada.contagens,
                carregando=False,
                gravando=combinada.gravando,
                gravacao=combinada.gravacao,
            )
            if quadros == 1 or quadros % 10 == 0:
                print(f"quadros {quadros}  ritmo {ritmo:.2f} fps", flush=True)
    except Exception as erro:
        estado.definir(erro=str(erro), carregando=False)
        parar.set()
    finally:
        parar.set()
        for posto in postos:
            posto.fechar()


def replace_fps(vista, ritmo: float):
    from dataclasses import replace

    return replace(vista, fps=ritmo)


def _com_pessoas(vista, registro: Registro, fuso: ZoneInfo):
    from dataclasses import replace

    return replace(vista, pessoas=registro.pessoas_mapeadas(inicio_do_dia(fuso)))


def _com_via(vista, via: Via):
    from dataclasses import replace

    return replace(vista, via=tuple(via.eixo()))


def _foto_da_passagem(
    imagem: bytes,
    largura: int,
    altura: int,
    pasta: Path,
    camera: str,
    trilha_id: int,
    largura_max: int,
    pinos: list,
    chave: Path,
    espacial: object | None,
) -> str | None:
    from vision.storage.selo import carregar_chave
    from vision.storage.transito import colecao

    seguro = "".join(caractere if caractere.isalnum() or caractere in "-_" else "-" for caractere in camera) or "camera"
    selo = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    nome = f"{seguro}/{selo}-{trilha_id}.png"
    documento = colecao(pinos)
    try:
        foto = salvar(
            imagem,
            largura,
            altura,
            pasta,
            nome,
            largura_max=largura_max,
            transito=documento,
            chave=carregar_chave(chave),
        )
    except (OSError, ValueError) as erro:
        print(f"foto recusada: {erro}", flush=True)
        return None
    gravar = getattr(espacial, "gravar", None)
    if gravar is not None:
        try:
            gravar(camera, datetime.now(timezone.utc), foto, documento)
        except Exception as erro:
            print(f"espacial: {erro}", flush=True)
    return foto


def _atualizar_lista(
    registro: Registro,
    camera: str,
    fuso: ZoneInfo,
    perfil: Perfil | None,
) -> tuple[tuple[tuple[str, int], ...], tuple[tuple[str, ...], ...]]:
    if perfil is not None:
        aplicar(registro, perfil, fuso, camera)
    desde = inicio_do_dia(fuso)
    return registro.totais(camera, desde), registro.recentes(camera, 8, fuso)


def liberar_cota(pasta: Path, cota: int) -> None:
    from vision.storage.cota import liberar

    liberar(pasta, cota)


def configuracao_do_painel(caminho: Path | None = None) -> dict[str, object]:
    return carregar(caminho)
