import pytest

from sonda.aplicacao.ativar_relatorio_alcance import (
    TIPO_ALCANCE,
    RelatorioIndisponivel,
    ativar_relatorio_de_alcance,
)


class _JobsFalsos:
    def __init__(self, tipos: list[str], jobs: dict[str, list[str]] | None = None) -> None:
        self._tipos = tipos
        self._jobs = jobs or {}
        self.criados: list[tuple[str, str]] = []

    def tipos_disponiveis(self) -> list[str]:
        return self._tipos

    def jobs_do_tipo(self, tipo: str) -> list[str]:
        return self._jobs.get(tipo, [])

    def criar_job(self, tipo: str, nome: str) -> str:
        self.criados.append((tipo, nome))
        return "job-novo"


def test_o_tipo_pedido_e_o_relatorio_basico_de_alcance() -> None:
    assert TIPO_ALCANCE == "channel_reach_basic_a1"


def test_sem_job_cria_um_e_diz_que_foi_criado() -> None:
    jobs = _JobsFalsos(tipos=[TIPO_ALCANCE, "channel_basic_a3"])

    resultado = ativar_relatorio_de_alcance(jobs)

    assert (resultado.job_id, resultado.criado) == ("job-novo", True)
    assert [tipo for tipo, _ in jobs.criados] == [TIPO_ALCANCE]
    assert jobs.criados[0][1]  # o job tem um nome


def test_com_job_existente_nao_duplica() -> None:
    jobs = _JobsFalsos(tipos=[TIPO_ALCANCE], jobs={TIPO_ALCANCE: ["job-antigo", "job-outro"]})

    resultado = ativar_relatorio_de_alcance(jobs)

    assert (resultado.job_id, resultado.criado) == ("job-antigo", False)
    assert jobs.criados == []


def test_tipo_que_o_youtube_nao_oferece_e_erro_claro_e_nao_cria_nada() -> None:
    jobs = _JobsFalsos(tipos=["channel_basic_a3"])

    with pytest.raises(RelatorioIndisponivel, match=TIPO_ALCANCE):
        ativar_relatorio_de_alcance(jobs)

    assert jobs.criados == []
