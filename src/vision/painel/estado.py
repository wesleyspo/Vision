"""Estado que a página e o comando /estado leem. Sem imagem."""

import threading


class EstadoPainel:
    def __init__(self) -> None:
        self._trava = threading.Lock()
        self.carregando = True
        self.erro = ""
        self.camera = ""
        self.fps = 0.0
        self.quadros = 0
        self.recusados = 0
        self.contagens: tuple[tuple[str, int], ...] = ()
        self.atraso_ms: float | None = None
        self.clientes = 0
        self.gravando = False
        self.gravacao = "desligada"
        self.altura_m = 4.0

    def definir(self, **valores: object) -> None:
        with self._trava:
            for chave, valor in valores.items():
                if not hasattr(self, chave) or chave.startswith("_"):
                    raise AttributeError(chave)
                setattr(self, chave, valor)

    def anotar_atraso(self, valor: float) -> None:
        with self._trava:
            self.atraso_ms = valor

    def como_dict(self) -> dict[str, object]:
        with self._trava:
            return {
                "carregando": self.carregando,
                "erro": self.erro,
                "camera": self.camera,
                "fps": round(self.fps, 2),
                "quadros": self.quadros,
                "recusados": self.recusados,
                "contagens": [{"rotulo": rotulo, "total": total} for rotulo, total in self.contagens],
                "atraso_ms": None if self.atraso_ms is None else round(self.atraso_ms),
                "clientes": self.clientes,
                "gravando": self.gravando,
                "gravacao": self.gravacao,
                "altura_m": self.altura_m,
            }
