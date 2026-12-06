"""Os temas do app: só dados (variáveis de CSS) e funções puras, sem NiceGUI.

O padrão é neutro, porque o app vai ser aberto a outros criadores; o tema "Gabinete do Indizível"
é a identidade do canal. Cada tema é um conjunto de variáveis de CSS com os mesmos nomes; o
`sonda.css` só usa `var(--nome)`. A cor de destaque escolhida pelo usuário troca `--destaque`, e o
texto sobre ela (`--no-destaque`) é escolhido pelo contraste.

Os valores dos temas moram AQUI e em `estilo.py` mais nada tem cor: as telas só usam nomes de papel.
"""

from dataclasses import dataclass

from sonda.dominio.cores import cor_valida, texto_sobre

__all__ = [
    "TEMAS", "TEMA_PADRAO", "Tema", "cor_valida", "css_do_tema", "ids_dos_temas", "tema_escuro",
    "texto_sobre", "variaveis_do_tema",
]

TEMA_PADRAO = "neutro-escuro"

_FONTE_NEUTRA = "'Inter', sans-serif"
_NEUTRO = {"--f-titulo": _FONTE_NEUTRA, "--f-rotulo": _FONTE_NEUTRA, "--caixa-rotulo": "none", "--esp-rotulo": ".02em"}


@dataclass(frozen=True)
class Tema:
    id: str
    nome: str
    escuro: bool
    variaveis: dict[str, str]


TEMAS: tuple[Tema, ...] = (
    Tema("neutro-escuro", "Neutro escuro", True, {
        "--fundo": "#111317", "--lateral": "#0C0E11", "--cartao": "#1A1D23", "--painel": "#15181D",
        "--campo": "#0F1115", "--linha": "#2A2F38", "--texto": "#E6E8EC", "--suave": "#9AA3AF",
        "--destaque": "#6C8CFF", "--no-destaque": "#0E1117", "--destaque2": "#2DB9A0",
        "--pilula-a": "#9DB3FF", "--pilula-b": "#6FD6C0", "--ok": "#4CC38A", "--aviso": "#E3B341",
        "--erro": "#F0786E", **_NEUTRO,
    }),
    Tema("neutro-claro", "Neutro claro", False, {
        "--fundo": "#F3F4F7", "--lateral": "#FFFFFF", "--cartao": "#FFFFFF", "--painel": "#FFFFFF",
        "--campo": "#F3F4F7", "--linha": "#E1E4EA", "--texto": "#1B1F27", "--suave": "#566070",
        "--destaque": "#3B5BDB", "--no-destaque": "#FFFFFF", "--destaque2": "#0F8A6D",
        "--pilula-a": "#2B46B0", "--pilula-b": "#0B6B54", "--ok": "#12805C", "--aviso": "#8A5B00",
        "--erro": "#B3261E", **_NEUTRO,
    }),
    Tema("gabinete", "Gabinete do Indizível", True, {
        "--fundo": "#0E1412", "--lateral": "#0A0F0D", "--cartao": "#1C2B25", "--painel": "#121C18",
        "--campo": "#0A0F0D", "--linha": "#24352E", "--texto": "#D9CBA6", "--suave": "#A9B3A4",
        "--destaque": "#B08D3C", "--no-destaque": "#0E1412", "--destaque2": "#5E9C8A",
        "--pilula-a": "#E0BC63", "--pilula-b": "#8FD0BC", "--ok": "#7FBBA8", "--aviso": "#E0BC63",
        "--erro": "#E08A80", "--f-titulo": "'Cormorant Garamond', serif",
        "--f-rotulo": "'Courier Prime', monospace", "--caixa-rotulo": "uppercase", "--esp-rotulo": ".12em",
    }),
)


def ids_dos_temas() -> tuple[str, ...]:
    return tuple(tema.id for tema in TEMAS)


def _tema(id_do_tema: str) -> Tema:
    return next((t for t in TEMAS if t.id == id_do_tema), next(t for t in TEMAS if t.id == TEMA_PADRAO))


def tema_escuro(id_do_tema: str) -> bool:
    """Se o tema liga o modo escuro do Quasar (tabelas, campos e diálogos precisam dele)."""
    return _tema(id_do_tema).escuro


def variaveis_do_tema(id_do_tema: str, destaque: str | None = None) -> dict[str, str]:
    """As variáveis do tema; tema desconhecido vira o padrão e cor inválida é ignorada."""
    variaveis = dict(_tema(id_do_tema).variaveis)
    if destaque is not None and cor_valida(destaque):
        variaveis["--destaque"] = destaque.upper()
        variaveis["--no-destaque"] = texto_sobre(destaque)
    return variaveis


def css_do_tema(id_do_tema: str, destaque: str | None = None) -> str:
    corpo = "".join(f"{nome}:{valor};" for nome, valor in variaveis_do_tema(id_do_tema, destaque).items())
    return ":root{" + corpo + "}"
