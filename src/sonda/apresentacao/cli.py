"""Linha de comando da Sonda (fase 1)."""

import argparse
import sys
from collections.abc import Sequence

SUBCOMANDOS: dict[str, str] = {
    "canal": "Coleta as métricas do meu canal (Analytics API).",
    "descobrir": "Busca canais candidatos por palavras-chave.",
    "lista": "Mostra e edita a lista de acompanhamento.",
    "outliers": "Calcula os outliers dos canais da lista.",
    "relatorio": "Gera os relatórios .md e .csv.",
}


def _ainda_nao_implementado(args: argparse.Namespace) -> int:
    print(f"O comando '{args.comando}' ainda não foi implementado.", file=sys.stderr)
    return 1


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sonda",
        description="Sonda o canal e o nicho para ajudar a escolher o próximo vídeo.",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True, metavar="comando")
    for nome, ajuda in SUBCOMANDOS.items():
        subparser = subparsers.add_parser(nome, help=ajuda, description=ajuda)
        subparser.set_defaults(executar=_ainda_nao_implementado)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    return args.executar(args)


if __name__ == "__main__":
    sys.exit(main())
