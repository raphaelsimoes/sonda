"""O ID do app na barra de tarefas do Windows (AppUserModelID).

Sem um ID próprio, a barra agrupa a janela sob o `python.exe` e mostra o ícone do Python. O ID vale
por processo, e o NiceGUI nativo abre a janela em OUTRO processo (spawn), que NÃO reimporta o
`__main__.py` de `python -m sonda`. Por isso o alvo desse processo (`native_mode._open_window`) é trocado
por `abrir_janela_com_id`, que define o ID e só então abre a janela, antes de ela aparecer.
"""

import sys
from collections.abc import Callable

from nicegui.native import native_mode

_JANELA_ORIGINAL = native_mode._open_window  # no processo da janela este módulo é importado limpo: é o original

ID_DO_APP = "GabinetedoIndizivel.Sonda"  # fixo: mudar quebra o agrupamento e os atalhos fixados


def _api_do_windows() -> Callable[[str], int]:
    import ctypes

    return ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID


def definir_id_do_app(api: Callable[[str], int] | None = None, plataforma: str = sys.platform) -> bool:
    """True se o Windows aceitou o ID; qualquer falha só deixa o ícone padrão, nunca derruba o app."""
    if plataforma != "win32":
        return False
    try:
        resultado = (api or _api_do_windows())(ID_DO_APP)
    except (OSError, AttributeError):
        return False
    return resultado == 0


def abrir_janela_com_id(*args, **kwargs) -> None:
    """Alvo do processo da janela: define o ID do app e abre a janela do NiceGUI como de costume."""
    definir_id_do_app()
    _JANELA_ORIGINAL(*args, **kwargs)


def instalar_id_na_janela() -> None:
    """Chamar no processo principal, antes de `ui.run(native=True)`."""
    native_mode._open_window = abrir_janela_com_id
