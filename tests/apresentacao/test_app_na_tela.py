"""O fluxo dos botões da janela, simulado pelo "usuário" do NiceGUI, com os casos de uso falsos."""

import asyncio
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.events import GenericEventArguments
from nicegui.testing import User

from sonda import composicao
from sonda.apresentacao import app, painel_descobrir
from sonda.apresentacao.menu_na_tela import marcador_do_menu
from sonda.aplicacao.descobrir_candidatos import ResultadoDescoberta
from sonda.apresentacao.tarefa_na_tela import Desfecho
from sonda.dominio.candidatos import Candidato, Decisao
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.tipo_video import TipoVideo
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.resumo_alcance import ResumoAlcance

pytest_plugins = ["nicegui.testing.user_plugin"]

TUDO_PRONTO = EstadoConfiguracao(chave=True, clientes=1, login=True)
NADA_PRONTO = EstadoConfiguracao(chave=False, clientes=0, login=False)
ESTADO: dict[str, EstadoConfiguracao] = {"atual": TUDO_PRONTO}

pytestmark = [pytest.mark.anyio, pytest.mark.nicegui_main_file("")]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _relatorio() -> RelatorioCanal:
    video = VideoDoRelatorio(
        "a", "Lovecraft inventou o horror?", timedelta(minutes=13), ResumoAlcance("a", 4657, 75, 0.016),
        DesempenhoVideo("a", 493, 600, 207.0, 26.4, 3, tipo="VIDEO_ON_DEMAND"), None, None,
    )
    return RelatorioCanal(
        datetime(2026, 12, 6, 10, 42, tzinfo=UTC), date(2026, 11, 7), date(2026, 12, 4), [video],
        True, True, date(2026, 11, 7),
    )


@pytest.fixture(autouse=True)
def _tela(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app, "carregar_relatorio", _relatorio)
    monkeypatch.setattr(composicao, "estado_da_configuracao", lambda: ESTADO["atual"])
    monkeypatch.setattr(composicao, "registro_consumo", lambda: _RegistroFalso())
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: _AjustesFalsos())
    monkeypatch.setattr(composicao, "configuracao", lambda: _ConfigFalsa())
    ESTADO["atual"] = TUDO_PRONTO

    # Uma página definida aqui: ao fim de cada teste o NiceGUI tira do sys.modules o módulo da
    # função da página (e os pais), o que bagunçaria os testes seguintes se fosse `sonda.*`.
    @ui.page("/")
    def pagina() -> None:
        app._pagina()


async def test_a_tela_mostra_o_estado_e_os_videos(user: User) -> None:
    await user.open("/")

    await user.should_see("Dados de 07/11/2026 a 04/12/2026 · 28 dias")
    (tabela,) = user.find(ui.table).elements
    assert [(l["titulo"], l["tipo"], l["views"]) for l in tabela.rows] == [
        ("Lovecraft inventou o horror?", "Longo", "493")
    ]
    await user.should_see("Atualizar")
    await user.should_not_see("Entrar de novo")
    await user.should_not_see("Tentar de novo")


