"""O pacote de dados da tela "Ajuda da IA": o texto que o usuário copia e cola na IA que usa. Sem NiceGUI.

Nada aqui chama IA nem API: só junta, em Markdown, o que já está guardado ou carregado (funil, retenção
e fontes, outliers lidos, palavras-chave) com a pergunta escolhida e as regras de cautela. O app é
genérico: o texto fixo não cita nenhum nicho.
"""

import json
import webbrowser
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

from sonda.aplicacao.portas import GravadorDoPacoteDaIA
from sonda.aplicacao.salvar_pacote_ia import salvar_pacote_ia
from sonda.dominio.desempenho import rotulo_do_tipo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.formatacao import duracao_mmss, milhares, percentual, porcentagem
from sonda.dominio.fontes_de_trafego import rotulo_da_fonte
from sonda.dominio.modelos import Outlier
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.retencao import audiencia_em, maior_queda, momento_do_video, momentos_da_curva
from sonda.dominio.tipo_video import TipoVideo

PERGUNTAS_PRONTAS = (
    "Qual formato devo priorizar no meu próximo vídeo?",
    "Onde estou perdendo audiência nos meus vídeos?",
    "O que posso melhorar nos títulos e nas miniaturas?",
    "Quais outliers do nicho vale a pena adaptar ao meu canal?",
)
OUTRA_PERGUNTA = "Outra pergunta"
PERGUNTA_GENERICA = "Sem pergunta específica: diga o que mais chama a atenção nestes dados."
LIMITE_DE_CARACTERES = 30_000  # acima disso o pacote pode não caber na conversa da IA
LIMITE_DE_VIDEOS_COM_RETENCAO = 10
OUTLIERS_PADRAO = 30
OUTLIERS_MAXIMO = 100

SEM_DADOS_DO_CANAL = "Ainda não há dados do canal. Use Atualizar em Meu canal."
SEM_RETENCAO = "Nenhum vídeo tem retenção nem fontes baixadas. Use Atualizar em Meu canal."
SEM_OUTLIERS_LIDOS = "Leia os outliers no Nicho antes (isso gasta cota, por isso o app não faz sozinho)."
SEM_OUTLIERS_ACHADOS = "Nenhum outlier encontrado nos canais da lista."
SEM_PALAVRAS = "Nenhuma palavra cadastrada."

REGRAS_DE_CAUTELA = (
    "- Vídeos com poucas impressões (*) têm CTR pouco confiável: poucos cliques decidem o resultado.",
    "- Short e vídeo longo não se comparam: duração, retenção e alcance têm outra escala. Leia cada tipo separado.",
    "- Você é só assistente: não escreve o texto final do vídeo. Explique o raciocínio e diga o que "
    "ainda não dá para concluir com os dados.",
)
NOTA_DA_AJUDA = (
    "Seus dados ficam no PC até você colar o texto numa IA. Quem os recebe é o serviço que você escolher: "
    "confira os termos dele. A IA ajuda a decidir, mas o texto final dos seus vídeos continua sendo seu."
)
TEXTO_COPIADO = "Copiado! Cole na IA que você usa."
TEXTO_COPIA_FALHOU = (
    "Não consegui copiar sozinho. O texto da prévia está selecionado: use Ctrl+C para copiar."
)
# Só links: o app abre o site no navegador do sistema; nada de chave, API ou login.
SITES_DE_IA = {
    "Claude": "https://claude.ai",
    "ChatGPT": "https://chatgpt.com",
    "Gemini": "https://gemini.google.com",
}
_NOMES_DOS_IDIOMAS = {Idioma.PT: "Português", Idioma.EN: "Inglês"}
_CABECALHO_DO_FUNIL = (
    "| Vídeo | Tipo | Impressões | CTR | Views | Duração média | Retenção média | Inscritos |",
    "|---|---|---:|---:|---:|---:|---:|---:|",
)


class Bloco(Enum):
    """Na ordem em que entram no pacote."""

    FUNIL = "Funil do canal"
    RETENCAO = "Retenção e fontes de tráfego"
    OUTLIERS = "Outliers do nicho"
    PALAVRAS = "Palavras-chave"
    CAUTELA = "Regras de cautela"


