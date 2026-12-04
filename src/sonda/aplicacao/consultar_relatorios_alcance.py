"""Caso de uso: ver quais relatórios de alcance (CTR) o YouTube já gerou. Só lê, nunca cria."""

from dataclasses import dataclass

from sonda.aplicacao.ativar_relatorio_alcance import TIPO_ALCANCE
from sonda.aplicacao.portas import GerenciadorJobs
from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_lote import RelatorioGerado


class SemJobDeAlcance(ErroSonda):
    """O job do relatório de alcance ainda não foi criado."""


@dataclass(frozen=True)
class ConsultaAlcance:
    job_id: str
    relatorios: list[RelatorioGerado]  # do mais antigo para o mais novo


def consultar_relatorios_de_alcance(jobs: GerenciadorJobs) -> ConsultaAlcance:
    existentes = jobs.jobs_do_tipo(TIPO_ALCANCE)
    if not existentes:
        raise SemJobDeAlcance(
            "Ainda não há job do relatório de alcance. "
            "Rode: poetry run python -m sonda canal ativar-ctr"
        )
    job_id = existentes[0]
    relatorios = sorted(jobs.relatorios_do_job(job_id), key=lambda r: r.inicio)
    return ConsultaAlcance(job_id=job_id, relatorios=relatorios)
