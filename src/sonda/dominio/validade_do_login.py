"""Quando o login do canal deve vencer: uma ESTIMATIVA pela data em que ele foi feito.

O sinal de verdade continua sendo o erro `invalid_grant` da API; esta regra só avisa antes.
"""

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum

# O app OAuth em modo de teste derruba o refresh token em 7 dias. Vem de FONTE SECUNDÁRIA (fórum,
# conferir): se o app for verificado/publicado, a validade muda e este número precisa ser revisto.
VALIDADE_DO_LOGIN_EM_DIAS = 7
DIAS_DE_AVISO = 2  # com este tanto de dias ou menos sobrando, o app avisa


class SituacaoDoLogin(Enum):
    DESCONHECIDO = "desconhecido"  # não sabemos quando o login foi feito: sem aviso
    SEM_AVISO = "sem aviso"
    VENCE_EM_BREVE = "vence em breve"
    VENCIDO = "vencido"


@dataclass(frozen=True)
class StatusDoLogin:
    situacao: SituacaoDoLogin
    dias_restantes: int | None = None  # só em VENCE_EM_BREVE; dia cheio contado para cima
    vence_por_volta_de: date | None = None  # dia local; None quando desconhecido


def situacao_do_login(feito_em: datetime | None, agora: datetime) -> StatusDoLogin:
    if feito_em is None:
        return StatusDoLogin(SituacaoDoLogin.DESCONHECIDO)
    vence_em = feito_em + timedelta(days=VALIDADE_DO_LOGIN_EM_DIAS)
    dia = vence_em.astimezone().date()
    faltam = (vence_em - agora).total_seconds() / 86400
    if faltam <= 0:
        return StatusDoLogin(SituacaoDoLogin.VENCIDO, None, dia)
    dias = math.ceil(faltam)
    if dias <= DIAS_DE_AVISO:
        return StatusDoLogin(SituacaoDoLogin.VENCE_EM_BREVE, dias, dia)
    return StatusDoLogin(SituacaoDoLogin.SEM_AVISO, None, dia)
