"""Linha de comando da Sonda (fase 1)."""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime

from sonda import composicao
from sonda.aplicacao.calcular_outliers import calcular_outliers
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Outlier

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


def _outliers(args: argparse.Namespace) -> int:
    if not args.canal:
        print(
            "Informe ao menos um --canal (a lista de acompanhamento ainda não existe).",
            file=sys.stderr,
        )
        return 1
    config = composicao.configuracao()
    outliers = calcular_outliers(
        composicao.fonte_de_videos(), args.canal, config.limiares, datetime.now(UTC)
    )
    if not outliers:
        print("Nenhum outlier encontrado.")
    for outlier in outliers:
        print(_linha(outlier))
    return 0


def _linha(outlier: Outlier) -> str:
    video = outlier.video
    views = f"{video.views:,}".replace(",", ".")
    data = video.publicado_em.strftime("%d/%m/%Y")
    return (
        f"{outlier.razao:6.1f}x  {video.tipo:<6} {views:>12} views  {data}  "
        f"[{video.canal_nome}] {video.titulo}\n"
        f"{'':9}https://youtu.be/{video.id}"
    )


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sonda",
        description="Sonda o canal e o nicho para ajudar a escolher o próximo vídeo.",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True, metavar="comando")
    for nome, ajuda in SUBCOMANDOS.items():
        subparser = subparsers.add_parser(nome, help=ajuda, description=ajuda)
        subparser.set_defaults(executar=_ainda_nao_implementado)
    outliers = subparsers.choices["outliers"]
    outliers.add_argument(
        "--canal", action="append", default=[], help="ID do canal (UC...); pode repetir."
    )
    outliers.set_defaults(executar=_outliers)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    try:
        return args.executar(args)
    except ErroSonda as erro:
        print(erro, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