@dataclass(frozen=True)
class DadosDaIA:
    """O que já está carregado ou guardado; nunca é buscado pela tela."""

    relatorio: RelatorioCanal | None  # None: sem dados do canal guardados
    outliers: Sequence[Outlier] | None  # None: ainda não lidos no Nicho (só ficam em memória)
    palavras: Sequence[Palavra]


@dataclass(frozen=True)
class PedidoDaIA:
    pergunta: str
    blocos: frozenset[Bloco]
    quantos_outliers: int


@dataclass(frozen=True)
class OpcaoDoBloco:
    bloco: Bloco
    disponivel: bool
    motivo: str | None  # por que está desabilitado
    tamanho: int  # caracteres estimados com os dados e o N de agora

    @property
    def rotulo(self) -> str:
        return self.bloco.value


@dataclass(frozen=True)
class PacoteDaIA:
    texto: str
    caracteres: int
    acima_do_limite: bool


@dataclass(frozen=True)
class ContagemDaPrevia:
    texto: str
    alerta: bool


def texto_da_contagem(pacote: PacoteDaIA) -> ContagemDaPrevia:
    contagem = texto_do_tamanho(pacote.caracteres)
    if pacote.acima_do_limite:
        return ContagemDaPrevia(
            f"{contagem}: acima de {milhares(LIMITE_DE_CARACTERES)}; a IA pode não aceitar tudo. "
            "Desmarque blocos ou reduza o número de outliers.",
            alerta=True,
        )
    return ContagemDaPrevia(contagem, alerta=False)


def javascript_para_copiar(texto: str) -> str:
    """Devolve true/false (promessa) se o navegador da janela aceitou copiar. O texto vai como literal JSON."""
    return f"return navigator.clipboard.writeText({json.dumps(texto)}).then(() => true).catch(() => false);"


def javascript_para_selecionar(id_do_elemento: int) -> str:
    """Seleciona o texto da prévia (plano B da cópia: o usuário usa Ctrl+C)."""
    return (
        f"const el = document.getElementById('c{id_do_elemento}'); const faixa = document.createRange(); "
        "faixa.selectNodeContents(el); const selecao = window.getSelection(); "
        "selecao.removeAllRanges(); selecao.addRange(faixa);"
    )


@dataclass(frozen=True)
class ResultadoDoSalvamento:
    mensagem: str
    erro: bool = False
    pasta: Path | None = None  # onde ficou, para o botão de abrir a pasta


def salvar_da_tela(texto: str, agora: datetime, gravador: GravadorDoPacoteDaIA) -> ResultadoDoSalvamento:
    try:
        caminho = salvar_pacote_ia(gravador, texto, nome_do_arquivo(agora))
    except ErroSonda as erro:
        return ResultadoDoSalvamento(str(erro), erro=True)
    return ResultadoDoSalvamento(f"Salvo em: {caminho}", pasta=caminho.parent)


def abrir_site_da_ia(nome: str, abrir: Callable[[str], object] = webbrowser.open) -> bool:
    """Abre só um dos sites da lista, pelo nome exato; qualquer outro valor é ignorado."""
    endereco = SITES_DE_IA.get(nome)
    if endereco is None:
        return False
    abrir(endereco)
    return True


def normalizar_quantos_outliers(valor: float | None) -> int:
    """O campo "primeiros N": vazio vale 30; entre 1 e 100."""
    if valor is None:
        return OUTLIERS_PADRAO
    return max(1, min(OUTLIERS_MAXIMO, int(valor)))


def texto_do_tamanho(caracteres: int) -> str:
    return "1 caractere" if caracteres == 1 else f"{milhares(caracteres)} caracteres"


def nome_do_arquivo(agora: datetime) -> str:
    """Base do nome (sem extensão), no padrão dos outros relatórios; quem grava acrescenta _2, _3 se já existir."""
    return f"{agora:%Y-%m-%d_%H%M}_pacote_ia"


def opcoes_dos_blocos(dados: DadosDaIA, quantos_outliers: int) -> list[OpcaoDoBloco]:
    opcoes = []
    for bloco in Bloco:
        motivo = _motivo_de_indisponivel(bloco, dados)
        tamanho = 0 if motivo else len(_texto_do_bloco(bloco, dados, quantos_outliers))
        opcoes.append(OpcaoDoBloco(bloco, motivo is None, motivo, tamanho))
    return opcoes


