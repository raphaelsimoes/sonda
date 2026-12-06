from datetime import date

from sonda.aplicacao.descobrir_candidatos import ResultadoDescoberta
from sonda.apresentacao.descobrir_na_tela import (
    OpcoesDaBusca,
    montar_plano,
    opcoes_da_tela,
    texto_da_confirmacao,
    linhas_do_resultado,
)
from sonda.dominio.candidatos import Candidato
from sonda.dominio.modelos import Canal
from sonda.dominio.palavras import Idioma, Palavra

HOJE = date(2026, 12, 6)
PALAVRAS = [Palavra("lovecraft", Idioma.PT), Palavra("cthulhu", Idioma.PT), Palavra("lovecraft", Idioma.EN)]


def test_opcoes_padrao_sao_24_meses_em_trimestres_sem_corte_de_termos() -> None:
    opcoes = opcoes_da_tela(24, 3, "Todos", 1)

    assert opcoes == OpcoesDaBusca(24, 3, None, 1)


def test_opcoes_aceitam_idioma_e_numeros_inteiros_vindos_do_campo() -> None:
    assert opcoes_da_tela(12.0, 6.0, "pt", 2.0) == OpcoesDaBusca(12, 6, Idioma.PT, 2)


def test_opcoes_invalidas_viram_mensagem_em_portugues() -> None:
    for valores in ((0, 3, "Todos", 1), (24, None, "Todos", 1), (24, 3, "Todos", 1.5), (24, 3, "Todos", -1)):
        resultado = opcoes_da_tela(*valores)
        assert resultado == "Use números inteiros de 1 em diante nos campos de período, janela e mínimo de termos."


def test_plano_conta_palavras_vezes_janelas_e_diz_o_saldo() -> None:
    plano = montar_plano(OpcoesDaBusca(24, 3, None, 1), PALAVRAS, 90, 100, 0.10, HOJE)

    assert plano.buscas == 24  # 3 palavras x 8 trimestres
    assert plano.cabe and plano.bloqueio is None
    assert plano.texto == (
        "Palavras: 3 | Janelas: 8 (de 06/12/2024 a 06/12/2026, de 3 em 3 meses). "
        "Vai gastar 24 buscas. Hoje restam 90 (limite 100, margem de segurança de 10%)."
    )


def test_filtro_de_idioma_usa_so_as_palavras_dele() -> None:
    plano = montar_plano(OpcoesDaBusca(24, 3, Idioma.EN, 1), PALAVRAS, 90, 100, 0.10, HOJE)

    assert plano.buscas == 8


def test_plano_que_nao_cabe_bloqueia_e_orienta() -> None:
    plano = montar_plano(OpcoesDaBusca(36, 1, None, 1), PALAVRAS, 90, 100, 0.10, HOJE)

    assert plano.buscas == 108
    assert not plano.cabe
    assert plano.bloqueio == (
        f"Não cabe no saldo de hoje: {plano.buscas} buscas e restam 90. "
        "Reduza o período, aumente a janela ou use menos palavras."
    )


def test_sem_palavras_bloqueia_e_manda_cadastrar() -> None:
    plano = montar_plano(OpcoesDaBusca(24, 3, None, 1), [], 90, 100, 0.10, HOJE)

    assert not plano.cabe
    assert plano.bloqueio == "Nenhuma palavra cadastrada para este idioma. Cadastre na aba Palavras-chave."


def test_confirmacao_repete_o_plano_e_avisa_do_gasto_extra_na_cota_geral() -> None:
    plano = montar_plano(OpcoesDaBusca(24, 3, None, 1), PALAVRAS, 90, 100, 0.10, HOJE)

    texto = texto_da_confirmacao(plano)

    assert "Vai gastar 24 buscas" in texto and "cota de busca" in texto
    assert "cota geral" in texto and "Candidatos" in texto


def _candidato(id_: str, razao: float) -> Candidato:
    return Candidato(Canal(id_, f"Canal {id_}"), f"v{id_}", "Vídeo", razao, ("lovecraft",))


def test_resultado_resume_buscas_candidatos_e_canais_sem_inscritos() -> None:
    resultado = ResultadoDescoberta(
        24, [_candidato("A", 4.0), _candidato("B", 9.0)], [Canal("Z", "Canal Z")]
    )

    linhas = linhas_do_resultado(resultado)

    assert linhas == [
        "Pronto: 24 buscas feitas.",
        "2 candidatos novos ou atualizados. Decida na aba Candidatos.",
        "Canais sem inscritos visíveis (ficaram de fora): Canal Z",
    ]


def test_resultado_sem_novidades_diz_isso_no_singular_e_no_plural() -> None:
    assert linhas_do_resultado(ResultadoDescoberta(1, [], [])) == ["Pronto: 1 busca feita.", "Nenhum candidato novo."]
    um = linhas_do_resultado(ResultadoDescoberta(2, [_candidato("A", 1.0)], []))
    assert um[1] == "1 candidato novo ou atualizado. Decida na aba Candidatos."


def test_plano_expoe_os_numeros_separados_e_a_fracao_do_saldo() -> None:
    plano = montar_plano(OpcoesDaBusca(24, 3, None, 1), PALAVRAS, 90, 100, 0.10, HOJE)

    assert plano.numeros == [("Palavras", "3"), ("Janelas", "8"), ("Buscas", "24"), ("Restam hoje", "90")]
    assert plano.fracao_do_saldo == 24 / 90


def test_fracao_do_saldo_trava_em_um_quando_nao_cabe_ou_nao_ha_saldo() -> None:
    estoura = montar_plano(OpcoesDaBusca(36, 1, None, 1), PALAVRAS, 90, 100, 0.10, HOJE)
    sem_saldo = montar_plano(OpcoesDaBusca(24, 3, None, 1), PALAVRAS, 0, 100, 0.10, HOJE)

    assert estoura.fracao_do_saldo == 1.0
    assert sem_saldo.fracao_do_saldo == 1.0


def test_plano_sem_palavras_tem_numeros_zerados() -> None:
    plano = montar_plano(OpcoesDaBusca(24, 3, None, 1), [], 90, 100, 0.10, HOJE)

    assert plano.numeros[0] == ("Palavras", "0") and plano.numeros[2] == ("Buscas", "0")
    assert plano.fracao_do_saldo == 0.0


def test_plano_de_erro_nao_tem_numeros() -> None:
    from sonda.apresentacao.descobrir_na_tela import PlanoDaTela

    assert PlanoDaTela(0, "", "Falhou").numeros == []
