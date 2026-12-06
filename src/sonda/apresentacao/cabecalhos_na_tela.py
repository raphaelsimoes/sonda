"""O cabeçalho de cada tela (título grande e linha de apoio), em texto pronto. Sem NiceGUI.

O título é o nome do item do menu; a linha de apoio resume o estado da tela e reaproveita os textos
dos módulos `*_na_tela`, sem o ponto final (é um subtítulo, não uma frase solta).
"""

from collections.abc import Sequence

from sonda.aplicacao.portas import RepositorioPalavras
from sonda.apresentacao.configuracao_na_tela import resumo_da_configuracao
from sonda.apresentacao.menu_na_tela import GRUPOS_DO_MENU, ITENS_DE_BAIXO
from sonda.apresentacao.palavras_na_tela import resumo_das_palavras
from sonda.apresentacao.tela_meu_canal import FiltroDeTipo
from sonda.apresentacao.tela_nicho import montar_tela_nicho
from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.dominio.modelos import Canal

TITULOS_DAS_TELAS = {
    item.rotulo: item.rotulo for item in (*(i for g in GRUPOS_DO_MENU for i in g.itens), *ITENS_DE_BAIXO)
}
APOIO_DO_DESCOBRIR = "Busca canais do nicho pelas suas palavras-chave; é a única parte que gasta a cota de busca"
APOIO_DA_AJUDA_DA_IA = "Monte o pacote de dados e leve à IA que você usa. O app não envia nada: você copia e cola."
APOIO_DOS_AJUSTES = "Aparência do app e limite de poucos dados do CTR"


def sem_ponto_final(texto: str) -> str:
    return texto[:-1] if texto.endswith(".") else texto


def apoio_do_nicho(canais: Sequence[Canal]) -> str:
    return sem_ponto_final(montar_tela_nicho(canais, None, FiltroDeTipo.TODOS).resumo_da_lista)


def apoio_dos_candidatos(quantos: int) -> str:
    if quantos == 0:
        return "Nenhum candidato a decidir"
    return f"{quantos} candidato a decidir" if quantos == 1 else f"{quantos} candidatos a decidir"


def apoio_das_palavras(repositorio: RepositorioPalavras) -> str:
    return sem_ponto_final(resumo_das_palavras(repositorio))


def apoio_da_configuracao(estado: EstadoConfiguracao) -> str:
    return sem_ponto_final(resumo_da_configuracao(estado))