def pedido_padrao(dados: DadosDaIA, pergunta: str, quantos_outliers: int = OUTLIERS_PADRAO) -> PedidoDaIA:
    """Tudo marcado, exceto o que não tem dado."""
    blocos = frozenset(o.bloco for o in opcoes_dos_blocos(dados, quantos_outliers) if o.disponivel)
    return PedidoDaIA(pergunta, blocos, quantos_outliers)


def montar_pacote(dados: DadosDaIA, pedido: PedidoDaIA) -> PacoteDaIA:
    partes = [f"# Pedido\n\n{pedido.pergunta.strip() or PERGUNTA_GENERICA}"]
    for bloco in Bloco:
        if bloco in pedido.blocos and _motivo_de_indisponivel(bloco, dados) is None:
            partes.append(_texto_do_bloco(bloco, dados, pedido.quantos_outliers))
    texto = "\n\n".join(partes) + "\n"
    return PacoteDaIA(texto, len(texto), len(texto) > LIMITE_DE_CARACTERES)


# --- disponibilidade ------------------------------------------------------------------


def _motivo_de_indisponivel(bloco: Bloco, dados: DadosDaIA) -> str | None:
    relatorio = dados.relatorio
    sem_canal = relatorio is None or not relatorio.videos
    if bloco is Bloco.FUNIL:
        return SEM_DADOS_DO_CANAL if sem_canal else None
    if bloco is Bloco.RETENCAO:
        if sem_canal:
            return SEM_DADOS_DO_CANAL
        return None if _videos_com_retencao(relatorio) else SEM_RETENCAO
    if bloco is Bloco.OUTLIERS:
        if dados.outliers is None:
            return SEM_OUTLIERS_LIDOS
        return None if dados.outliers else SEM_OUTLIERS_ACHADOS
    if bloco is Bloco.PALAVRAS:
        return None if dados.palavras else SEM_PALAVRAS
    return None


def _videos_com_retencao(relatorio: RelatorioCanal) -> list[VideoDoRelatorio]:
    return [v for v in relatorio.videos if v.retencao is not None or v.trafego is not None]


# --- texto de cada bloco --------------------------------------------------------------


def _texto_do_bloco(bloco: Bloco, dados: DadosDaIA, quantos_outliers: int) -> str:
    if bloco is Bloco.CAUTELA:
        return "\n".join(["## Regras de cautela", "", *REGRAS_DE_CAUTELA])
    if bloco is Bloco.FUNIL:
        return _texto_do_funil(dados.relatorio)
    if bloco is Bloco.RETENCAO:
        return _texto_da_retencao(dados.relatorio)
    if bloco is Bloco.OUTLIERS:
        return _texto_dos_outliers(dados.outliers or [], quantos_outliers)
    return _texto_das_palavras(dados.palavras)


def _texto_do_funil(relatorio: RelatorioCanal | None) -> str:
    if relatorio is None:
        return ""
    linhas = [
        f"## Meu canal ({relatorio.inicio:%d/%m/%Y} a {relatorio.fim:%d/%m/%Y}, {relatorio.dias_cobertos} dias)",
        "",
        *_CABECALHO_DO_FUNIL,
    ]
    for video in relatorio.videos:
        alcance, desempenho = video.alcance, video.desempenho
        marca = "*" if alcance and alcance.poucos_dados else ""
        linhas.append(
            f"| {_celula(video.titulo)} "
            f"| {rotulo_do_tipo(desempenho.tipo) if desempenho else '-'} "
            f"| {milhares(alcance.impressoes) if alcance else '-'} "
            f"| {porcentagem(alcance.ctr) + marca if alcance else '-'} "
            f"| {milhares(desempenho.views) if desempenho else '-'} "
            f"| {duracao_mmss(desempenho.duracao_media) if desempenho else '-'} "
            f"| {percentual(desempenho.percentual_medio) if desempenho else '-'} "
            f"| {milhares(desempenho.inscritos_ganhos) if desempenho else '-'} |"
        )
    com_poucos_dados = [v.alcance for v in relatorio.videos if v.alcance and v.alcance.poucos_dados]
    if com_poucos_dados:
        limite = com_poucos_dados[0].limite_poucos_dados
        linhas += ["", f"\\* Menos de {limite} impressões no período: o CTR ainda diz pouco."]
    return "\n".join(linhas)


