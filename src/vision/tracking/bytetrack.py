"""ByteTrack atrás da trilha do projeto.

O pacote `trackers` é Apache 2.0. A imagem não entra no rastreador:
o ByteTrack avisa e ignora o quadro, e aqui ele nem é enviado.
"""

import inspect

import numpy as np

from vision.detection.tipos import ID_POR_NOME, NOME_POR_ID, Caixa, Deteccao
from vision.tracking.trilha import Trilha


def _criar(fps: float, perdido: int, limiar_trilha: float, iou_minimo: float):
    from trackers import ByteTrackTracker

    desejados = {
        "frame_rate": fps,
        "lost_track_buffer": perdido,
        "track_activation_threshold": limiar_trilha,
        "minimum_iou_threshold": iou_minimo,
        "minimum_consecutive_frames": 2,
        "high_conf_det_threshold": min(0.5, limiar_trilha),
    }
    aceitos = inspect.signature(ByteTrackTracker).parameters
    return ByteTrackTracker(**{chave: valor for chave, valor in desejados.items() if chave in aceitos})


class RastreadorByteTrack:
    def __init__(
        self,
        fps: float,
        ancora: str = "centro",
        perdido: int = 30,
        limiar_trilha: float = 0.4,
        iou_minimo: float = 0.2,
        memoria: int = 48,
    ) -> None:
        if fps <= 0:
            raise ValueError("fps do rastreador tem de ser positivo")
        if ancora not in {"centro", "base"}:
            raise ValueError("ancora deve ser centro ou base")
        self.ancora = ancora
        self.memoria = memoria
        self._rastreador = _criar(fps, perdido, limiar_trilha, iou_minimo)
        self._trajetoria: dict[int, list[tuple[float, float]]] = {}

    def atualizar(self, deteccoes: list[Deteccao]) -> list[Trilha]:
        import supervision as sv

        if deteccoes:
            caixas = np.array(
                [[item.caixa.x1, item.caixa.y1, item.caixa.x2, item.caixa.y2] for item in deteccoes],
                dtype=np.float32,
            )
            confianca = np.array([item.confianca for item in deteccoes], dtype=np.float32)
            classes = np.array([ID_POR_NOME[item.classe] for item in deteccoes], dtype=int)
            entrada = sv.Detections(xyxy=caixas, confidence=confianca, class_id=classes)
        else:
            entrada = sv.Detections.empty()
        saida = self._rastreador.update(entrada)
        identificadores = getattr(saida, "tracker_id", None)
        if identificadores is None or saida.xyxy is None or len(saida.xyxy) == 0:
            return []
        trilhas: list[Trilha] = []
        vistos: set[int] = set()
        for caixa, confianca, classe, identificador in zip(
            saida.xyxy,
            saida.confidence,
            saida.class_id,
            identificadores,
            strict=True,
        ):
            if identificador is None or int(identificador) < 0:
                continue
            nome = NOME_POR_ID.get(int(classe))
            if nome is None:
                continue
            trilha_id = int(identificador)
            retangulo = Caixa(*(float(valor) for valor in caixa))
            ponto = retangulo.ancora(self.ancora)
            historico = self._trajetoria.setdefault(trilha_id, [])
            historico.append(ponto)
            if len(historico) > self.memoria:
                del historico[:-self.memoria]
            vistos.add(trilha_id)
            trilhas.append(
                Trilha(
                    id=trilha_id,
                    classe=nome,
                    confianca=float(confianca),
                    caixa=retangulo,
                    trajetoria=tuple(historico),
                )
            )
        for trilha_id in [chave for chave in self._trajetoria if chave not in vistos]:
            if trilha_id not in vistos:
                self._trajetoria.pop(trilha_id, None)
        return trilhas
