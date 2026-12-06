"""Permite rodar a Sonda com `python -m sonda`."""

import sys

from sonda.apresentacao.cli import executar

# O NiceGUI nativo abre a janela em outro processo, que reimporta este módulo: sem a guarda,
# o comando rodaria de novo lá dentro.
if __name__ == "__main__":
    sys.exit(executar())