async def test_atualizar_pede_confirmacao_com_o_custo_antes_de_rodar(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    chamadas: list[int] = []
    monkeypatch.setattr(app, "_tarefa_atualizar", lambda progresso: chamadas.append(1) or Desfecho([], []))
    await user.open("/")

    user.find(kind=ui.button, content="Atualizar").click()

    await user.should_see("gasta cota")
    assert chamadas == []  # ainda não rodou: falta confirmar


async def test_confirmar_roda_a_atualizacao_e_mostra_o_resumo_e_as_falhas(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    def tarefa(progresso) -> Desfecho:
        progresso("Baixando impressões e CTR (só os dias novos)...")
        return Desfecho(["Alcance: 3 dias novos; 25 já estavam guardados."], ["Erro 500 (retenção de a)"])

    monkeypatch.setattr(app, "_tarefa_atualizar", tarefa)
    await user.open("/")
    user.find(kind=ui.button, content="Atualizar").click()
    await user.should_see("gasta cota")

    user.find(kind=ui.button, content="Sim, atualizar").click()
    await asyncio.sleep(1.5)

    await user.should_see("Alcance: 3 dias novos; 25 já estavam guardados.")
    await user.should_see("Erro 500 (retenção de a)")
    await user.should_see("Tentar de novo só o que falhou")


async def test_login_vencido_mostra_a_mensagem_e_o_botao_entrar_de_novo(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    def tarefa(progresso) -> Desfecho:
        raise ErroSonda("O login do canal venceu.")

    monkeypatch.setattr(app, "_tarefa_atualizar", tarefa)
    monkeypatch.setattr(composicao, "precisa_refazer_login", lambda erro: True)
    await user.open("/")
    user.find(kind=ui.button, content="Atualizar").click()
    await user.should_see("gasta cota")

    user.find(kind=ui.button, content="Sim, atualizar").click()
    await asyncio.sleep(1.5)

    await user.should_see("Clique em Entrar de novo.")
    await user.should_see("Entrar de novo")


async def test_sem_dados_guardados_a_tela_manda_clicar_em_atualizar(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.aplicacao.ver_alcance import SemAlcanceGuardado

    def sem_dados() -> RelatorioCanal:
        raise SemAlcanceGuardado("Ainda não há dados de alcance guardados. Rode: ...")

    monkeypatch.setattr(app, "carregar_relatorio", sem_dados)

    await user.open("/")

    await user.should_see("Clique em Atualizar para baixar.")


async def test_gerar_relatorio_mostra_os_arquivos_e_o_botao_abrir_pasta(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pathlib import Path

    pasta = Path("C:/sonda/relatorios")
    monkeypatch.setattr(
        app, "_tarefa_gerar_relatorio",
        lambda progresso: Desfecho(
            ["Relatório do canal gerado (8 vídeos).", "2026-12-06_1042_canal.md"], [], pasta
        ),
    )
    abertas: list[Path] = []
    monkeypatch.setattr(app, "abrir_pasta", abertas.append)
    await user.open("/")
    await user.should_not_see("Abrir pasta dos relatórios")

    user.find(kind=ui.button, content="Gerar relatório").click()
    await asyncio.sleep(1.5)

    await user.should_see("Relatório do canal gerado (8 vídeos).")
    await user.should_see("2026-12-06_1042_canal.md")
    user.find(kind=ui.button, content="Abrir pasta dos relatórios").click()
    assert abertas == [pasta]


async def test_gerar_relatorio_sem_dados_explica_em_vez_de_quebrar(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    def tarefa(progresso) -> Desfecho:
        raise ErroSonda("Ainda não há dados de alcance guardados.")

    monkeypatch.setattr(app, "_tarefa_gerar_relatorio", tarefa)
    await user.open("/")

    user.find(kind=ui.button, content="Gerar relatório").click()
    await asyncio.sleep(1.5)

    await user.should_see("Ainda não há dados de alcance guardados.")
    await user.should_not_see("Abrir pasta dos relatórios")


# --- aba Configuração -----------------------------------------------------------


async def test_com_tudo_pronto_o_app_abre_em_meu_canal(user: User) -> None:
    await user.open("/")

    await user.should_see("Dados de 07/11/2026 a 04/12/2026 · 28 dias")


async def test_faltando_configuracao_o_app_abre_na_aba_configuracao(user: User) -> None:
    ESTADO["atual"] = NADA_PRONTO

    await user.open("/")

    await user.should_see("Faltam 3 passos")
    await user.should_see("Salvar e testar")
    await user.should_see("Arraste o arquivo JSON do client")
    await user.should_see("Entrar com o Google")
    await user.should_see("Ativar impressões e CTR")
    await user.should_see("Como criar a chave e o client no Google Cloud")


async def test_login_e_ativacao_ficam_desligados_ate_o_passo_anterior(user: User) -> None:
    ESTADO["atual"] = NADA_PRONTO
    await user.open("/")

    (login,) = user.find(kind=ui.button, content="Entrar com o Google").elements
    (ativar,) = user.find(kind=ui.button, content="Ativar impressões e CTR").elements

    assert login.enabled is False  # sem client não há como entrar
    assert ativar.enabled is False  # sem login não há como ativar


class _GuardaFalsa:
    def __init__(self) -> None:
        self.chave: str | None = None

    def salvar_chave(self, chave: str) -> None:
        self.chave = chave


class _ConferidorFalso:
    def __init__(self, erro: Exception | None = None) -> None:
        self._erro = erro

    def conferir(self, chave: str) -> None:
        if self._erro:
            raise self._erro


async def test_salvar_chave_confere_grava_e_atualiza_o_estado(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ESTADO["atual"] = NADA_PRONTO
    guarda = _GuardaFalsa()
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: guarda)
    monkeypatch.setattr(composicao, "conferidor_de_chave", lambda: _ConferidorFalso())
    await user.open("/")

    user.find(kind=ui.input).type("AIzaChaveDeTeste")
    ESTADO["atual"] = EstadoConfiguracao(chave=True, clientes=0, login=False)  # o arquivo passa a existir
    user.find(kind=ui.button, content="Salvar e testar").click()
    await asyncio.sleep(1.5)

    assert guarda.chave == "AIzaChaveDeTeste"
    await user.should_see("Chave conferida e salva.")
    await user.should_see("Faltam 2 passos")


async def test_chave_recusada_mostra_a_orientacao_e_nao_grava(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.aplicacao.configurar_app import ChaveInvalida

    ESTADO["atual"] = NADA_PRONTO
    guarda = _GuardaFalsa()
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: guarda)
    monkeypatch.setattr(
        composicao, "conferidor_de_chave",
        lambda: _ConferidorFalso(ChaveInvalida("A Data API recusou a chave. Confira se copiou inteira.")),
    )
    await user.open("/")

    user.find(kind=ui.input).type("AIzaRuim")
    user.find(kind=ui.button, content="Salvar e testar").click()
    await asyncio.sleep(1.5)

    assert guarda.chave is None
    await user.should_see("A Data API recusou a chave.")


async def test_chave_vazia_pede_para_colar_sem_gastar_cota(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ESTADO["atual"] = NADA_PRONTO
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: _GuardaFalsa())
    consultas: list[str] = []

    class Espiao:
        def conferir(self, chave: str) -> None:
            consultas.append(chave)

    monkeypatch.setattr(composicao, "conferidor_de_chave", lambda: Espiao())
    await user.open("/")

    user.find(kind=ui.button, content="Salvar e testar").click()
    await asyncio.sleep(1.5)

    await user.should_see("Cole a chave da Data API no campo antes de salvar.")
    assert consultas == []


async def test_ativar_impressoes_e_ctr_depois_do_login(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.aplicacao.ativar_relatorio_alcance import ResultadoAtivacao

    ESTADO["atual"] = EstadoConfiguracao(chave=True, clientes=1, login=True)
    monkeypatch.setattr(composicao, "relatorios_em_lote", lambda: object())
    monkeypatch.setattr(
        "sonda.apresentacao.painel_configuracao.ativar_relatorio_de_alcance",
        lambda jobs: ResultadoAtivacao("job1", criado=True),
    )
    await user.open("/")
    user.find(marker=marcador_do_menu("Configuração")).click()

    user.find(kind=ui.button, content="Ativar impressões e CTR").click()
    await asyncio.sleep(1.5)

    await user.should_see("até 24 horas")


class _SegredosCompletos(_GuardaFalsa):
    def __init__(self, clientes: int = 0) -> None:
        super().__init__()
        self.clientes, self.cliente, self.arquivados = clientes, None, 0

    def quantos_clientes(self) -> int:
        return self.clientes

    def arquivar_clientes(self) -> None:
        self.arquivados += self.clientes
        self.clientes = 0

    def guardar_cliente(self, conteudo: str) -> None:
        self.cliente, self.clientes = conteudo, self.clientes + 1


CLIENTE_VALIDO = '{"installed": {"client_id": "id.apps.googleusercontent.com", "client_secret": "s"}}'


async def _enviar_arquivo(user: User, conteudo: str) -> None:
    from nicegui.elements.upload_files import SmallFileUpload

    (envio,) = user.find(kind=ui.upload).elements
    arquivo = SmallFileUpload(name="client_secret_1.json", content_type="application/json", _data=conteudo.encode())
    await envio.handle_uploads([arquivo])
    await asyncio.sleep(1.5)


async def test_enviar_o_client_guarda_e_manda_entrar_com_o_google(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ESTADO["atual"] = NADA_PRONTO
    segredos = _SegredosCompletos()
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: segredos)
    await user.open("/")

    await _enviar_arquivo(user, CLIENTE_VALIDO)

    assert segredos.cliente == CLIENTE_VALIDO
    await user.should_see("Client OAuth recebido. Agora clique em Entrar com o Google.")


async def test_enviar_arquivo_que_nao_e_client_explica_sem_guardar(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ESTADO["atual"] = NADA_PRONTO
    segredos = _SegredosCompletos()
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: segredos)
    await user.open("/")

    await _enviar_arquivo(user, "isto não é um client")

    assert segredos.cliente is None
    await user.should_see("não parece o JSON de um client OAuth")


async def test_ja_existindo_um_client_pergunta_antes_de_trocar_e_cancelar_nao_muda_nada(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ESTADO["atual"] = EstadoConfiguracao(chave=True, clientes=1, login=False)
    segredos = _SegredosCompletos(clientes=1)
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: segredos)
    await user.open("/")

    await _enviar_arquivo(user, CLIENTE_VALIDO)
    await user.should_see("Já existe um client guardado")
    user.find(kind=ui.button, content="Cancelar").click()
    await asyncio.sleep(0.5)

    assert segredos.cliente is None and segredos.arquivados == 0


async def test_confirmar_a_troca_arquiva_o_antigo_e_guarda_o_novo(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ESTADO["atual"] = EstadoConfiguracao(chave=True, clientes=1, login=False)
    segredos = _SegredosCompletos(clientes=1)
    monkeypatch.setattr(composicao, "guarda_de_segredos", lambda: segredos)
    await user.open("/")

    await _enviar_arquivo(user, CLIENTE_VALIDO)
    user.find(kind=ui.button, content="Sim, trocar").click()
    await asyncio.sleep(1.5)

    assert segredos.arquivados == 1
    assert segredos.cliente == CLIENTE_VALIDO


async def test_clicar_numa_linha_abre_o_detalhe_do_video_sem_gastar_cota(user: User) -> None:
    await user.open("/")
    (tabela,) = user.find(ui.table).elements

    for ouvinte in tabela._event_listeners.values():
        if ouvinte.type == "rowClick":
            ouvinte.handler(GenericEventArguments(sender=tabela, client=tabela.client, args=[{}, {"video_id": "a"}, 0]))

    await user.should_see("https://youtu.be/a")
    await user.should_see("Impressões")
    await user.should_see("ainda não foi baixada")
    await user.should_see("Fechar")
    assert user.find(kind=ui.icon, content="warning").elements  # aviso do detalhe é nota de alerta, com ícone


class _AjustesFalsos:
    def __init__(self) -> None:
        self.valores: dict[str, str] = {}

    def ler(self, chave: str) -> str | None:
        return self.valores.get(chave)

    def gravar(self, chave: str, valor: str) -> None:
        self.valores[chave] = valor

    def apagar(self, chave: str) -> None:
        self.valores.pop(chave, None)


async def test_aba_ajustes_mostra_o_limite_de_hoje_e_salva_um_novo(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ajustes = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    await user.open("/")
    await user.should_see("Hoje: abaixo de 100 impressões (valor padrão).")

    user.find(kind=ui.number).clear().type("250")
    user.find(kind=ui.button, content="Salvar limite").click()

    await user.should_see("Salvo: o CTR de vídeos com menos de 250 impressões leva asterisco.")
    await user.should_see("Hoje: abaixo de 250 impressões (ajustado por você; o padrão é 100).")
    assert ajustes.valores == {"limite_poucos_dados": "250"}


async def test_cartao_aparencia_mostra_o_tema_de_hoje(user: User) -> None:
    await user.open("/")

    await user.should_see("Aparência")
    await user.should_see("Hoje: Neutro escuro, com a cor de destaque do tema.")


async def test_trocar_o_tema_guarda_e_refaz_a_pagina_na_mesma_tela(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.apresentacao import app as modulo_app

    ajustes = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    recarregadas: list[str] = []
    monkeypatch.setattr(modulo_app.ui.navigate, "reload", lambda: recarregadas.append("reload"))
    await user.open("/")

    (seletor,) = user.find(marker="seletor-de-tema").elements
    seletor.set_value("gabinete")

    assert ajustes.valores["tema"] == "gabinete"
    assert recarregadas == ["reload"]
    assert modulo_app._RETOMAR == {"tela": "Ajustes"}


async def test_cor_incompleta_nao_troca_nada_e_cor_completa_troca(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.apresentacao import app as modulo_app

    ajustes = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    monkeypatch.setattr(modulo_app.ui.navigate, "reload", lambda: None)
    await user.open("/")

    (campo,) = user.find(marker="cor-de-destaque").elements
    campo.set_value("#F5D9")
    assert "cor_de_destaque" not in ajustes.valores
    campo.set_value("#f5d90a")

    assert ajustes.valores["cor_de_destaque"] == "#F5D90A"


async def test_restaurar_padrao_apaga_tema_e_cor(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    from sonda.apresentacao import app as modulo_app

    ajustes = _AjustesFalsos()
    ajustes.valores.update({"tema": "gabinete", "cor_de_destaque": "#F5D90A"})
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    monkeypatch.setattr(modulo_app.ui.navigate, "reload", lambda: None)
    await user.open("/")

    user.find(kind=ui.button, content="Restaurar padrão").click()

    assert ajustes.valores == {}


async def test_aba_ajustes_recusa_valor_invalido_e_nao_grava(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ajustes = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    await user.open("/")

    user.find(kind=ui.number).clear().type("0")
    user.find(kind=ui.button, content="Salvar limite").click()

    await user.should_see("O limite de poucos dados precisa ser pelo menos 1 impressão.")
    assert ajustes.valores == {}


async def test_aba_ajustes_voltar_ao_padrao_apaga_o_ajuste(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ajustes = _AjustesFalsos()
    ajustes.valores["limite_poucos_dados"] = "250"
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    await user.open("/")
    await user.should_see("ajustado por você")

    user.find(kind=ui.button, content="Voltar ao padrão").click()

    await user.should_see("Voltou ao valor padrão: 100 impressões.")
    await user.should_see("Hoje: abaixo de 100 impressões (valor padrão).")
    assert ajustes.valores == {}


async def test_mudar_o_limite_recarrega_a_tabela_do_meu_canal(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    ajustes = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    carregamentos: list[int] = []
    monkeypatch.setattr(app, "carregar_relatorio", lambda: carregamentos.append(1) or _relatorio())
    await user.open("/")
    antes = len(carregamentos)

    user.find(kind=ui.number).clear().type("250")
    user.find(kind=ui.button, content="Salvar limite").click()
    await asyncio.sleep(0.5)

    assert len(carregamentos) == antes + 1


# --- Aba Nicho -------------------------------------------------------------------------


class _ListaFalsa:
    def __init__(self, canais: list[Canal]) -> None:
        self.canais = canais

    def carregar(self) -> list[Canal]:
        return self.canais


class _FonteDeVideosFalsa:
    """Um canal com 12 vídeos longos de 100 views e um de 5.000: só o último é outlier."""

    def __init__(self) -> None:
        self.chamadas: list[str] = []

    def videos_do_canal(self, canal_id: str) -> list[Video]:
        self.chamadas.append(canal_id)
        base = datetime(2026, 1, 1, tzinfo=UTC)
        videos = [
            Video(f"v{i}", canal_id, 100, base + timedelta(days=i), TipoVideo.LONGO, f"Vídeo {i}", "Canal Um")
            for i in range(12)
        ]
        return [*videos, Video("estrela", canal_id, 5000, base + timedelta(days=12), TipoVideo.LONGO, "O grande", "Canal Um")]


class _ConfigFalsa:
    limiares = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10, vizinhos=20)


class _GravadorFalso:
    def __init__(self) -> None:
        self.relatorios: list = []

    def gravar_outliers(self, relatorio) -> list:
        from pathlib import Path

        self.relatorios.append(relatorio)
        return [Path("C:/relatorios/outliers.md"), Path("C:/relatorios/outliers.csv")]


@pytest.fixture
def nicho(monkeypatch: pytest.MonkeyPatch) -> dict:
    fonte, gravador = _FonteDeVideosFalsa(), _GravadorFalso()
    monkeypatch.setattr(composicao, "repositorio_lista", lambda: _ListaFalsa([Canal("UC1", "Canal Um")]))
    monkeypatch.setattr(composicao, "fonte_de_videos", lambda: fonte)
    monkeypatch.setattr(composicao, "configuracao", lambda: _ConfigFalsa())
    monkeypatch.setattr(composicao, "gravador_de_relatorios", lambda: gravador)
    monkeypatch.setattr(composicao, "agora", lambda: datetime(2026, 12, 6, tzinfo=UTC))
    return {"fonte": fonte, "gravador": gravador}


async def test_aba_nicho_mostra_a_lista_e_nao_gasta_cota_ao_abrir(user: User, nicho: dict) -> None:
    await user.open("/")

    await user.should_see("Nicho")
    await user.should_see("1 canal na lista de acompanhamento")
    await user.should_see("Os outliers ainda não foram calculados. Clique em Ver outliers.")
    assert nicho["fonte"].chamadas == []


async def test_ver_outliers_pede_confirmacao_com_o_custo_antes_de_ler(user: User, nicho: dict) -> None:
    await user.open("/")

    user.find(kind=ui.button, content="Ver outliers").click()

    await user.should_see("cerca de 9 unidades")
    assert nicho["fonte"].chamadas == []


async def test_confirmar_calcula_e_mostra_a_tabela_de_outliers(user: User, nicho: dict) -> None:
    await user.open("/")
    user.find(kind=ui.button, content="Ver outliers").click()

    user.find(kind=ui.button, content="Sim, ler os canais").click()
    await asyncio.sleep(1.5)

    assert nicho["fonte"].chamadas == ["UC1"]
    tabelas = [t for t in user.find(ui.table).elements if t.columns and t.columns[0]["name"] == "razao"]
    (tabela,) = tabelas
    assert [(l["video_id"], l["razao"], l["tipo"]) for l in tabela.rows] == [("estrela", "50,0x", "Longo")]
    await user.should_see("1 outlier em 1 canal.")


async def test_gerar_relatorio_de_outliers_usa_o_que_ja_foi_lido_sem_ler_de_novo(
    user: User, nicho: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    abertas: list = []
    monkeypatch.setattr(app, "abrir_pasta", abertas.append)
    await user.open("/")
    user.find(kind=ui.button, content="Ver outliers").click()
    user.find(kind=ui.button, content="Sim, ler os canais").click()
    await asyncio.sleep(1.5)

    user.find(kind=ui.button, content="Gerar relatório de outliers").click()
    await asyncio.sleep(1.0)

    assert nicho["fonte"].chamadas == ["UC1"]  # a leitura não se repetiu
    (relatorio,) = nicho["gravador"].relatorios
    assert [o.video.id for o in relatorio.outliers] == ["estrela"]
    await user.should_see("Relatório de outliers gerado (1 outlier).")
    await user.should_see("outliers.md")
    user.find(kind=ui.button, content="Abrir pasta dos relatórios").click()
    assert len(abertas) == 1


async def test_lista_vazia_explica_como_encher_e_nao_deixa_ver_outliers(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(composicao, "repositorio_lista", lambda: _ListaFalsa([]))
    await user.open("/")

    await user.should_see("A lista de acompanhamento está vazia")
    (botao,) = [b for b in user.find(kind=ui.button, content="Ver outliers").elements]
    assert not botao.enabled


async def test_erro_ao_ler_os_canais_vira_mensagem_e_libera_o_botao(
    user: User, nicho: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Quebrada:
        def videos_do_canal(self, canal_id: str):
            raise ErroSonda("A cota da Data API acabou por hoje.")

    monkeypatch.setattr(composicao, "fonte_de_videos", lambda: _Quebrada())
    await user.open("/")
    user.find(kind=ui.button, content="Ver outliers").click()

    user.find(kind=ui.button, content="Sim, ler os canais").click()
    await asyncio.sleep(1.5)

    await user.should_see("A cota da Data API acabou por hoje.")
    (botao,) = [b for b in user.find(kind=ui.button, content="Ver outliers").elements]
    assert botao.enabled


# --- Aba Nicho, 2ª parte: adicionar e remover canais -------------------------------------


class _ListaGravavel(_ListaFalsa):
    def salvar(self, canais: list[Canal]) -> None:
        self.canais = list(canais)


class _FonteDeCanaisFalsa:
    def __init__(self) -> None:
        self.chamadas: list[str] = []

    def canal(self, canal_id: str) -> Canal:
        from sonda.dominio.erros import CanalNaoEncontrado

        self.chamadas.append(canal_id)
        if canal_id != "UC2":
            raise CanalNaoEncontrado(f"Não achei o canal {canal_id}.")
        return Canal("UC2", "Canal Dois")


@pytest.fixture
def lista_do_nicho(monkeypatch: pytest.MonkeyPatch) -> dict:
    lista, fonte = _ListaGravavel([Canal("UC1", "Canal Um")]), _FonteDeCanaisFalsa()
    monkeypatch.setattr(composicao, "repositorio_lista", lambda: lista)
    monkeypatch.setattr(composicao, "fonte_de_canais", lambda: fonte)
    return {"lista": lista, "fonte": fonte}


def _tabela_da_lista(user: User):
    (tabela,) = [t for t in user.find(ui.table).elements if t.columns and t.columns[0]["name"] == "nome"]
    return tabela


async def test_adicionar_canal_confere_na_api_grava_e_atualiza_a_lista(user: User, lista_do_nicho: dict) -> None:
    await user.open("/")
    await user.should_see("1 unidade por canal")

    user.find(marker="ids-novos").type("UC2")
    user.find(kind=ui.button, content="Adicionar canais").click()
    await asyncio.sleep(1.0)

    assert [c.id for c in lista_do_nicho["lista"].canais] == ["UC1", "UC2"]
    await user.should_see("Adicionado: Canal Dois (UC2)")
    await user.should_see("2 canais na lista de acompanhamento")
    assert [l["id"] for l in _tabela_da_lista(user).rows] == ["UC1", "UC2"]


async def test_adicionar_canal_inexistente_mostra_o_motivo_e_nao_muda_a_lista(
    user: User, lista_do_nicho: dict
) -> None:
    await user.open("/")

    user.find(marker="ids-novos").type("UCx")
    user.find(kind=ui.button, content="Adicionar canais").click()
    await asyncio.sleep(1.0)

    await user.should_see("Não achei o canal UCx.")
    assert [c.id for c in lista_do_nicho["lista"].canais] == ["UC1"]


async def test_adicionar_sem_digitar_nada_pede_o_id_sem_gastar_cota(user: User, lista_do_nicho: dict) -> None:
    await user.open("/")

    user.find(kind=ui.button, content="Adicionar canais").click()
    await asyncio.sleep(0.5)

    await user.should_see("Cole o ID do canal (começa com UC).")
    assert lista_do_nicho["fonte"].chamadas == []


async def test_remover_canais_selecionados_pede_confirmacao_e_tira_da_lista(
    user: User, lista_do_nicho: dict
) -> None:
    await user.open("/")
    tabela = _tabela_da_lista(user)
    (botao,) = user.find(kind=ui.button, content="Remover selecionados").elements
    assert not botao.enabled

    tabela.selected = [tabela.rows[0]]
    await asyncio.sleep(0.8)
    user.find(kind=ui.button, content="Remover selecionados").click()
    await user.should_see("Tirar 1 canal da lista?")
    assert [c.id for c in lista_do_nicho["lista"].canais] == ["UC1"]  # ainda não tirou

    user.find(kind=ui.button, content="Sim, tirar da lista").click()
    await asyncio.sleep(0.8)

    assert lista_do_nicho["lista"].canais == []
    await user.should_see("Removido: Canal Um (UC1)")
    await user.should_see("A lista de acompanhamento está vazia")


# --- Aba Candidatos (3ª parte do Nicho) --------------------------------------------------


class _CandidatosFalsos:
    def __init__(self, itens: list[Candidato]) -> None:
        self.itens = list(itens)

    def carregar(self) -> list[Candidato]:
        return list(self.itens)

    def salvar(self, itens: list[Candidato]) -> None:
        self.itens = list(itens)


def _candidato(id_: str, razao: float) -> Candidato:
    return Candidato(Canal(id_, f"Canal {id_}"), f"v{id_}", f"Vídeo {id_}", razao, ("lovecraft",))


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> dict:
    candidatos = _CandidatosFalsos([_candidato("A", 4.0), _candidato("B", 9.0)])
    lista = _ListaGravavel([Canal("UC1", "Canal Um")])
    monkeypatch.setattr(composicao, "repositorio_candidatos", lambda: candidatos)
    monkeypatch.setattr(composicao, "repositorio_lista", lambda: lista)
    return {"candidatos": candidatos, "lista": lista}


def _tabela_de_candidatos(user: User):
    (tabela,) = [t for t in user.find(ui.table).elements if t.columns and t.columns[0]["name"] == "situacao"]
    return tabela


async def _marcar(user: User, posicao: int) -> None:
    tabela = _tabela_de_candidatos(user)
    tabela.selected = [tabela.rows[posicao]]
    await asyncio.sleep(0.8)


async def test_aba_candidatos_lista_a_fila_da_maior_razao_para_a_menor(user: User, fila: dict) -> None:
    await user.open("/")

    await user.should_see("Candidatos")
    assert [(l["canal_id"], l["razao"], l["situacao"]) for l in _tabela_de_candidatos(user).rows] == [
        ("B", "9,0x", "Novo"), ("A", "4,0x", "Novo"),
    ]


async def test_aprovar_poe_na_lista_tira_da_fila_e_atualiza_a_aba_nicho(user: User, fila: dict) -> None:
    await user.open("/")
    await _marcar(user, 0)

    user.find(kind=ui.button, content="Aprovar selecionados").click()
    await asyncio.sleep(0.8)

    assert [c.id for c in fila["lista"].canais] == ["UC1", "B"]
    await user.should_see("Aprovado: Canal B (B): entrou na lista de acompanhamento")
    assert [l["canal_id"] for l in _tabela_de_candidatos(user).rows] == ["A"]
    await user.should_see("2 canais na lista de acompanhamento")


async def test_adiar_mantem_na_fila_marcado_como_adiado(user: User, fila: dict) -> None:
    await user.open("/")
    await _marcar(user, 1)

    user.find(kind=ui.button, content="Adiar selecionados").click()
    await asyncio.sleep(0.8)

    situacoes = {l["canal_id"]: l["situacao"] for l in _tabela_de_candidatos(user).rows}
    assert situacoes == {"B": "Novo", "A": "Adiado"}
    assert [c.id for c in fila["lista"].canais] == ["UC1"]


async def test_rejeitar_pede_confirmacao_avisando_que_e_para_sempre(user: User, fila: dict) -> None:
    await user.open("/")
    await _marcar(user, 0)

    user.find(kind=ui.button, content="Rejeitar selecionados").click()
    await user.should_see("Rejeitar 1 canal para sempre?")
    assert fila["candidatos"].itens[0].decisao is Decisao.PENDENTE  # ainda não rejeitou

    user.find(kind=ui.button, content="Sim, rejeitar").click()
    await asyncio.sleep(0.8)

    assert {c.canal.id: c.decisao for c in fila["candidatos"].itens}["B"] is Decisao.REJEITADO
    assert [l["canal_id"] for l in _tabela_de_candidatos(user).rows] == ["A"]


async def test_botoes_de_decisao_ficam_desligados_sem_selecao(user: User, fila: dict) -> None:
    await user.open("/")

    for nome in ("Aprovar selecionados", "Adiar selecionados", "Rejeitar selecionados"):
        (botao,) = user.find(kind=ui.button, content=nome).elements
        assert not botao.enabled


async def test_contador_da_fila_acompanha_a_selecao(user: User, fila: dict) -> None:
    await user.open("/")
    await user.should_see("Nenhum selecionado")

    await _marcar(user, 0)
    await asyncio.sleep(0.8)

    await user.should_see("1 selecionado")


async def test_fila_vazia_explica(user: User, fila: dict) -> None:
    fila["candidatos"].itens.clear()

    await user.open("/")

    await user.should_see("Nenhum candidato a decidir.")


# --- Aba Palavras-chave (3ª parte do Nicho, cont.) -----------------------------------------


class _PalavrasFalsas:
    def __init__(self, itens: list[Palavra]) -> None:
        self.itens = list(itens)

    def carregar(self) -> list[Palavra]:
        return list(self.itens)

    def salvar(self, itens: list[Palavra]) -> None:
        self.itens = list(itens)


@pytest.fixture
def palavras(monkeypatch: pytest.MonkeyPatch) -> _PalavrasFalsas:
    repositorio = _PalavrasFalsas([Palavra("lovecraft", Idioma.PT)])
    monkeypatch.setattr(composicao, "repositorio_palavras", lambda: repositorio)
    return repositorio


def _tabela(user: User, primeira_coluna: str):
    (tabela,) = [t for t in user.find(ui.table).elements if t.columns and t.columns[0]["name"] == primeira_coluna]
    return tabela


async def test_aba_palavras_mostra_o_resumo_e_as_palavras(user: User, palavras: _PalavrasFalsas) -> None:
    await user.open("/")

    await user.should_see("Palavras-chave")
    await user.should_see("1 palavra cadastrada (1 em português, 0 em inglês)")
    assert [(l["idioma"], l["termo"]) for l in _tabela(user, "idioma").rows] == [("pt", "lovecraft")]


async def test_adicionar_palavra_grava_e_atualiza_a_lista(user: User, palavras: _PalavrasFalsas) -> None:
    await user.open("/")

    user.find(marker="termo-novo").type("mitos de cthulhu")
    user.find(kind=ui.button, content="Adicionar palavra").click()
    await asyncio.sleep(0.8)

    assert palavras.itens[-1] == Palavra("mitos de cthulhu", Idioma.PT)
    await user.should_see("Adicionada: [pt] mitos de cthulhu")
    await user.should_see("2 palavras cadastradas (2 em português, 0 em inglês)")


async def test_adicionar_palavra_vazia_ou_repetida_explica(user: User, palavras: _PalavrasFalsas) -> None:
    await user.open("/")

    user.find(kind=ui.button, content="Adicionar palavra").click()
    await user.should_see("O termo não pode ficar vazio.")
    user.find(marker="termo-novo").type("Lovecraft")
    user.find(kind=ui.button, content="Adicionar palavra").click()
    await user.should_see("já está cadastrada")

    assert len(palavras.itens) == 1


async def test_remover_palavras_selecionadas(user: User, palavras: _PalavrasFalsas) -> None:
    await user.open("/")
    tabela = _tabela(user, "idioma")
    tabela.selected = [tabela.rows[0]]
    await asyncio.sleep(0.8)

    user.find(kind=ui.button, content="Remover palavras selecionadas").click()
    await asyncio.sleep(0.8)

    assert palavras.itens == []
    await user.should_see("Removida: [pt] lovecraft")
    await user.should_see("Nenhuma palavra cadastrada.")


class _FonteComTitulosParecidos(_FonteDeVideosFalsa):
    """Três outliers com a palavra "grande" no título: a sugestão exige 2 títulos ou mais."""

    def videos_do_canal(self, canal_id: str) -> list[Video]:
        base = super().videos_do_canal(canal_id)[:12]
        inicio = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=12)
        extras = [
            Video(f"e{i}", canal_id, 5000, inicio + timedelta(days=i), TipoVideo.LONGO, titulo, "Canal Um")
            for i, titulo in enumerate(("O grande mistério", "O grande segredo", "O grande abismo"))
        ]
        return [*base, *extras]


@pytest.fixture
def nicho_com_sugestoes(nicho: dict, monkeypatch: pytest.MonkeyPatch) -> dict:
    fonte = _FonteComTitulosParecidos()
    monkeypatch.setattr(composicao, "fonte_de_videos", lambda: fonte)
    return {**nicho, "fonte": fonte}


async def test_sugerir_sem_outliers_lidos_confirma_o_custo_le_e_mostra_as_sugestoes(
    user: User, nicho_com_sugestoes: dict, palavras: _PalavrasFalsas
) -> None:
    await user.open("/")

    user.find(kind=ui.button, content="Sugerir palavras").click()
    await user.should_see("cerca de 9 unidades")
    assert nicho_com_sugestoes["fonte"].chamadas == []
    user.find(kind=ui.button, content="Sim, ler os canais para sugerir").click()
    await asyncio.sleep(1.5)

    assert nicho_com_sugestoes["fonte"].chamadas == ["UC1"]
    assert _tabela(user, "numero").rows  # apareceram sugestões


async def test_sugerir_reaproveita_os_outliers_ja_lidos_na_aba_nicho(
    user: User, nicho_com_sugestoes: dict, palavras: _PalavrasFalsas
) -> None:
    await user.open("/")
    user.find(kind=ui.button, content="Ver outliers").click()
    user.find(kind=ui.button, content="Sim, ler os canais").click()
    await asyncio.sleep(1.5)

    user.find(kind=ui.button, content="Sugerir palavras").click()
    await asyncio.sleep(1.0)

    assert nicho_com_sugestoes["fonte"].chamadas == ["UC1"]  # nenhuma leitura nova
    assert _tabela(user, "numero").rows


async def test_cadastrar_sugestoes_marcadas(user: User, nicho_com_sugestoes: dict, palavras: _PalavrasFalsas) -> None:
    await user.open("/")
    user.find(kind=ui.button, content="Sugerir palavras").click()
    user.find(kind=ui.button, content="Sim, ler os canais para sugerir").click()
    await asyncio.sleep(1.5)
    tabela = _tabela(user, "numero")
    escolhida = tabela.rows[0]
    tabela.selected = [escolhida]
    await asyncio.sleep(0.8)

    user.find(kind=ui.button, content="Cadastrar sugestões marcadas").click()
    await asyncio.sleep(0.8)

    assert any(p.termo == escolhida["termo"] for p in palavras.itens)
    await user.should_see(f"Cadastrada: [{'pt'}] {escolhida['termo']}")


# --- Aba Descobrir (a única que gasta a cota de busca) -------------------------------------


class _CotaFalsa:
    limite_buscas_dia = 100
    margem_seguranca = 0.10


_ConfigFalsa.cota = _CotaFalsa()  # a aba Descobrir lê o saldo de buscas em toda página


class _ConfigComCota(_ConfigFalsa):
    pass


class _RegistroFalso:
    def __init__(self, usadas: int = 0) -> None:
        self.usadas = usadas

    def buscas_do_dia(self, dia) -> int:
        return self.usadas


class _DescobrirFalso:
    """Substitui `descobrir_candidatos`: guarda a chamada e põe um candidato na fila."""

    def __init__(self, fila: dict | None = None, erro: Exception | None = None) -> None:
        self.chamadas: list[dict] = []
        self.fila, self.erro = fila, erro

    def __call__(self, **kwargs) -> ResultadoDescoberta:
        self.chamadas.append(kwargs)
        if self.erro:
            raise self.erro
        achado = _candidato("N", 7.0)
        if self.fila is not None:
            self.fila["candidatos"].itens.append(achado)
        return ResultadoDescoberta(8, [achado], [])


@pytest.fixture
def busca(monkeypatch: pytest.MonkeyPatch, palavras: _PalavrasFalsas) -> dict:
    registro = _RegistroFalso()
    monkeypatch.setattr(composicao, "configuracao", lambda: _ConfigComCota())
    monkeypatch.setattr(composicao, "registro_consumo", lambda: registro)
    monkeypatch.setattr(composicao, "agora", lambda: datetime(2026, 12, 6, 12, tzinfo=UTC))
    monkeypatch.setattr(composicao, "fonte_de_busca", lambda: object())
    monkeypatch.setattr(composicao, "fonte_de_candidatos", lambda: object())
    falso = _DescobrirFalso()
    monkeypatch.setattr(painel_descobrir, "descobrir_candidatos", falso)
    return {"registro": registro, "descobrir": falso, "palavras": palavras}


async def test_aba_descobrir_mostra_o_plano_sem_gastar_nada(user: User, busca: dict) -> None:
    await user.open("/")

    await user.should_see("Descobrir")
    await user.should_see("Vai gastar 8 buscas. Hoje restam 90 (limite 100, margem de segurança de 10%).")
    assert busca["descobrir"].chamadas == []


async def test_plano_de_hoje_mostra_os_numeros_separados(user: User, busca: dict) -> None:
    await user.open("/")

    for texto in ("Plano de hoje", "Palavras", "Janelas", "Buscas", "Restam hoje"):
        await user.should_see(texto)
    assert len(user.find(kind=ui.linear_progress).elements) >= 1


async def test_descobrir_pede_confirmacao_repetindo_o_custo_antes_de_buscar(user: User, busca: dict) -> None:
    await user.open("/")

    user.find(kind=ui.button, content="Descobrir candidatos").click()

    await user.should_see("cota de busca")
    assert busca["descobrir"].chamadas == []


async def test_confirmar_busca_mostra_o_resultado_e_enche_a_fila_de_candidatos(
    user: User, busca: dict, fila: dict
) -> None:
    busca["descobrir"].fila = fila
    await user.open("/")
    user.find(kind=ui.button, content="Descobrir candidatos").click()

    user.find(kind=ui.button, content="Sim, buscar").click()
    await asyncio.sleep(1.5)

    (chamada,) = busca["descobrir"].chamadas
    assert chamada["buscas_disponiveis"] == 90 and chamada["minimo_termos"] == 1
    assert [p.termo for p in chamada["palavras"]] == ["lovecraft"]
    await user.should_see("Pronto: 8 buscas feitas.")
    await user.should_see("1 candidato novo ou atualizado. Decida na aba Candidatos.")
    assert "N" in [l["canal_id"] for l in _tabela_de_candidatos(user).rows]


async def test_plano_que_nao_cabe_no_saldo_bloqueia_o_botao(user: User, busca: dict) -> None:
    busca["registro"].usadas = 85

    await user.open("/")

    await user.should_see("Não cabe no saldo de hoje: 8 buscas e restam 5.")
    (botao,) = user.find(kind=ui.button, content="Descobrir candidatos").elements
    assert not botao.enabled


async def test_sem_palavras_manda_cadastrar_e_bloqueia(user: User, busca: dict) -> None:
    busca["palavras"].itens.clear()

    await user.open("/")

    await user.should_see("Nenhuma palavra cadastrada para este idioma. Cadastre na aba Palavras-chave.")
    (botao,) = user.find(kind=ui.button, content="Descobrir candidatos").elements
    assert not botao.enabled


async def test_numero_invalido_no_periodo_explica_e_bloqueia(user: User, busca: dict) -> None:
    await user.open("/")

    user.find(marker="periodo-em-meses").clear()
    await asyncio.sleep(1.5)

    await user.should_see("Use números inteiros de 1 em diante")
    (botao,) = user.find(kind=ui.button, content="Descobrir candidatos").elements
    assert not botao.enabled


async def test_erro_da_busca_vira_mensagem_e_libera_o_botao(user: User, busca: dict) -> None:
    busca["descobrir"].erro = ErroSonda("A cota de busca do YouTube acabou por hoje.")
    await user.open("/")
    user.find(kind=ui.button, content="Descobrir candidatos").click()

    user.find(kind=ui.button, content="Sim, buscar").click()
    await asyncio.sleep(1.5)

    await user.should_see("A cota de busca do YouTube acabou por hoje.")
    (botao,) = user.find(kind=ui.button, content="Descobrir candidatos").elements
    assert botao.enabled


async def test_configuracao_quebrada_nao_derruba_a_janela_e_bloqueia_o_descobrir(
    user: User, busca: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    def quebrada():
        raise ErroSonda("O arquivo de configuração está com erro.")

    monkeypatch.setattr(composicao, "configuracao", quebrada)

    await user.open("/")

    await user.should_see("O arquivo de configuração está com erro.")
    (botao,) = user.find(kind=ui.button, content="Descobrir candidatos").elements
    assert not botao.enabled


# --- Termos iniciais pelo tema do canal (aba Palavras-chave) --------------------------------


def _relatorio_com_titulos(titulos: list[str], titulos_disponiveis: bool = True) -> RelatorioCanal:
    videos = [
        VideoDoRelatorio(
            f"v{i}", titulo, timedelta(minutes=10), ResumoAlcance(f"v{i}", 500, 5, 0.01),
            DesempenhoVideo(f"v{i}", 20, 5, 30.0, 40.0, 0, tipo="VIDEO_ON_DEMAND"), None, None,
        )
        for i, titulo in enumerate(titulos)
    ]
    return RelatorioCanal(
        datetime(2026, 12, 6, 10, 42, tzinfo=UTC), date(2026, 11, 7), date(2026, 12, 4), videos,
        titulos_disponiveis, True, date(2026, 11, 7),
    )


async def test_termos_iniciais_pela_descricao_do_canal(user: User, palavras: _PalavrasFalsas) -> None:
    await user.open("/")

    user.find(marker="sobre-o-canal").type("Canal sobre horror cósmico e contos de Lovecraft.")
    user.find(kind=ui.button, content="Sugerir termos do meu canal").click()
    await asyncio.sleep(0.8)

    linhas = _tabela(user, "numero").rows
    assert any("horror" in l["termo"] for l in linhas)
    assert all(l["titulos"] == "da sua descrição" for l in linhas)
    assert not any(l["termo"] == "lovecraft" for l in linhas)  # já cadastrada


async def test_termos_iniciais_pelos_titulos_repetidos_dos_proprios_videos(
    user: User, palavras: _PalavrasFalsas, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        app, "carregar_relatorio",
        lambda: _relatorio_com_titulos(["Ranking dos contos", "Ranking dos mitos", "Outro assunto"]),
    )
    await user.open("/")

    user.find(kind=ui.button, content="Sugerir termos do meu canal").click()
    await asyncio.sleep(0.8)

    ranking = [l for l in _tabela(user, "numero").rows if l["termo"] == "ranking"]
    assert ranking and ranking[0]["titulos"] == "2 títulos"


async def test_sem_titulos_nem_descricao_explica_o_que_fazer(user: User, palavras: _PalavrasFalsas) -> None:
    await user.open("/")

    user.find(kind=ui.button, content="Sugerir termos do meu canal").click()
    await asyncio.sleep(0.5)

    await user.should_see("Sem sinal suficiente para sugerir.")


async def test_titulos_que_sao_so_ids_nao_viram_sugestao(
    user: User, palavras: _PalavrasFalsas, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        app, "carregar_relatorio",
        lambda: _relatorio_com_titulos(["abc123 xyz", "abc123 xyz"], titulos_disponiveis=False),
    )
    await user.open("/")

    user.find(kind=ui.button, content="Sugerir termos do meu canal").click()
    await asyncio.sleep(0.5)

    await user.should_see("Sem sinal suficiente para sugerir.")


async def test_a_pagina_aplica_o_tema_guardado_e_o_padrao_e_neutro(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.apresentacao.aparencia import aparencia_do_usuario

    ajustes = _AjustesFalsos()
    monkeypatch.setattr(composicao, "repositorio_ajustes", lambda: ajustes)
    assert aparencia_do_usuario() == ("neutro-escuro", None)

    ajustes.valores.update({"tema": "gabinete", "cor_de_destaque": "#F5D90A"})
    assert aparencia_do_usuario() == ("gabinete", "#F5D90A")
    ajustes.valores.update({"tema": "lixo", "cor_de_destaque": "azul"})
    assert aparencia_do_usuario() == ("neutro-escuro", None)

    await user.open("/")  # a página abre com o tema aplicado, sem quebrar
    await user.should_see("Sonda")


# --- Redesenho, fatia 2: menu lateral ---------------------------------------------------------


def _painel_ativo(user: User) -> str:
    (paineis,) = user.find(kind=ui.tab_panels).elements
    return paineis.value


async def test_menu_lateral_mostra_os_grupos_e_todas_as_telas(user: User) -> None:
    await user.open("/")

    for texto in ("Análise", "Busca"):
        await user.should_see(texto)
    for texto in ("Meu canal", "Nicho", "Candidatos", "Palavras-chave", "Descobrir", "Configuração", "Ajustes"):
        assert user.find(marker=marcador_do_menu(texto)).elements, texto


async def test_clicar_num_item_do_menu_troca_a_tela(user: User) -> None:
    await user.open("/")
    assert _painel_ativo(user) == "Meu canal"

    for destino in ("Nicho", "Candidatos", "Palavras-chave", "Descobrir", "Ajustes", "Configuração", "Meu canal"):
        user.find(marker=marcador_do_menu(destino)).click()
        assert _painel_ativo(user) == destino


async def test_cada_tela_abre_com_titulo_grande_e_linha_de_apoio(user: User, fila: dict) -> None:
    from sonda.apresentacao.cabecalhos_na_tela import TITULOS_DAS_TELAS

    await user.open("/")

    for tela in TITULOS_DAS_TELAS:
        (titulo,) = user.find(marker=f"titulo-{marcador_do_menu(tela)}").elements
        assert titulo.text == tela
    await user.should_see("Dados de 07/11/2026 a 04/12/2026 · 28 dias")
    await user.should_see("2 candidatos a decidir")


async def test_botoes_de_acao_ficam_no_cabecalho_ao_lado_do_titulo(user: User) -> None:
    await user.open("/")

    (atualizar,) = user.find(kind=ui.button, content="Atualizar").elements
    (titulo,) = user.find(marker=f"titulo-{marcador_do_menu('Meu canal')}").elements
    cabecalho = titulo.parent_slot.parent.parent_slot.parent  # coluna de textos -> linha do cabeçalho
    assert atualizar in cabecalho.descendants()


async def test_faltando_configuracao_o_menu_abre_na_tela_configuracao(user: User) -> None:
    ESTADO["atual"] = NADA_PRONTO

    await user.open("/")

    assert _painel_ativo(user) == "Configuração"


async def test_contador_do_menu_mostra_quantos_candidatos_esperam_decisao_e_acompanha(
    user: User, fila: dict
) -> None:
    await user.open("/")
    (contador,) = user.find(marker="contador-de-candidatos").elements
    assert contador.text == "2"

    await _marcar(user, 0)
    user.find(kind=ui.button, content="Aprovar selecionados").click()
    await asyncio.sleep(0.8)

    (contador,) = user.find(marker="contador-de-candidatos").elements
    assert contador.text == "1"


async def test_sem_candidatos_o_contador_fica_escondido(user: User, fila: dict) -> None:
    fila["candidatos"].itens.clear()

    await user.open("/")

    await user.should_not_see(marker="contador-de-candidatos")  # escondido: nenhum número a mostrar


# --- Ajuda da IA ------------------------------------------------------------------


def _previa(user: User) -> str:
    (previa,) = user.find(marker="previa-do-pacote").elements
    return previa.text


def _caixa(user: User, bloco: str):
    (caixa,) = user.find(marker=f"bloco-{bloco}").elements
    return caixa


async def test_ajuda_da_ia_aparece_no_menu_e_monta_a_previa_com_o_que_ha_de_dado(
    user: User, palavras: _PalavrasFalsas
) -> None:
    from sonda.apresentacao.ajuda_da_ia_na_tela import PERGUNTAS_PRONTAS

    await user.open("/")
    user.find(marker=marcador_do_menu("Ajuda da IA")).click()

    assert _painel_ativo(user) == "Ajuda da IA"
    previa = _previa(user)
    assert previa.startswith("# Pedido\n\n" + PERGUNTAS_PRONTAS[0])
    assert "## Meu canal (07/11/2026 a 04/12/2026, 28 dias)" in previa
    assert "## Palavras-chave" in previa and "## Regras de cautela" in previa
    assert "## Outliers" not in previa  # ainda não lidos: não entram nem gastam cota


async def test_outliers_nao_lidos_ficam_desabilitados_e_explicam_o_motivo(
    user: User, palavras: _PalavrasFalsas
) -> None:
    await user.open("/")

    assert not _caixa(user, "outliers").enabled and not _caixa(user, "outliers").value
    assert _caixa(user, "funil").enabled and _caixa(user, "funil").value
    await user.should_see("Leia os outliers no Nicho antes (isso gasta cota, por isso o app não faz sozinho).")


async def test_desmarcar_um_bloco_tira_a_secao_da_previa_e_mostra_o_tamanho_de_cada_um(
    user: User, palavras: _PalavrasFalsas
) -> None:
    await user.open("/")
    await user.should_see("caracteres")

    caixa = _caixa(user, "funil")
    caixa.set_value(False)
    await asyncio.sleep(0.3)

    assert "## Meu canal" not in _previa(user)
    assert "## Palavras-chave" in _previa(user)
    (contagem,) = user.find(marker="contagem-do-pacote").elements
    assert contagem.text.endswith(" caracteres")


async def test_outra_pergunta_aparece_na_previa(user: User, palavras: _PalavrasFalsas) -> None:
    from sonda.apresentacao.ajuda_da_ia_na_tela import OUTRA_PERGUNTA

    await user.open("/")
    (escolha,) = user.find(marker="pergunta").elements
    escolha.set_value(OUTRA_PERGUNTA)
    (campo,) = user.find(marker="outra-pergunta").elements
    campo.set_value("Vale a pena fazer um Short por semana?")
    await asyncio.sleep(0.3)

    assert _previa(user).startswith("# Pedido\n\nVale a pena fazer um Short por semana?")


async def test_outliers_lidos_no_nicho_liberam_o_bloco_sem_nova_leitura(
    user: User, nicho: dict, palavras: _PalavrasFalsas
) -> None:
    await user.open("/")
    assert nicho["fonte"].chamadas == []  # abrir a tela não leu nada
    user.find(kind=ui.button, content="Ver outliers").click()
    user.find(kind=ui.button, content="Sim, ler os canais").click()
    await asyncio.sleep(2.0)

    assert nicho["fonte"].chamadas == ["UC1"]  # uma leitura só, a do Nicho
    assert _caixa(user, "outliers").enabled and _caixa(user, "outliers").value
    assert "## Outliers do nicho (primeiros 1 de 1;" in _previa(user)


# --- Aba Nicho: a última leitura de outliers fica guardada no banco ----------------------


def _guardar_leitura(canais: list[Canal]) -> None:
    from sonda.dominio.modelos import Outlier
    from sonda.dominio.relatorio import RelatorioOutliers

    video = Video("guardado", "UC1", 7000, datetime(2026, 3, 5, tzinfo=UTC), TipoVideo.LONGO, "O guardado", "Canal Um")
    leitura = RelatorioOutliers(
        datetime(2026, 12, 6, 14, 2).astimezone(), _ConfigFalsa.limiares, canais, [Outlier(video, 7.5)]
    )
    composicao.repositorio_leitura_outliers().salvar(leitura)


def _tabela_de_outliers(user: User):
    (tabela,) = [t for t in user.find(ui.table).elements if t.columns and t.columns[0]["name"] == "razao"]
    return tabela


async def test_o_nicho_abre_ja_com_a_leitura_guardada_sem_gastar_cota(user: User, nicho: dict) -> None:
    _guardar_leitura([Canal("UC1", "Canal Um")])

    await user.open("/")

    assert [l["video_id"] for l in _tabela_de_outliers(user).rows] == ["guardado"]
    await user.should_see("lido em 06/12/2026, 14:02")
    await user.should_not_see("A lista mudou depois desta leitura")
    assert nicho["fonte"].chamadas == []


async def test_ver_outliers_guarda_a_leitura_e_substitui_a_anterior(user: User, nicho: dict) -> None:
    _guardar_leitura([Canal("UC1", "Canal Um")])
    await user.open("/")
    user.find(kind=ui.button, content="Ver outliers").click()
    await user.should_see("cerca de 9 unidades")  # a confirmação de cota continua valendo

    user.find(kind=ui.button, content="Sim, ler os canais").click()
    await asyncio.sleep(1.5)

    guardada = composicao.repositorio_leitura_outliers().carregar()
    assert [o.video.id for o in guardada.outliers] == ["estrela"]
    assert [l["video_id"] for l in _tabela_de_outliers(user).rows] == ["estrela"]


async def test_nota_quando_a_lista_mudou_depois_da_leitura(user: User, nicho: dict) -> None:
    _guardar_leitura([Canal("UC1", "Canal Um"), Canal("UC9", "Canal que saiu")])

    await user.open("/")

    await user.should_see("A lista mudou depois desta leitura; leia de novo para incluir as mudanças.")
    assert nicho["fonte"].chamadas == []  # avisar não lê nada


async def test_a_ajuda_da_ia_usa_a_leitura_guardada(user: User, nicho: dict, palavras: _PalavrasFalsas) -> None:
    _guardar_leitura([Canal("UC1", "Canal Um")])

    await user.open("/")

    assert _caixa(user, "outliers").enabled and _caixa(user, "outliers").value
    assert "## Outliers do nicho (primeiros 1 de 1;" in _previa(user)
    assert nicho["fonte"].chamadas == []


# --- Ajustes: cartão Backup ----------------------------------------------------------------


class _CopiadorFalso:
    def __init__(self, erro: Exception | None = None, guardado=None) -> None:
        self.erro, self.guardado, self.pedidos = erro, guardado, []

    def fazer(self, nome_base: str):
        from pathlib import Path

        from sonda.dominio.backup import InfoDoBackup

        self.pedidos.append(nome_base)
        if self.erro:
            raise self.erro
        self.guardado = InfoDoBackup(
            Path(f"C:/sonda/dados/backups/{nome_base}.db"), datetime(2026, 12, 6, 14, 10).astimezone(), 389_120
        )
        return self.guardado

    def ultimo(self):
        return self.guardado


async def test_o_cartao_backup_comeca_sem_backup_e_nao_copia_ao_abrir(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    copiador = _CopiadorFalso()
    monkeypatch.setattr(composicao, "copiador_do_banco", lambda: copiador)

    await user.open("/")

    await user.should_see("Nenhum backup ainda.")
    await user.should_see("Fazer backup agora")
    await user.should_not_see("Abrir pasta dos backups")
    assert copiador.pedidos == []


async def test_fazer_backup_mostra_caminho_ultimo_e_abre_a_pasta(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    copiador, abertas = _CopiadorFalso(), []
    monkeypatch.setattr(composicao, "copiador_do_banco", lambda: copiador)
    monkeypatch.setattr(app, "abrir_pasta", abertas.append)
    await user.open("/")

    user.find(kind=ui.button, content="Fazer backup agora").click()
    await asyncio.sleep(0.5)

    assert len(copiador.pedidos) == 1
    await user.should_see("Backup salvo em: " + str(Path("C:/sonda/dados/backups/sonda_")))
    await user.should_see("Último backup: 06/12/2026, 14:10 (380 KB)")
    user.find(kind=ui.button, content="Abrir pasta dos backups").click()
    assert abertas == [Path("C:/sonda/dados/backups")]


async def test_o_ultimo_backup_ja_aparece_ao_abrir_os_ajustes(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    from pathlib import Path

    from sonda.dominio.backup import InfoDoBackup

    antigo = InfoDoBackup(Path("C:/x/sonda_a.db"), datetime(2026, 12, 5, 9, 30).astimezone(), 2048)
    monkeypatch.setattr(composicao, "copiador_do_banco", lambda: _CopiadorFalso(guardado=antigo))

    await user.open("/")

    await user.should_see("Último backup: 05/12/2026, 09:30 (2 KB)")


async def test_erro_de_disco_no_backup_vira_mensagem_em_portugues(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(composicao, "copiador_do_banco", lambda: _CopiadorFalso(OSError(28, "Não há espaço no disco")))
    await user.open("/")

    user.find(kind=ui.button, content="Fazer backup agora").click()
    await asyncio.sleep(0.5)

    await user.should_see("Não consegui fazer o backup: Não há espaço no disco.")
    await user.should_not_see("Backup salvo em")


# --- Faixa de aviso: o login deve vencer ---------------------------------------------------


def _status_do_login(monkeypatch: pytest.MonkeyPatch, situacao, dias=None):
    from sonda.dominio.validade_do_login import StatusDoLogin

    status = {"atual": StatusDoLogin(situacao, dias, date(2026, 12, 8))}
    monkeypatch.setattr(composicao, "status_do_login", lambda: status["atual"])
    return status


async def test_sem_aviso_nao_ha_faixa_do_login(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    from sonda.dominio.validade_do_login import SituacaoDoLogin

    _status_do_login(monkeypatch, SituacaoDoLogin.SEM_AVISO)

    await user.open("/")

    await user.should_not_see("Seu login deve")
    await user.should_not_see(marker="faixa-do-login")


@pytest.mark.parametrize("tela", ["Meu canal", "Nicho", "Candidatos", "Palavras-chave", "Descobrir", "Ajuda da IA", "Configuração", "Ajustes"])
async def test_a_faixa_do_login_aparece_em_todas_as_telas(
    user: User, monkeypatch: pytest.MonkeyPatch, tela: str
) -> None:
    from sonda.dominio.validade_do_login import SituacaoDoLogin

    _status_do_login(monkeypatch, SituacaoDoLogin.VENCE_EM_BREVE, 2)
    await user.open("/")
    user.find(marker=marcador_do_menu(tela)).click()

    await user.should_see("Seu login deve vencer em 2 dias.")
    await user.should_see("Entrar de novo")


async def test_login_vencido_pelo_calculo_diz_que_deve_ter_vencido(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.dominio.validade_do_login import SituacaoDoLogin

    _status_do_login(monkeypatch, SituacaoDoLogin.VENCIDO)

    await user.open("/")

    await user.should_see("Seu login deve ter vencido.")


async def test_entrar_de_novo_pela_faixa_faz_o_login_e_a_faixa_some(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.dominio.validade_do_login import SituacaoDoLogin, StatusDoLogin

    status = _status_do_login(monkeypatch, SituacaoDoLogin.VENCE_EM_BREVE, 1)
    logins: list[str] = []

    def entrar() -> None:
        logins.append("login")
        status["atual"] = StatusDoLogin(SituacaoDoLogin.SEM_AVISO, None, date(2026, 12, 13))

    monkeypatch.setattr(composicao, "fazer_login", entrar)
    await user.open("/")
    user.find(marker="entrar-de-novo-da-faixa").click()
    await asyncio.sleep(1.0)

    assert logins == ["login"]
    await user.should_not_see("Seu login deve vencer")


async def test_a_configuracao_diz_por_volta_de_que_dia_o_login_vence(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sonda.dominio.validade_do_login import SituacaoDoLogin

    _status_do_login(monkeypatch, SituacaoDoLogin.SEM_AVISO)
    await user.open("/")
    user.find(marker=marcador_do_menu("Configuração")).click()

    await user.should_see("deve vencer por volta de 08/12")


class _Resposta:
    """Algo que se pode `await`, como o retorno do ui.run_javascript."""

    def __init__(self, valor) -> None:
        self.valor = valor

    def __await__(self):
        return self.valor
        yield  # pragma: no cover  (faz deste método um gerador)


def _js_falso(monkeypatch: pytest.MonkeyPatch, resposta: bool) -> list[str]:
    from sonda.apresentacao import painel_ajuda_da_ia

    codigos: list[str] = []

    def executar(codigo: str, **_):
        codigos.append(codigo)
        return _Resposta(resposta)

    monkeypatch.setattr(painel_ajuda_da_ia.ui, "run_javascript", executar)
    return codigos


async def test_copiar_pacote_copia_o_texto_da_previa_e_confirma(
    user: User, palavras: _PalavrasFalsas, monkeypatch: pytest.MonkeyPatch
) -> None:
    await user.open("/")
    codigos = _js_falso(monkeypatch, True)

    user.find(kind=ui.button, content="Copiar pacote").click()
    await asyncio.sleep(0.3)

    assert len(codigos) == 1 and "navigator.clipboard.writeText" in codigos[0]
    assert "# Pedido" in codigos[0]
    await user.should_see("Copiado! Cole na IA que você usa.")


async def test_se_a_copia_falhar_seleciona_o_texto_e_manda_usar_ctrl_c(
    user: User, palavras: _PalavrasFalsas, monkeypatch: pytest.MonkeyPatch
) -> None:
    await user.open("/")
    codigos = _js_falso(monkeypatch, False)

    user.find(kind=ui.button, content="Copiar pacote").click()
    await asyncio.sleep(0.3)

    assert any("selectNodeContents" in c for c in codigos)
    await user.should_see("use Ctrl+C para copiar")


class _GravadorDoPacote:
    def __init__(self, tmp_path, erro: OSError | None = None) -> None:
        self.pasta, self.erro, self.gravados = tmp_path, erro, []

    def gravar_pacote_ia(self, texto: str, nome_base: str):
        if self.erro:
            raise self.erro
        caminho = self.pasta / f"{nome_base}.md"
        caminho.write_text(texto, encoding="utf-8")
        self.gravados.append(caminho)
        return caminho


async def test_salvar_pacote_grava_o_md_mostra_o_caminho_e_abre_a_pasta(
    user: User, palavras: _PalavrasFalsas, nicho: dict, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    gravador = _GravadorDoPacote(tmp_path)
    monkeypatch.setattr(composicao, "gravador_do_pacote_da_ia", lambda: gravador)
    abertas: list = []
    monkeypatch.setattr(app, "abrir_pasta", abertas.append)
    await user.open("/")

    user.find(kind=ui.button, content="Salvar como .md").click()
    await asyncio.sleep(0.3)

    (caminho,) = gravador.gravados
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{4}_pacote_ia\.md", caminho.name)  # hora local: depende do fuso
    assert caminho.read_text(encoding="utf-8") == _previa(user)  # o arquivo é exatamente a prévia
    await user.should_see(f"Salvo em: {caminho}")
    user.find(kind=ui.button, content="Abrir pasta dos relatórios").click()
    assert abertas == [tmp_path]


async def test_erro_ao_salvar_mostra_mensagem_em_portugues_sem_botao_de_pasta(
    user: User, palavras: _PalavrasFalsas, nicho: dict, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    gravador = _GravadorDoPacote(tmp_path, PermissionError(13, "Permissão negada"))
    monkeypatch.setattr(composicao, "gravador_do_pacote_da_ia", lambda: gravador)
    await user.open("/")

    user.find(kind=ui.button, content="Salvar como .md").click()
    await asyncio.sleep(0.3)

    await user.should_see("Não consegui salvar o pacote na pasta de relatórios: Permissão negada.")
    await user.should_not_see("Abrir pasta dos relatórios")


async def test_atalhos_abrem_so_os_tres_sites_no_navegador_do_sistema(
    user: User, palavras: _PalavrasFalsas, monkeypatch: pytest.MonkeyPatch
) -> None:
    import webbrowser

    abertos: list[str] = []
    monkeypatch.setattr(webbrowser, "open", abertos.append)
    await user.open("/")

    for nome in ("Claude", "ChatGPT", "Gemini"):
        user.find(kind=ui.button, content=nome).click()

    assert abertos == ["https://claude.ai", "https://chatgpt.com", "https://gemini.google.com"]
