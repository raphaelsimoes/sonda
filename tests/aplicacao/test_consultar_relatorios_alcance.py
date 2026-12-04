from datetime import UTC, datetime

import pytest

from sonda.aplicacao.ativar_relatorio_alcance import TIPO_ALCANCE
from sonda.aplicacao.consultar_relatorios_alcance import (
    SemJobDeAlcance,
    consultar_relatorios_de_alcance,
)
from sonda.dominio.relatorio_lote import RelatorioGerado


def _relatorio(dia: int) -> RelatorioGerado:
    return RelatorioGerado(
        inicio=datetime(2026, 12, dia, 8, tzinfo=UTC),
        fim=datetime(2026, 12, dia + 1, 8, tzinfo=UTC),
        pronto_em=datetime(2026, 12, dia + 1, 20, tzinfo=UTC),
    )


class _JobsFalsos:
    def __init__(self, jobs: list[str], relatorios: list[RelatorioGerado]) -> None:
        self._jobs, self._relatorios = jobs, relatorios
        self.criados = 0

    def tipos_disponiveis(self) -> list[str]:
        raise AssertionError("consultar não precisa listar os tipos")

    def jobs_do_tipo(self, tipo: str) -> list[str]:
        assert tipo == TIPO_ALCANCE
        return self._jobs

    def criar_job(self, tipo: str, nome: str) -> str:
        self.criados += 1
        return "nunca"

    def relatorios_do_job(self, job_id: str) -> list[RelatorioGerado]:
        assert job_id == self._jobs[0]
        return self._relatorios


def test_sem_job_manda_ativar_e_nao_cria_nada() -> None:
    jobs = _JobsFalsos(jobs=[], relatorios=[])

    with pytest.raises(SemJobDeAlcance, match="canal ativar-ctr"):
        consultar_relatorios_de_alcance(jobs)

    assert jobs.criados == 0


def test_job_sem_relatorios_devolve_lista_vazia() -> None:
    consulta = consultar_relatorios_de_alcance(_JobsFalsos(jobs=["j1"], relatorios=[]))

    assert (consulta.job_id, consulta.relatorios) == ("j1", [])


def test_relatorios_vem_em_ordem_do_mais_antigo_para_o_mais_novo() -> None:
    jobs = _JobsFalsos(jobs=["j1"], relatorios=[_relatorio(5), _relatorio(3), _relatorio(4)])

    consulta = consultar_relatorios_de_alcance(jobs)

    assert [r.inicio.day for r in consulta.relatorios] == [3, 4, 5]
