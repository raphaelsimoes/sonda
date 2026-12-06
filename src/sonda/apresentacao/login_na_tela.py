"""O texto da faixa de aviso do login: sem NiceGUI, para ser testado sem janela."""

from sonda.dominio.validade_do_login import SituacaoDoLogin, StatusDoLogin


def texto_da_faixa_do_login(status: StatusDoLogin) -> str | None:
    """None = sem faixa (login longe de vencer ou data desconhecida). É estimativa: por isso o "deve"."""
    if status.situacao is SituacaoDoLogin.VENCIDO:
        return "Seu login deve ter vencido."
    if status.situacao is SituacaoDoLogin.VENCE_EM_BREVE:
        dias = status.dias_restantes
        return f"Seu login deve vencer em {dias} {'dia' if dias == 1 else 'dias'}."
    return None
