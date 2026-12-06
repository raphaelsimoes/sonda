from sonda.apresentacao.cabecalhos_na_tela import (
    APOIO_DA_AJUDA_DA_IA,
    APOIO_DO_DESCOBRIR,
    APOIO_DOS_AJUSTES,
    TITULOS_DAS_TELAS,
    apoio_da_configuracao,
    apoio_das_palavras,
    apoio_do_nicho,
    apoio_dos_candidatos,
    sem_ponto_final,
)
from sonda.apresentacao.menu_na_tela import GRUPOS_DO_MENU, ITENS_DE_BAIXO
from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.dominio.modelos import Canal
from sonda.dominio.palavras import Idioma, Palavra


class _Palavras:
    def __init__(self, palavras: list[Palavra]) -> None:
        self.palavras = palavras

    def carregar(self) -> list[Palavra]:
        return list(self.palavras)

    def salvar(self, palavras: list[Palavra]) -> None:
        self.palavras = list(palavras)


def test_cada_item_do_menu_tem_um_titulo_de_tela_com_o_mesmo_nome() -> None:
    rotulos = [i.rotulo for g in GRUPOS_DO_MENU for i in g.itens] + [i.rotulo for i in ITENS_DE_BAIXO]

    assert sorted(TITULOS_DAS_TELAS) == sorted(rotulos)
    assert all(TITULOS_DAS_TELAS[r] == r for r in rotulos)


def test_sem_ponto_final_tira_so_o_ponto_do_fim() -> None:
    assert sem_ponto_final("64 canais na lista.") == "64 canais na lista"
    assert sem_ponto_final("sem ponto") == "sem ponto"
    assert sem_ponto_final("a. b.") == "a. b"


def test_apoio_do_nicho_conta_os_canais() -> None:
    assert apoio_do_nicho([]) == "A lista de acompanhamento está vazia"
    assert apoio_do_nicho([Canal("UC1", "Um")]) == "1 canal na lista de acompanhamento"
    assert apoio_do_nicho([Canal("UC1", "Um"), Canal("UC2", "Dois")]) == "2 canais na lista de acompanhamento"


def test_apoio_dos_candidatos_conta_a_fila() -> None:
    assert apoio_dos_candidatos(0) == "Nenhum candidato a decidir"
    assert apoio_dos_candidatos(1) == "1 candidato a decidir"
    assert apoio_dos_candidatos(851) == "851 candidatos a decidir"


def test_apoio_das_palavras_resume_o_cadastro() -> None:
    repo = _Palavras([Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.EN)])

    assert apoio_das_palavras(repo) == "2 palavras cadastradas (1 em português, 1 em inglês)"
    assert apoio_das_palavras(_Palavras([])) == (
        "Nenhuma palavra cadastrada. Sem palavras, a descoberta não tem o que buscar"
    )


def test_apoio_da_configuracao_diz_o_que_falta() -> None:
    assert apoio_da_configuracao(EstadoConfiguracao(chave=False, clientes=0, login=False)) == "Faltam 3 passos"
    assert apoio_da_configuracao(EstadoConfiguracao(chave=True, clientes=1, login=True)).startswith("Tudo pronto")


def test_apoios_fixos() -> None:
    assert "palavras-chave" in APOIO_DO_DESCOBRIR and "busca" in APOIO_DO_DESCOBRIR
    assert "poucos dados" in APOIO_DOS_AJUSTES.lower() and "aparência" in APOIO_DOS_AJUSTES.lower()


def test_apoio_da_ajuda_da_ia_diz_que_o_app_nao_envia_nada() -> None:
    assert APOIO_DA_AJUDA_DA_IA == (
        "Monte o pacote de dados e leve à IA que você usa. O app não envia nada: você copia e cola."
    )
