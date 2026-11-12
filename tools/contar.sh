#!/bin/sh
# Conta cruzamentos. Não grava imagem.
set -eu
raiz=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$raiz"
export PATH="$HOME/.local/bin:$PATH"
export HF_HOME="$raiz/data/modelos/huggingface"
export TORCH_HOME="$raiz/data/modelos/torch"
exec uv run python -m vision contar "$@"
