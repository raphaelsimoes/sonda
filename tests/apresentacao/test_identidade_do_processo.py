from sonda.apresentacao.identidade_do_processo import ID_DO_APP, definir_id_do_app


class _Api:
    def __init__(self, resultado: int = 0) -> None:
        self.chamadas: list[str] = []
        self.resultado = resultado

    def __call__(self, identificador: str) -> int:
        self.chamadas.append(identificador)
        return self.resultado


def test_o_id_do_app_e_fixo_e_proprio() -> None:
    assert ID_DO_APP == "GabinetedoIndizivel.Sonda"  # mudar quebra o agrupamento da barra de tarefas


def test_define_o_id_no_windows() -> None:
    api = _Api()

    assert definir_id_do_app(api, plataforma="win32") is True
    assert api.chamadas == [ID_DO_APP]


def test_nao_faz_nada_fora_do_windows() -> None:
    api = _Api()

    assert definir_id_do_app(api, plataforma="linux") is False
    assert api.chamadas == []


def test_falha_do_windows_nao_derruba_o_app() -> None:
    assert definir_id_do_app(_Api(resultado=-2147024809), plataforma="win32") is False

    def quebra(_: str) -> int:
        raise OSError("sem shell32")

    assert definir_id_do_app(quebra, plataforma="win32") is False


def test_a_janela_define_o_id_e_depois_abre_a_janela_de_verdade(monkeypatch) -> None:
    from sonda.apresentacao import identidade_do_processo as modulo

    ordem: list[str] = []
    monkeypatch.setattr(modulo, "definir_id_do_app", lambda *a, **k: ordem.append("id"))
    monkeypatch.setattr(modulo, "_JANELA_ORIGINAL", lambda *a, **k: ordem.append(f"janela{a}{k}"))

    modulo.abrir_janela_com_id(1, 2, titulo="x")

    assert ordem == ["id", "janela(1, 2){'titulo': 'x'}"]


def test_instalar_troca_o_alvo_da_janela_do_nicegui_por_uma_funcao_que_o_spawn_consegue_enviar(monkeypatch) -> None:
    import pickle

    from nicegui.native import native_mode

    from sonda.apresentacao import identidade_do_processo as modulo

    monkeypatch.setattr(native_mode, "_open_window", native_mode._open_window)  # restaura ao fim

    modulo.instalar_id_na_janela()

    assert native_mode._open_window is modulo.abrir_janela_com_id
    # o NiceGUI abre a janela num processo novo (spawn): o alvo precisa ser enviado por nome
    assert pickle.loads(pickle.dumps(native_mode._open_window)) is modulo.abrir_janela_com_id
