"""O fluxo dos botões da janela, simulado pelo "usuário" do NiceGUI, com os casos de uso falsos."""

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest
from nicegui import ui
from nicegui.testing import User

from sonda import composicao
from sonda.apresentacao import app
from sonda.apresentacao.tarefa_na_tela import Desfecho
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.resumo_alcance import ResumoAlcance

pytest_plugins = ["nicegui.testing.user_plugin"]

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

    await user.should_see("O login do canal venceu.")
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
