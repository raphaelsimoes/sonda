"""O menu lateral do app: grupos, itens, contador de pendentes e opções da janela. Sem NiceGUI."""

import unicodedata
from dataclasses import dataclass
from pathlib import Path

from sonda.aplicacao.gerenciar_candidatos import candidatos_para_decidir
from sonda.aplicacao.portas import RepositorioCandidatos

TAMANHO_DO_CONTADOR_MAXIMO = 999
TAMANHO_MINIMO_DA_JANELA = (960, 600)
ICONE_DA_JANELA = Path(__file__).parent / "assets" / "sonda-simples.ico"
URL_DO_LOGO = "/sonda-assets/sonda-simples-256.png"  # 38 px no menu; o arquivo é 256 para ficar nítido


@dataclass(frozen=True)
class ItemDoMenu:
    rotulo: str  # também é o nome do painel que o item abre
    icone: str  # nome de ícone do Material, que o Quasar já traz
    com_contador: bool = False


@dataclass(frozen=True)
class GrupoDoMenu:
    nome: str
    itens: tuple[ItemDoMenu, ...]


GRUPOS_DO_MENU = (
    GrupoDoMenu("Análise", (ItemDoMenu("Meu canal", "show_chart"), ItemDoMenu("Nicho", "track_changes"))),
    GrupoDoMenu(
        "Busca",
        (
            ItemDoMenu("Candidatos", "fact_check", com_contador=True),
            ItemDoMenu("Palavras-chave", "format_list_bulleted"),
            ItemDoMenu("Descobrir", "search"),
        ),
    ),
    GrupoDoMenu("Decidir", (ItemDoMenu("Ajuda da IA", "auto_awesome"),)),
)
ITENS_DE_BAIXO = (ItemDoMenu("Configuração", "build"), ItemDoMenu("Ajustes", "tune"))


def marcador_do_menu(rotulo: str) -> str:
    """Marcador de teste do item (sem espaço nem acento): `Meu canal` vira `menu-meu-canal`."""
    sem_acento = unicodedata.normalize("NFKD", rotulo).encode("ascii", "ignore").decode()
    return "menu-" + sem_acento.lower().replace(" ", "-")


def contador_de_pendentes(candidatos: RepositorioCandidatos) -> int:
    """Quantos candidatos esperam decisão (novos e adiados): o número do item Candidatos."""
    return len(candidatos_para_decidir(candidatos))


def texto_do_contador(quantos: int) -> str:
    if quantos <= 0:
        return ""
    return str(quantos) if quantos <= TAMANHO_DO_CONTADOR_MAXIMO else f"{TAMANHO_DO_CONTADOR_MAXIMO}+"


def chave_inicial(falta_configurar: bool) -> str:
    """A tela em que o app abre: direto na Configuração enquanto falta algo."""
    return "Configuração" if falta_configurar else "Meu canal"


def opcoes_da_janela() -> tuple[dict, dict]:
    """(window_args, start_args) do modo nativo: tamanho mínimo e ícone da janela."""
    return {"min_size": TAMANHO_MINIMO_DA_JANELA}, {"icon": str(ICONE_DA_JANELA)}
