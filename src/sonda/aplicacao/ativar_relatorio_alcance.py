"""Caso de uso: ativar o relatório de alcance (impressões e CTR da miniatura).

Esses dados só existem na Reporting API em lote: o YouTube passa a gerar o relatório
todo dia depois que um job é criado. Por isso o job deve ser criado cedo, e uma vez só.
"""

from dataclasses import dataclass

from sonda.aplicacao.portas import GerenciadorJobs
from sonda.dominio.erros import ErroSonda

TIPO_ALCANCE = "channel_reach_basic_a1"
NOME_DO_JOB = "Sonda: alcance das miniaturas (impressões e CTR)"


class RelatorioIndisponivel(ErroSonda):
    """O YouTube não oferece este tipo de relatório para o canal."""


@dataclass(frozen=True)
class ResultadoAtivacao:
    job_id: str
    criado: bool  # False: já existia, nada foi criado


def ativar_relatorio_de_alcance(jobs: GerenciadorJobs) -> ResultadoAtivacao:
    if TIPO_ALCANCE not in jobs.tipos_disponiveis():
        raise RelatorioIndisponivel(
            f"O YouTube não oferece o relatório {TIPO_ALCANCE} para este canal."
        )
    existentes = jobs.jobs_do_tipo(TIPO_ALCANCE)
    if existentes:
        return ResultadoAtivacao(job_id=existentes[0], criado=False)
    return ResultadoAtivacao(job_id=jobs.criar_job(TIPO_ALCANCE, NOME_DO_JOB), criado=True)
