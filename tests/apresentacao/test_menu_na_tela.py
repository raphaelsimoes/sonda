from pathlib import Path

from sonda.apresentacao.menu_na_tela import (
    GRUPOS_DO_MENU,
    ITENS_DE_BAIXO,
    TAMANHO_DO_CONTADOR_MAXIMO,
    chave_inicial,
    contador_de_pendentes,
    marcador_do_menu,
    opcoes_da_janela,
    texto_do_contador,
)
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.modelos import Canal


class _Candidatos:
    def __init__(self, itens: list[Candidato]) -> None:
        self.itens = itens

    def carregar(self) -> list[Candidato]:
        return list(self.itens)

    def salvar(self, itens: list[Candidato]) -> None:
        self.itens = list(itens)


def _candidato(id_: str, decisao: Decisao) -> Candidato:
    return Candidato(Canal(id_, id_), "v", "Vídeo", 3.0, ("x",), decisao)


def test_o_menu_tem_os_grupos_analise_e_busca_e_embaixo_configuracao_e_ajustes() -> None:
    assert [(g.nome, [i.rotulo for i in g.itens]) for g in GRUPOS_DO_MENU] == [
        ("Análise", ["Meu canal", "Nicho"]),
        ("Busca", ["Candidatos", "Palavras-chave", "Descobrir"]),
        ("Decidir", ["Ajuda da IA"]),
    ]
    assert [i.rotulo for i in ITENS_DE_BAIXO] == ["Configuração", "Ajustes"]


def test_cada_item_tem_chave_unica_e_icone() -> None:
    todos = [i for g in GRUPOS_DO_MENU for i in g.itens] + list(ITENS_DE_BAIXO)

    assert len({i.rotulo for i in todos}) == len(todos)
    assert all(i.icone for i in todos)


def test_so_candidatos_tem_contador() -> None:
    com_contador = [i.rotulo for g in GRUPOS_DO_MENU for i in g.itens if i.com_contador]

    assert com_contador == ["Candidatos"]


def test_contador_conta_pendentes_e_adiados_mas_nao_aprovados_nem_rejeitados() -> None:
    fila = _Candidatos([
        _candidato("A", Decisao.PENDENTE), _candidato("B", Decisao.ADIADO),
        _candidato("C", Decisao.APROVADO), _candidato("D", Decisao.REJEITADO),
    ])

    assert contador_de_pendentes(fila) == 2


def test_texto_do_contador_some_em_zero_e_limita_numeros_enormes() -> None:
    assert texto_do_contador(0) == ""
    assert texto_do_contador(3) == "3"
    assert texto_do_contador(TAMANHO_DO_CONTADOR_MAXIMO) == str(TAMANHO_DO_CONTADOR_MAXIMO)
    assert texto_do_contador(TAMANHO_DO_CONTADOR_MAXIMO + 1) == f"{TAMANHO_DO_CONTADOR_MAXIMO}+"


def test_a_tela_inicial_e_meu_canal_ou_configuracao_se_falta_algo() -> None:
    assert chave_inicial(falta_configurar=False) == "Meu canal"
    assert chave_inicial(falta_configurar=True) == "Configuração"


def test_janela_tem_tamanho_minimo_e_icone_que_existe() -> None:
    janela, inicio = opcoes_da_janela()

    assert janela["min_size"] == (960, 600)
    assert Path(inicio["icon"]).is_file() and inicio["icon"].endswith(".ico")


def test_marcador_do_item_nao_tem_espaco_nem_acento() -> None:
    assert marcador_do_menu("Meu canal") == "menu-meu-canal"
    assert marcador_do_menu("Configuração") == "menu-configuracao"
    assert marcador_do_menu("Palavras-chave") == "menu-palavras-chave"


def test_o_logo_do_menu_existe_na_pasta_de_assets() -> None:
    from sonda.apresentacao.menu_na_tela import URL_DO_LOGO

    arquivo = Path(__file__).parents[2] / "src" / "sonda" / "apresentacao" / "assets" / URL_DO_LOGO.rsplit("/", 1)[1]
    assert arquivo.is_file()


def test_ajuda_da_ia_tem_icone_de_faiscas_e_nao_tem_contador() -> None:
    (item,) = next(g.itens for g in GRUPOS_DO_MENU if g.nome == "Decidir")

    assert (item.rotulo, item.icone, item.com_contador) == ("Ajuda da IA", "auto_awesome", False)
