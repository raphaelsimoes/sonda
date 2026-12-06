import pytest

from sonda.apresentacao.lista_na_tela import (
    TEXTO_DO_CUSTO_DE_ADICIONAR,
    adicionar_varios,
    linhas_do_resultado,
    remover_varios,
    separar_ids,
)
from sonda.dominio.erros import CanalNaoEncontrado, ErroSonda
from sonda.dominio.modelos import Canal


class _Repositorio:
    def __init__(self, canais: list[Canal] | None = None) -> None:
        self.canais = list(canais or [])

    def carregar(self) -> list[Canal]:
        return list(self.canais)

    def salvar(self, canais: list[Canal]) -> None:
        self.canais = list(canais)


class _Fonte:
    def __init__(self, existentes: dict[str, str], cota_acabou_em: str | None = None) -> None:
        self.existentes, self.cota_acabou_em, self.chamadas = existentes, cota_acabou_em, []

    def canal(self, canal_id: str) -> Canal:
        self.chamadas.append(canal_id)
        if canal_id == self.cota_acabou_em:
            raise ErroSonda("A cota da Data API acabou por hoje.")
        if canal_id not in self.existentes:
            raise CanalNaoEncontrado(f"Não achei o canal {canal_id}.")
        return Canal(canal_id, self.existentes[canal_id])


def test_separa_ids_por_espaco_virgula_ponto_e_virgula_e_linha_sem_repetir() -> None:
    texto = "UC1, UC2;UC3\nUC1   UC4\r\n"

    assert separar_ids(texto) == ["UC1", "UC2", "UC3", "UC4"]
    assert separar_ids("   ") == []


def test_adicionar_varios_valida_cada_um_e_junta_no_fim_da_lista() -> None:
    repositorio = _Repositorio([Canal("UC0", "Antigo")])
    fonte = _Fonte({"UC1": "Um", "UC2": "Dois"})

    resultado = adicionar_varios(["UC1", "UC2"], repositorio, fonte)

    assert [c.id for c in resultado.canais] == ["UC1", "UC2"] and resultado.falhas == []
    assert [c.id for c in repositorio.canais] == ["UC0", "UC1", "UC2"]


def test_um_que_falha_nao_impede_os_outros_e_aparece_nas_falhas() -> None:
    repositorio = _Repositorio([Canal("UC0", "Antigo")])
    fonte = _Fonte({"UC1": "Um"})

    resultado = adicionar_varios(["UC0", "UCx", "UC1"], repositorio, fonte)

    assert [c.id for c in resultado.canais] == ["UC1"]
    assert resultado.falhas == ["O canal UC0 já está na lista.", "Não achei o canal UCx."]
    assert fonte.chamadas == ["UCx", "UC1"]  # o que já estava na lista não gasta cota


def test_erro_geral_como_cota_interrompe_tudo_mas_guarda_o_que_ja_entrou() -> None:
    repositorio = _Repositorio()
    fonte = _Fonte({"UC1": "Um", "UC3": "Três"}, cota_acabou_em="UC2")

    with pytest.raises(ErroSonda, match="cota"):
        adicionar_varios(["UC1", "UC2", "UC3"], repositorio, fonte)

    assert [c.id for c in repositorio.canais] == ["UC1"]
    assert fonte.chamadas == ["UC1", "UC2"]


def test_remover_varios_tira_da_lista_e_avisa_dos_que_nao_estavam() -> None:
    repositorio = _Repositorio([Canal("UC1", "Um"), Canal("UC2", "Dois"), Canal("UC3", "Três")])

    resultado = remover_varios(["UC1", "UC3", "UCx"], repositorio)

    assert [c.id for c in resultado.canais] == ["UC1", "UC3"]
    assert resultado.falhas == ["O canal UCx não está na lista."]
    assert [c.id for c in repositorio.canais] == ["UC2"]


def test_linhas_do_resultado_dizem_quem_entrou_quem_saiu_e_quem_falhou() -> None:
    repositorio = _Repositorio()
    resultado = adicionar_varios(["UC1", "UCx"], repositorio, _Fonte({"UC1": "Um"}))

    linhas = linhas_do_resultado(resultado, "Adicionado", "Nenhum canal foi adicionado.")

    assert linhas == ["Adicionado: Um (UC1)", "Não achei o canal UCx."]
    vazio = adicionar_varios(["UCx"], _Repositorio(), _Fonte({}))
    assert linhas_do_resultado(vazio, "Adicionado", "Nenhum canal foi adicionado.")[0] == "Nenhum canal foi adicionado."


def test_o_custo_de_adicionar_e_dito_antes() -> None:
    assert "1 unidade por canal" in TEXTO_DO_CUSTO_DE_ADICIONAR