def _texto_da_retencao(relatorio: RelatorioCanal | None) -> str:
    if relatorio is None:
        return ""
    com_dados = _videos_com_retencao(relatorio)
    escolhidos = com_dados[:LIMITE_DE_VIDEOS_COM_RETENCAO]
    linhas = ["## Retenção e fontes de tráfego"]
    if len(com_dados) > len(escolhidos):
        linhas += ["", f"Só os vídeos mais vistos com esses dados ({len(escolhidos)} de {len(com_dados)})."]
    for video in escolhidos:
        linhas += ["", *_secao_do_video(video)]
    return "\n".join(linhas)


def _secao_do_video(video: VideoDoRelatorio) -> list[str]:
    duracao = video.duracao.total_seconds() if video.duracao else None
    endereco = f"https://youtu.be/{video.video_id}"
    linhas = [f"### {_celula(video.titulo)}", "", endereco + (f" · duração {duracao_mmss(duracao)}" if duracao else "")]
    curva = video.retencao
    if curva is not None and curva.pontos:
        linhas += ["", "Retenção:", "", "| Momento | Ainda assistindo | vs. parecidos (50 = mediana) |", "|---|---:|---:|"]
        for rotulo, razao in momentos_da_curva(duracao):
            perto = min(curva.pontos, key=lambda p: abs(p.razao_do_video - razao))
            relativo = "-" if perto.desempenho_relativo is None else f"{perto.desempenho_relativo * 100:.0f}"
            linhas.append(f"| {rotulo} | {audiencia_em(curva, razao) * 100:.0f}% | {relativo} |")
        queda = maior_queda(curva)
        if queda is not None:
            inicio, fim, tamanho = queda
            linhas += [
                "",
                f"Maior queda: entre {momento_do_video(inicio, duracao)} e "
                f"{momento_do_video(fim, duracao)} ({tamanho * 100:.0f} pontos de audiência).",
            ]
    trafego = video.trafego
    if trafego is not None and trafego.fontes:
        total = sum(f.views for f in trafego.fontes)
        linhas += ["", "Fontes de tráfego:", "", "| Fonte | Views | % das views | Minutos |", "|---|---:|---:|---:|"]
        for fonte in trafego.fontes:
            parte = fonte.views / total if total else 0.0
            linhas.append(
                f"| {rotulo_da_fonte(fonte.tipo)} | {milhares(fonte.views)} "
                f"| {porcentagem(parte)} | {milhares(fonte.minutos_assistidos)} |"
            )
    return linhas


def _texto_dos_outliers(outliers: Sequence[Outlier], quantos: int) -> str:
    ordenados = sorted(outliers, key=lambda o: -o.razao)
    escolhidos = ordenados[:quantos]
    linhas = [
        f"## Outliers do nicho (primeiros {len(escolhidos)} de {len(ordenados)}; razão = views ÷ mediana do canal)",
        "",
        "| Razão | Tipo | Views | Canal | Título |",
        "|---:|---|---:|---|---|",
    ]
    for outlier in escolhidos:
        video = outlier.video
        tipo = "Short" if video.tipo is TipoVideo.SHORT else "Longo"
        razao = f"{outlier.razao:.1f}".replace(".", ",") + "x"
        linhas.append(
            f"| {razao} | {tipo} | {milhares(video.views)} | {_celula(video.canal_nome)} | {_celula(video.titulo)} |"
        )
    return "\n".join(linhas)


def _texto_das_palavras(palavras: Sequence[Palavra]) -> str:
    linhas = ["## Palavras-chave", ""]
    for idioma in Idioma:
        termos = [p.termo for p in palavras if p.idioma is idioma]
        if termos:
            linhas.append(f"- {_NOMES_DOS_IDIOMAS[idioma]}: {', '.join(termos)}")
    return "\n".join(linhas)


def _celula(texto: str) -> str:
    """Uma linha só e sem a barra vertical, que quebraria a tabela."""
    return " ".join(texto.split()).replace("|", "\\|")
