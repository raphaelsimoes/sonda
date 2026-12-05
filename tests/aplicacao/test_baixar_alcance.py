from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest

from sonda.aplicacao.baixar_alcance import baixar_alcance
from sonda.aplicacao.consultar_relatorios_alcance import SemJobDeAlcance
from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.relatorio_lote import RelatorioGerado


def _relatorio(dia: int, pronto_dia: int | None = None) -> RelatorioGerado:
    return RelatorioGerado(
        inicio=datetime(2026, 12, dia, 8, tzinfo=UTC),
        fim=datetime(2026, 12, dia + 1, 8, tzinfo=UTC),
        pronto_em=datetime(2026, 12, pronto_dia or dia + 1, 20, tzinfo=UTC),
    )


class _JobsFalsos:
    def __init__(self, relatorios: list[RelatorioGerado], com_job: bool = True) -> None:
        self._relatorios, self._com_job = relatorios, com_job

    def tipos_disponiveis(self) -> list[str]:
        raise AssertionError("não precisa listar os tipos")

    def jobs_do_tipo(self, tipo: str) -> list[str]:
        return ["job-1"] if self._com_job else []

    def criar_job(self, tipo: str, nome: str) -> str:
        raise AssertionError("baixar nunca cria job")

    def relatorios_do_job(self, job_id: str) -> list[RelatorioGerado]:
        return self._relatorios


class _FonteFalsa:
    """Devolve uma linha por relatório; pode falhar em um dia para simular queda de rede."""

    def __init__(self, falha_no_dia: int | None = None) -> None:
        self.baixados: list[RelatorioGerado] = []
        self._falha_no_dia = falha_no_dia

    def baixar(self, relatorio: RelatorioGerado) -> list[AlcanceDiario]:
        if relatorio.inicio.day == self._falha_no_dia:
            raise ConnectionError("caiu")
        self.baixados.append(relatorio)
        dia = relatorio.inicio.date()
        return [AlcanceDiario(dia, "video_a", 10, 0.0), AlcanceDiario(dia, "video_b", 20, 0.0)]


class _RepositorioFalso:
    def __init__(self, ja_baixados: Sequence[date] = ()) -> None:
        self.dias = set(ja_baixados)
        self.linhas: dict[date, list[AlcanceDiario]] = {}

    def dias_baixados(self) -> set[date]:
        return set(self.dias)

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None:
        self.dias.add(dia)
        self.linhas[dia] = list(linhas)

    def carregar(self) -> list[AlcanceDiario]:
        return [linha for dia in sorted(self.linhas) for linha in self.linhas[dia]]


def test_primeira_vez_baixa_e_guarda_todos_os_dias() -> None:
    fonte, repositorio = _FonteFalsa(), _RepositorioFalso()

    resultado = baixar_alcance(
        _JobsFalsos([_relatorio(2), _relatorio(3)]), fonte, repositorio
    )

    assert repositorio.dias == {date(2026, 12, 2), date(2026, 12, 3)}
    assert (resultado.dias_novos, resultado.dias_ja_guardados, resultado.linhas_novas) == (2, 0, 4)


def test_so_baixa_os_dias_que_ainda_nao_estao_guardados() -> None:
    fonte = _FonteFalsa()
    repositorio = _RepositorioFalso(ja_baixados=[date(2026, 12, 2)])

    resultado = baixar_alcance(_JobsFalsos([_relatorio(2), _relatorio(3)]), fonte, repositorio)

    assert [r.inicio.day for r in fonte.baixados] == [3]
    assert (resultado.dias_novos, resultado.dias_ja_guardados) == (1, 1)


def test_com_tudo_guardado_nao_baixa_nada() -> None:
    fonte = _FonteFalsa()
    repositorio = _RepositorioFalso(ja_baixados=[date(2026, 12, 2), date(2026, 12, 3)])

    resultado = baixar_alcance(_JobsFalsos([_relatorio(2), _relatorio(3)]), fonte, repositorio)

    assert fonte.baixados == []
    assert (resultado.dias_novos, resultado.linhas_novas) == (0, 0)


def test_dois_relatorios_do_mesmo_dia_baixam_so_o_mais_recente() -> None:
    fonte, repositorio = _FonteFalsa(), _RepositorioFalso()
    antigo, novo = _relatorio(2, pronto_dia=3), _relatorio(2, pronto_dia=5)

    baixar_alcance(_JobsFalsos([antigo, novo]), fonte, repositorio)

    assert fonte.baixados == [novo]


def test_baixa_do_mais_antigo_para_o_mais_novo() -> None:
    fonte = _FonteFalsa()

    baixar_alcance(_JobsFalsos([_relatorio(4), _relatorio(2), _relatorio(3)]), fonte, _RepositorioFalso())

    assert [r.inicio.day for r in fonte.baixados] == [2, 3, 4]


def test_falha_no_meio_mantem_o_que_ja_foi_guardado() -> None:
    fonte, repositorio = _FonteFalsa(falha_no_dia=4), _RepositorioFalso()

    with pytest.raises(ConnectionError):
        baixar_alcance(_JobsFalsos([_relatorio(2), _relatorio(3), _relatorio(4)]), fonte, repositorio)

    assert repositorio.dias == {date(2026, 12, 2), date(2026, 12, 3)}


def test_sem_job_manda_ativar_e_nao_baixa_nada() -> None:
    fonte = _FonteFalsa()

    with pytest.raises(SemJobDeAlcance, match="canal ativar-ctr"):
        baixar_alcance(_JobsFalsos([], com_job=False), fonte, _RepositorioFalso())

    assert fonte.baixados == []
