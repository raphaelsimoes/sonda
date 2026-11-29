"""Dia da cota da Data API: ela zera à meia-noite do horário do Pacífico, não à do Brasil."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

FUSO_DA_COTA = ZoneInfo("America/Los_Angeles")


def dia_da_cota(instante: datetime) -> date:
    """Dia (no horário do Pacífico, com horário de verão) a que um instante pertence."""
    if instante.tzinfo is None:
        raise ValueError("O instante precisa ter fuso horário para achar o dia da cota.")
    return instante.astimezone(FUSO_DA_COTA).date()
