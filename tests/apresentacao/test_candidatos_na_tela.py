from sonda.apresentacao.candidatos_na_tela import (
    EFEITO_DE_CADA_DECISAO,
    decidir_varios,
    linhas_de_candidatos,
)
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.modelos import Canal


class _Candidatos:
    def __init__(self, candidatos: list[Candidato]) -> None:
        self.itens = list(candidatos)

    def carregar(self) -> list[Candidato]:
        return list(self.itens)

    def salvar(self, candidatos: list[Candidato]) -> None:
        self.itens = list(candidatos)


class _Lista:
    def __init__(self, canais: list[Canal] | None = None) -> None:
        self.canais = list(canais or [])

    def carregar(self) -> list[Canal]:
        return list(self.canais)

    def salvar(self, canais: list[Canal]) -> None:
        self.canais = list(canais)


def _candidato(id_: str, razao: float, decisao: Decisao = Decisao.PENDENTE) -> Candidato:
    return Candidato(Canal(id_, f"Canal {id_}"), f"v{id_}", f"Vídeo {id_}", razao, ("lovecraft", "cthulhu"), decisao)


def test_linhas_vem_da_maior_razao_para_a_menor_so_com_pendentes_e_adiados() -> None:
    repositorio = _Candidatos([
        _candidato("A", 4.0), _candidato("B", 9.5, Decisao.ADIADO), _candidato("C", 20.0, Decisao.APROVADO),
        _candidato("D", 30.0, Decisao.REJEITADO),
    ])

    linhas = linhas_de_candidatos(repositorio)

    assert [l.canal_id for l in linhas] == ["B", "A"]
    primeira = linhas[0]
    assert (primeira.razao, primeira.canal, primeira.video) == ("9,5x", "Canal B", "Vídeo B")
    assert (primeira.termos, primeira.situacao) == ("lovecraft, cthulhu", "Adiado")
    assert primeira.endereco == "https://youtu.be/vB" and linhas[1].situacao == "Novo"


def test_aprovar_poe_na_lista_sem_gastar_cota_e_diz_o_efeito() -> None:
    candidatos, lista = _Candidatos([_candidato("A", 4.0)]), _Lista()

    resultado = decidir_varios(["A"], Decisao.APROVADO, candidatos, lista)

    assert resultado.linhas == ["Aprovado: Canal A (A): entrou na lista de acompanhamento"]
    assert [c.id for c in lista.canais] == ["A"] and resultado.desconhecidos == []
    assert candidatos.itens[0].decisao is Decisao.APROVADO


def test_aprovar_quem_ja_estava_na_lista_avisa() -> None:
    lista = _Lista([Canal("A", "Canal A")])

    resultado = decidir_varios(["A"], Decisao.APROVADO, _Candidatos([_candidato("A", 4.0)]), lista)

    assert resultado.linhas == ["Aprovado: Canal A (A): já estava na lista de acompanhamento"]


def test_rejeitar_descarta_para_sempre_e_tira_da_lista_se_estava() -> None:
    lista = _Lista([Canal("A", "Canal A")])

    resultado = decidir_varios(["A"], Decisao.REJEITADO, _Candidatos([_candidato("A", 4.0)]), lista)

    assert resultado.linhas == [
        "Rejeitado: Canal A (A): descartado para sempre: não volta como candidato; saiu da lista de acompanhamento"
    ]
    assert lista.canais == []


def test_adiar_deixa_na_fila() -> None:
    candidatos = _Candidatos([_candidato("A", 4.0)])

    resultado = decidir_varios(["A"], Decisao.ADIADO, candidatos, _Lista())

    assert resultado.linhas == ["Adiado: Canal A (A): fica para decidir depois: continua na fila de candidatos"]
    assert [l.situacao for l in linhas_de_candidatos(candidatos)] == ["Adiado"]


def test_id_desconhecido_nao_impede_os_outros() -> None:
    candidatos, lista = _Candidatos([_candidato("A", 4.0), _candidato("B", 5.0)]), _Lista()

    resultado = decidir_varios(["A", "X", "B", "A"], Decisao.APROVADO, candidatos, lista)

    assert [c.id for c in lista.canais] == ["A", "B"]
    assert resultado.desconhecidos == ["X"]
    assert len(resultado.linhas) == 2


def test_todas_as_decisoes_da_tela_tem_efeito_explicado() -> None:
    assert set(EFEITO_DE_CADA_DECISAO) == {Decisao.APROVADO, Decisao.REJEITADO, Decisao.ADIADO}


def test_linha_traz_termos_em_lista_e_codigo_da_situacao_para_as_etiquetas() -> None:
    repositorio = _Candidatos([_candidato("A", 4.0), _candidato("B", 9.5, Decisao.ADIADO)])

    linhas = {l.canal_id: l for l in linhas_de_candidatos(repositorio)}

    assert linhas["A"].termos_lista == ["lovecraft", "cthulhu"]
    assert (linhas["A"].situacao_codigo, linhas["B"].situacao_codigo) == ("novo", "adiado")


def test_texto_da_selecao_conta_os_marcados() -> None:
    from sonda.apresentacao.candidatos_na_tela import texto_da_selecao

    assert texto_da_selecao(0) == "Nenhum selecionado"
    assert texto_da_selecao(1) == "1 selecionado"
    assert texto_da_selecao(3) == "3 selecionados"


def test_botao_abrir_so_leva_ao_navegador_links_de_video_do_youtube(monkeypatch) -> None:
    from types import SimpleNamespace

    from sonda.apresentacao import painel_candidatos

    abertos: list[str] = []
    monkeypatch.setattr(painel_candidatos.webbrowser, "open", abertos.append)

    painel_candidatos.abrir_no_navegador(SimpleNamespace(args="https://youtu.be/abc"))
    painel_candidatos.abrir_no_navegador(SimpleNamespace(args="file:///C:/Windows/notepad.exe"))
    painel_candidatos.abrir_no_navegador(SimpleNamespace(args=None))

    assert abertos == ["https://youtu.be/abc"]
