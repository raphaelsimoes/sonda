"""Caso de uso: baixar os relatórios de alcance que ainda não estão guardados.

Incremental: o primeiro uso traz o histórico que o YouTube preencheu; depois, só os dias novos.
Cada dia é guardado assim que chega, então uma queda no meio não perde o que já veio.
"""

from dataclasses import dataclass
from datetime import UTC, date

from sonda.aplicacao.consultar_relatorios_alcance import consultar_relatorios_de_alcance
from sonda.aplicacao.portas import FonteAlcance, GerenciadorJobs, RepositorioAlcance
from sonda.dominio.relatorio_lote import RelatorioGerado


@dataclass(frozen=True)
class ResultadoDownload:
    dias_novos: int
    dias_ja_guardados: int
    linhas_novas: int


def baixar_alcance(
    jobs: GerenciadorJobs, fonte: FonteAlcance, repositorio: RepositorioAlcance
) -> ResultadoDownload:
    consulta = consultar_relatorios_de_alcance(jobs)
    por_dia = _mais_recente_de_cada_dia(consulta.relatorios)
    guardados = repositorio.dias_baixados()
    novos = [dia for dia in sorted(por_dia) if dia not in guardados]
    linhas_novas = 0
    for dia in novos:
        linhas = fonte.baixar(por_dia[dia])
        repositorio.guardar_dia(dia, linhas)
        linhas_novas += len(linhas)
    return ResultadoDownload(
        dias_novos=len(novos),
        dias_ja_guardados=len(por_dia) - len(novos),
        linhas_novas=linhas_novas,
    )


def _mais_recente_de_cada_dia(relatorios: list[RelatorioGerado]) -> dict[date, RelatorioGerado]:
    """O dia é o da data em UTC do início do período (08:00 UTC = meia-noite no Pacífico)."""
    por_dia: dict[date, RelatorioGerado] = {}
    for relatorio in relatorios:
        dia = relatorio.inicio.astimezone(UTC).date()
        atual = por_dia.get(dia)
        if atual is None or relatorio.pronto_em > atual.pronto_em:
            por_dia[dia] = relatorio
    return por_dia
