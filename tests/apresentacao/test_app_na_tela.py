"""O fluxo dos botões da janela, simulado pelo "usuário" do NiceGUI, com os casos de uso falsos."""

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest
from nicegui import ui
from nicegui.events import GenericEventArguments
from nicegui.testing import User

from sonda import composicao
from sonda.apresentacao import app
from sonda.apresentacao.tarefa_na_tela import Desfecho
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.estado_configuracao import EstadoConfiguracao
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
    ESTADO["atual"] = TUDO_PRONTO

    # Uma página definida aqui: ao fim de cada teste o NiceGUI tira do sys.modules o módulo da
    # função da página (e os pais), o que bagunçaria os testes seguintes se fosse `sonda.*`.
    @ui.page("/")
    def pagina() -> None:
        app._pagina()


async def test_a_tela_mostra_o_estado_e_os_videos(user: User) -> None:
    await user.open("/")

    await user.should_see("Dados de 07/11/2026 a 04/12/2026 (28 dias)")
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

    await user.should_see("Dados de 07/11/2026 a 04/12/2026 (28 dias)")


async def test_faltando_configuracao_o_app_abre_na_aba_configuracao(user: User) -> None:
    ESTADO["atual"] = NADA_PRONTO

    await user.open("/")

    await user.should_see("Faltam 3 passos.")
    await user.should_see("Salvar e testar")
    await user.should_see("Escolher o arquivo JSON do client")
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
    await user.should_see("Faltam 2 passos.")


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
    user.find(kind=ui.tab, content="Configuração").click()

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
