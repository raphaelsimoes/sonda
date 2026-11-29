"""Linha de comando da Sonda (fase 1)."""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime

from sonda import composicao
from sonda.aplicacao.calcular_outliers import calcular_outliers
from sonda.aplicacao.gerenciar_lista import adicionar_canal, listar_canais, remover_canal
from sonda.aplicacao.gerenciar_palavras import (
    adicionar_palavra,
    listar_palavras,
    remover_palavra,
)
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Canal, Outlier
from sonda.dominio.palavras import Idioma, Palavra

SUBCOMANDOS: dict[str, str] = {
    "canal": "Coleta as métricas do meu canal (Analytics API).",
    "descobrir": "Busca canais candidatos por palavras-chave.",
    "lista": "Mostra e edita a lista de acompanhamento.",
    "palavras": "Mostra e edita as palavras-chave da descoberta.",
    "outliers": "Calcula os outliers dos canais da lista.",
    "relatorio": "Gera os relatórios .md e .csv.",
}

COMO_ADICIONAR = "poetry run python -m sonda lista adicionar UC..."
COMO_ADICIONAR_PALAVRA = 'poetry run python -m sonda palavras adicionar "termo" --idioma pt'


def _ainda_nao_implementado(args: argparse.Namespace) -> int:
    print(f"O comando '{args.comando}' ainda não foi implementado.", file=sys.stderr)
    return 1


def _outliers(args: argparse.Namespace) -> int:
    canais = args.canal or [canal.id for canal in listar_canais(composicao.repositorio_lista())]
    if not canais:
        print(
            f"A lista de acompanhamento está vazia. Adicione canais com: {COMO_ADICIONAR}",
            file=sys.stderr,
        )
        return 1
    config = composicao.configuracao()
    outliers = calcular_outliers(
        composicao.fonte_de_videos(), canais, config.limiares, datetime.now(UTC)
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


def _lista(args: argparse.Namespace) -> int:
    repositorio = composicao.repositorio_lista()
    if args.acao == "adicionar":
        canal = adicionar_canal(repositorio, composicao.fonte_de_canais(), args.canal_id)
        print(f"Adicionado: {_descrever(canal)}")
    elif args.acao == "remover":
        print(f"Removido: {_descrever(remover_canal(repositorio, args.canal_id))}")
    else:
        canais = listar_canais(repositorio)
        if not canais:
            print(f"A lista está vazia. Adicione canais com: {COMO_ADICIONAR}")
        for canal in canais:
            print(_descrever(canal))
    return 0


def _descrever(canal: Canal) -> str:
    return f"{canal.id}  {canal.nome}"


def _palavras(args: argparse.Namespace) -> int:
    repositorio = composicao.repositorio_palavras()
    if args.acao == "adicionar":
        palavra = adicionar_palavra(repositorio, args.termo, args.idioma)
        print(f"Adicionada: {_descrever_palavra(palavra)}")
    elif args.acao == "remover":
        palavra = remover_palavra(repositorio, args.termo, args.idioma)
        print(f"Removida: {_descrever_palavra(palavra)}")
    else:
        palavras = listar_palavras(repositorio, args.filtro_idioma)
        if not palavras:
            print(f"Nenhuma palavra cadastrada. Adicione com: {COMO_ADICIONAR_PALAVRA}")
        for palavra in palavras:
            print(_descrever_palavra(palavra))
    return 0


def _descrever_palavra(palavra: Palavra) -> str:
    return f"[{palavra.idioma}] {palavra.termo}"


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
        "--canal",
        action="append",
        default=[],
        help="ID do canal (UC...); pode repetir. Sem ele, usa a lista de acompanhamento.",
    )
    outliers.set_defaults(executar=_outliers)
    _configurar_lista(subparsers.choices["lista"])
    _configurar_palavras(subparsers.choices["palavras"])
    return parser


def _configurar_lista(lista: argparse.ArgumentParser) -> None:
    lista.set_defaults(executar=_lista)
    acoes = lista.add_subparsers(dest="acao", metavar="acao")
    for acao, ajuda in {
        "adicionar": "Valida o canal na Data API (1 unidade de cota) e o adiciona.",
        "remover": "Tira o canal da lista.",
    }.items():
        subparser = acoes.add_parser(acao, help=ajuda, description=ajuda)
        subparser.add_argument("canal_id", help="ID do canal (UC...).")


def _idioma(texto: str) -> Idioma:
    try:
        return Idioma(texto.strip().lower())
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{texto}' não é um idioma: use pt ou en.") from None


def _configurar_palavras(palavras: argparse.ArgumentParser) -> None:
    palavras.set_defaults(executar=_palavras)
    palavras.add_argument(
        "--idioma",
        dest="filtro_idioma",
        type=_idioma,
        help="Mostra só as palavras desse idioma (pt ou en).",
    )
    acoes = palavras.add_subparsers(dest="acao", metavar="acao")
    for acao, ajuda in {
        "adicionar": "Cadastra uma palavra-chave.",
        "remover": "Tira uma palavra-chave.",
    }.items():
        subparser = acoes.add_parser(acao, help=ajuda, description=ajuda)
        subparser.add_argument("termo", help="Palavra ou expressão, entre aspas se tiver espaço.")
        subparser.add_argument("--idioma", type=_idioma, required=True, help="pt ou en.")


def main(argv: Sequence[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    try:
        return args.executar(args)
    except ErroSonda as erro:
        print(erro, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
