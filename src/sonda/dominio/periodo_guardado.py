"""Período coberto pelos dados guardados, igual para alcance e desempenho."""

from datetime import date, timedelta


def periodo_dos_dados(dias_guardados: set[date], dias: int) -> tuple[date, date]:
    """Termina no último dia guardado (os relatórios chegam com atraso) e não passa do primeiro."""
    fim = max(dias_guardados)
    inicio = max(fim - timedelta(days=dias - 1), min(dias_guardados))
    return inicio, fim
