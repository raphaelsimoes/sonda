from datetime import UTC, date, datetime

import pytest

from sonda.aplicacao.controlar_cota_busca import FonteBuscaContada, buscas_disponiveis
from sonda.dominio.aparicoes import Achado
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Idioma

HOJE = datetime(2026, 11, 29, 15, 0, tzinfo=UTC)  # dia 29 no Pacífico
ONTEM = date(2026, 11, 28)
DIA_29 = date(2026, 11, 29)


class RegistroFalso:
    def __init__(self, usadas: dict[date, int] | None = None) -> None:
        self.usadas = dict(usadas or {})

    def buscas_do_dia(self, dia: date) -> int:
        return self.usadas.get(dia, 0)

    def somar_buscas(self, dia: date, quantidade: int) -> None:
        self.usadas[dia] = self.usadas.get(dia, 0) + quantidade


def test_dia_sem_uso_tem_o_limite_menos_a_margem() -> None:
    assert buscas_disponiveis(RegistroFalso(), 100, 0.10, HOJE) == 90


def test_desconta_o_que_ja_foi_usado_hoje() -> None:
    assert buscas_disponiveis(RegistroFalso({DIA_29: 30}), 100, 0.10, HOJE) == 60


def test_nunca_fica_negativo() -> None:
    assert buscas_disponiveis(RegistroFalso({DIA_29: 95}), 100, 0.10, HOJE) == 0


def test_uso_de_ontem_no_horario_do_pacifico_nao_conta_hoje() -> None:
    assert buscas_disponiveis(RegistroFalso({ONTEM: 90}), 100, 0.10, HOJE) == 90


def test_a_virada_do_dia_segue_o_horario_do_pacifico_e_nao_o_de_brasilia() -> None:
    # 06:00 UTC de 29/11 ainda é 28/11 no Pacífico: o uso de 28 continua valendo.
    antes_da_virada = datetime(2026, 11, 29, 6, 0, tzinfo=UTC)
    assert buscas_disponiveis(RegistroFalso({ONTEM: 90}), 100, 0.10, antes_da_virada) == 0


def test_sem_margem_o_teto_e_o_limite_inteiro() -> None:
    assert buscas_disponiveis(RegistroFalso(), 100, 0.0, HOJE) == 100


class FonteBuscaFalsa:
    def __init__(self, erro: Exception | None = None) -> None:
        self._erro = erro
        self.chamadas: list[tuple[str, Idioma, Janela | None]] = []

    def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]:
        self.chamadas.append((termo, idioma, janela))
        if self._erro:
            raise self._erro
        return [Achado("v1", "A")]


def test_a_fonte_contada_repassa_a_busca_e_devolve_o_resultado() -> None:
    fonte = FonteBuscaFalsa()
    contada = FonteBuscaContada(fonte, RegistroFalso(), lambda: HOJE)
    janela = Janela(datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 4, 1, tzinfo=UTC))
    assert contada.buscar("lovecraft", Idioma.PT, janela) == [Achado("v1", "A")]
    assert fonte.chamadas == [("lovecraft", Idioma.PT, janela)]


def test_a_fonte_contada_registra_uma_busca_por_chamada_no_dia_da_cota() -> None:
    registro = RegistroFalso()
    contada = FonteBuscaContada(FonteBuscaFalsa(), registro, lambda: HOJE)
    contada.buscar("lovecraft", Idioma.PT)
    contada.buscar("cthulhu", Idioma.PT)
    assert registro.usadas == {DIA_29: 2}


def test_a_busca_que_falha_tambem_gasta_cota_e_e_contada() -> None:
    registro = RegistroFalso()
    contada = FonteBuscaContada(FonteBuscaFalsa(erro=RuntimeError("rede")), registro, lambda: HOJE)
    with pytest.raises(RuntimeError, match="rede"):
        contada.buscar("lovecraft", Idioma.PT)
    assert registro.usadas == {DIA_29: 1}
