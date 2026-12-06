"""Uma tarefa longa da tela (Atualizar, Tentar de novo): estado, andamento, resumo e erros.

Sem NiceGUI: a janela só liga os botões a isto e desenha a situação. Erros viram mensagem em
português (nunca traceback) e o botão sempre volta a ficar liberado.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sonda import composicao
from sonda.aplicacao.atualizar_canal import LIMITE_DE_VIDEOS, Falha, ResultadoAtualizacao
from sonda.aplicacao.completar_canal import ResultadoCompletar
from sonda.aplicacao.consultar_relatorios_alcance import SemJobDeAlcance
from sonda.aplicacao.gerar_relatorio_canal import ResultadoRelatorioCanal
from sonda.dominio.erros import ErroSonda

Progresso = Callable[[str], None]

TEXTO_DA_CONFIRMACAO = (
    "Atualizar baixa os dados novos do canal. Faz cerca de 30 consultas à Analytics API "
    "(mais a Reporting API, para impressões e CTR) e gasta cota delas; não toca na cota de "
    "busca. Pode levar um ou dois minutos."
)


TEXTO_DO_LOGIN = "O login do canal venceu ou ainda não foi feito. Clique em Entrar de novo."
TEXTO_DO_CLIENT = "Falta o client OAuth. Vá em Configuração e escolha o arquivo JSON dele."
TEXTO_DA_CHAVE = "Falta a chave da Data API. Vá em Configuração e cole a chave."
TEXTO_DO_JOB = (
    "A coleta de impressões e CTR ainda não foi ativada. "
    "Vá em Configuração e clique em Ativar impressões e CTR."
)


@dataclass(frozen=True)
class Desfecho:
    resumo: list[str]
    falhas: list[str]
    pasta: Path | None = None  # onde ficaram os arquivos gerados, para o botão "Abrir pasta"


@dataclass
class SituacaoDaTarefa:
    rodando: bool = False
    andamento: list[str] = field(default_factory=list)
    resumo: list[str] = field(default_factory=list)
    falhas: list[str] = field(default_factory=list)
    pasta: Path | None = None
    erro: str | None = None
    precisa_de_login: bool = False

    @property
    def pode_tentar_de_novo(self) -> bool:
        return bool(self.falhas)


Tarefa = Callable[[Progresso], Desfecho]


def executar_tarefa(tarefa: Tarefa, situacao: SituacaoDaTarefa) -> None:
    """Roda a tarefa registrando tudo em `situacao`; ignora um segundo clique durante a execução."""
    if situacao.rodando:
        return
    situacao.rodando = True
    situacao.andamento, situacao.resumo, situacao.falhas = [], [], []
    situacao.pasta = None
    situacao.erro, situacao.precisa_de_login = None, False
    try:
        desfecho = tarefa(lambda mensagem: situacao.andamento.append(mensagem.strip()))
        situacao.resumo, situacao.falhas, situacao.pasta = desfecho.resumo, desfecho.falhas, desfecho.pasta
    except Exception as erro:  # a janela nunca mostra traceback
        situacao.erro = _texto_do_erro(erro)
        situacao.precisa_de_login = composicao.precisa_refazer_login(erro)
    finally:
        situacao.rodando = False


def _texto_do_erro(erro: Exception) -> str:
    """Mensagem para a janela: orientação dentro do app, sem comando de terminal nem caminho."""
    if composicao.precisa_refazer_login(erro):
        return TEXTO_DO_LOGIN
    peca = composicao.erro_de_configuracao(erro)
    if peca == "cliente":
        return TEXTO_DO_CLIENT
    if peca == "chave":
        return TEXTO_DA_CHAVE
    if isinstance(erro, SemJobDeAlcance):
        return TEXTO_DO_JOB
    if isinstance(erro, ErroSonda):
        return str(erro)
    return composicao.explicar_erro_de_rede(erro) or f"Erro inesperado ({type(erro).__name__}): {erro}"


def desfecho_da_atualizacao(resultado: ResultadoAtualizacao) -> Desfecho:
    alcance, desempenho = resultado.alcance, resultado.desempenho
    resumo = [
        _linha_do_alcance(alcance.dias_novos, alcance.dias_ja_guardados),
        f"Desempenho: {_videos(desempenho.videos)} de "
        f"{desempenho.inicio:%d/%m/%Y} a {desempenho.fim:%d/%m/%Y}.",
    ]
    if resultado.videos:
        resumo += [
            f"Retenção: {resultado.retencoes} de {_videos(resultado.videos)}.",
            f"Fontes de tráfego: {resultado.fontes} de {_videos(resultado.videos)}.",
        ]
    else:
        resumo.append(
            "Nenhum vídeo teve views no período: retenção e fontes de tráfego não foram baixadas."
        )
    resumo += _aviso_do_limite(resultado.videos_fora_do_limite)
    return Desfecho(resumo, _falhas_agrupadas(resultado.falhas))


def desfecho_do_tentar_de_novo(resultado: ResultadoCompletar) -> Desfecho:
    if resultado.videos == 0:
        resumo = [
            f"Nada a baixar: os {resultado.ja_completos} vídeos mais vistos já tinham retenção e fontes."
        ]
    else:
        resumo = [
            f"Retenção: {_baixadas(resultado.retencoes)}.",
            f"Fontes de tráfego: {_baixadas(resultado.fontes)}.",
        ]
        ja = resultado.ja_completos
        if ja:
            resumo.append(f"{ja} já estava completo." if ja == 1 else f"{ja} já estavam completos.")
    resumo += _aviso_do_limite(resultado.videos_fora_do_limite)
    return Desfecho(resumo, _falhas_agrupadas(resultado.falhas))


def desfecho_do_relatorio(resultado: ResultadoRelatorioCanal) -> Desfecho:
    resumo = [f"Relatório do canal gerado ({_videos(resultado.videos)})."]
    resumo += [caminho.name for caminho in resultado.caminhos]
    if resultado.pendencias:
        falta = "Falta 1 dado" if resultado.pendencias == 1 else f"Faltam {resultado.pendencias} dados"
        resumo.append(
            f"{falta} no relatório (retenção, fontes ou desempenho ainda não baixados). "
            "Use Atualizar ou Tentar de novo."
        )
    pasta = resultado.caminhos[0].parent if resultado.caminhos else None
    return Desfecho(resumo, [], pasta)


def _linha_do_alcance(novos: int, ja_guardados: int) -> str:
    guardados = "1 já estava guardado" if ja_guardados == 1 else f"{ja_guardados} já estavam guardados"
    if novos == 0:
        ja = "1 já guardado" if ja_guardados == 1 else f"{ja_guardados} já guardados"
        return f"Alcance: nenhum dia novo ({ja})."
    dias = "1 dia novo" if novos == 1 else f"{novos} dias novos"
    return f"Alcance: {dias}; {guardados}."


def _videos(quantos: int) -> str:
    return "1 vídeo" if quantos == 1 else f"{quantos} vídeos"


def _baixadas(quantas: int) -> str:
    return "1 baixada" if quantas == 1 else f"{quantas} baixadas"


def _aviso_do_limite(fora: int) -> list[str]:
    if not fora:
        return []
    return [
        f"Só os {LIMITE_DE_VIDEOS} mais vistos entram na retenção e nas fontes; {fora} ficaram de fora."
    ]


def _falhas_agrupadas(falhas: list[Falha]) -> list[str]:
    linhas = []
    for mensagem in dict.fromkeys(falha.mensagem for falha in falhas):
        quais = sorted({f"{f.etapa} de {f.video_id}" for f in falhas if f.mensagem == mensagem})
        linhas.append(f"{mensagem} ({', '.join(quais)})")
    return linhas
