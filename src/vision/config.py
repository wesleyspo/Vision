"""Lê a configuração da aplicação. Segredos ficam no .env, não aqui."""

from pathlib import Path

import yaml


def carregar(caminho: Path | None = None) -> dict[str, object]:
    caminho = caminho or Path("config/aplicacao.yaml")
    if not caminho.is_file():
        return {}
    with caminho.open(encoding="utf-8") as arquivo:
        dados = yaml.safe_load(arquivo) or {}
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho} precisa ser um mapa")
    return dados
