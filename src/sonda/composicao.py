"""Ponto único de montagem: liga as portas às implementações concretas."""

from datetime import UTC, datetime
from pathlib import Path

from sonda.aplicacao.controlar_cota_busca import FonteBuscaContada
from sonda.aplicacao.fonte_sob_demanda import FonteDetalhesSobDemanda
from sonda.aplicacao.validade_do_login import consultar_status_do_login, registrar_login
from sonda.aplicacao.portas import (
    ConferidorDeChave,
    FonteBusca,
    FonteCandidatos,
    FonteAnalytics,
    FonteDesempenho,
    FonteDetalhesDeVideos,
    FonteCanais,
    FonteRetencao,
    FonteTrafego,
    FonteVideos,
    GerenciadorJobs,
    GravadorDoPacoteDaIA,
    GravadorRelatorioDoCanal,
    GravadorRelatorios,
    GuardaDeSegredos,
    RegistroConsumo,
    RepositorioAjustes,
    RepositorioAlcance,
    RepositorioCandidatos,
    RepositorioDesempenho,
    RepositorioLista,
    CopiadorDoBanco,
    RepositorioLeituraOutliers,
    RepositorioPalavras,
    RepositorioRetencao,
    RepositorioTrafego,
)
from sonda.infraestrutura.alcance_sqlite import RepositorioAlcanceSqlite
from sonda.infraestrutura.candidatos_sqlite import RepositorioCandidatosSqlite
from sonda.infraestrutura.config import Configuracao, carregar_configuracao
from sonda.infraestrutura.consumo_sqlite import RegistroConsumoSqlite
from sonda.infraestrutura.desempenho_sqlite import RepositorioDesempenhoSqlite
from sonda.aplicacao.gerenciar_ajustes import limite_poucos_dados as _limite_poucos_dados
from sonda.dominio.estado_configuracao import EstadoConfiguracao
from sonda.infraestrutura.ajustes_sqlite import RepositorioAjustesSqlite
from sonda.infraestrutura.estado_configuracao import ler_estado_da_configuracao
from sonda.infraestrutura.lista_sqlite import RepositorioListaSqlite
from sonda.dominio.validade_do_login import StatusDoLogin
from sonda.infraestrutura.backup_sqlite import BackupDoBancoSqlite
from sonda.infraestrutura.leitura_outliers_sqlite import RepositorioLeituraOutliersSqlite
from sonda.infraestrutura.palavras_sqlite import RepositorioPalavrasSqlite
from sonda.infraestrutura.relatorios.gravador import GravadorRelatoriosArquivos
from sonda.infraestrutura.retencao_sqlite import RepositorioRetencaoSqlite
from sonda.infraestrutura.trafego_sqlite import RepositorioTrafegoSqlite
from sonda.infraestrutura.segredos import ChaveAusente, SegredosEmArquivos, ler_chave
from sonda.infraestrutura.youtube.analytics_api import AnalyticsApi
from sonda.infraestrutura.youtube.busca_api import FonteBuscaDataApi
from sonda.infraestrutura.youtube.certificados import (
    confiar_nos_certificados_do_sistema as _confiar_nos_certificados_do_sistema,
)
from sonda.infraestrutura.youtube.conferidor_de_chave import ConferidorDeChaveDataApi
from sonda.infraestrutura.youtube.data_api import FonteDataApi
from sonda.infraestrutura.youtube.login import fazer_login as _fazer_login
from sonda.infraestrutura.youtube.login import (
    ClienteAusente,
    LoginAusente,
    LoginVencido,
    localizar_cliente,
    obter_credenciais,
)
from sonda.infraestrutura.youtube.rede import explicar_erro_de_rede as _explicar_erro_de_rede
from sonda.infraestrutura.youtube.relatorios_em_lote import RelatoriosEmLote
from sonda.infraestrutura.youtube.transporte import TransporteGoogle

RAIZ_DO_PROJETO = Path(__file__).resolve().parents[2]
CAMINHO_CONFIG = RAIZ_DO_PROJETO / "config" / "sonda.toml"
CAMINHO_BANCO = RAIZ_DO_PROJETO / "dados" / "sonda.db"
CAMINHO_PACOTE_DE_CERTIFICADOS = RAIZ_DO_PROJETO / "dados" / "certificados_do_sistema.pem"
PASTA_RELATORIOS = RAIZ_DO_PROJETO / "relatorios"
PASTA_BACKUPS = RAIZ_DO_PROJETO / "dados" / "backups"
PASTA_SEGREDOS = RAIZ_DO_PROJETO / "config" / "segredos"
CAMINHO_CHAVE = PASTA_SEGREDOS / "chave_data_api.txt"
CAMINHO_TOKEN = PASTA_SEGREDOS / "token_analytics.json"


def _confiar_nos_certificados(destino: Path) -> None:
    _confiar_nos_certificados_do_sistema(destino)


def confiar_nos_certificados_do_windows() -> None:
    """Faz o Google ser acessado também com os certificados do Windows (antivírus que inspeciona HTTPS).

    A verificação nunca é desligada. Se não der para gravar o pacote, segue sem ele: o app abre e
    o erro de certificado, se vier, aparece com a mensagem clara.
    """
    try:
        _confiar_nos_certificados(CAMINHO_PACOTE_DE_CERTIFICADOS)
    except OSError:
        pass


def guarda_de_segredos() -> GuardaDeSegredos:
    """Onde o app grava a chave e o client OAuth (o usuário nunca abre esses arquivos)."""
    return SegredosEmArquivos(PASTA_SEGREDOS, CAMINHO_CHAVE)


def conferidor_de_chave() -> ConferidorDeChave:
    return ConferidorDeChaveDataApi()


def precisa_refazer_login(erro: BaseException) -> bool:
    """O erro some se o usuário entrar de novo (login vencido ou nunca feito)."""
    return isinstance(erro, (LoginVencido, LoginAusente))


def erro_de_configuracao(erro: BaseException) -> str | None:
    """'cliente' ou 'chave' quando falta essa peça da configuração; None para qualquer outro erro."""
    if isinstance(erro, ClienteAusente):
        return "cliente"
    if isinstance(erro, ChaveAusente):
        return "chave"
    return None


def explicar_erro_de_rede(erro: BaseException) -> str | None:
    """Mensagem em português para falha de rede ou certificado; None para qualquer outro erro."""
    return _explicar_erro_de_rede(erro)


def configuracao() -> Configuracao:
    return carregar_configuracao(CAMINHO_CONFIG)


def repositorio_lista() -> RepositorioLista:
    return RepositorioListaSqlite(CAMINHO_BANCO)


def repositorio_candidatos() -> RepositorioCandidatos:
    return RepositorioCandidatosSqlite(CAMINHO_BANCO)


def copiador_do_banco() -> CopiadorDoBanco:
    return BackupDoBancoSqlite(CAMINHO_BANCO, PASTA_BACKUPS)


def repositorio_leitura_outliers() -> RepositorioLeituraOutliers:
    return RepositorioLeituraOutliersSqlite(CAMINHO_BANCO)


def repositorio_palavras() -> RepositorioPalavras:
    return RepositorioPalavrasSqlite(CAMINHO_BANCO)


def registro_consumo() -> RegistroConsumo:
    return RegistroConsumoSqlite(CAMINHO_BANCO)


def gravador_de_relatorios() -> GravadorRelatorios:
    return GravadorRelatoriosArquivos(PASTA_RELATORIOS)


def gravador_do_pacote_da_ia() -> GravadorDoPacoteDaIA:
    return GravadorRelatoriosArquivos(PASTA_RELATORIOS)


def gravador_do_relatorio_do_canal() -> GravadorRelatorioDoCanal:
    return GravadorRelatoriosArquivos(PASTA_RELATORIOS)


def agora() -> datetime:
    return datetime.now(UTC)


def fonte_de_busca() -> FonteBusca:
    """Busca na search.list, contando cada chamada no consumo do dia (inclusive as que falham)."""
    transporte = TransporteGoogle.com_chave(ler_chave(CAMINHO_CHAVE))
    return FonteBuscaContada(FonteBuscaDataApi(transporte), registro_consumo(), agora)


def fonte_de_candidatos() -> FonteCandidatos:
    return _fonte_data_api()


def fonte_de_titulos() -> FonteDetalhesDeVideos:
    """Títulos pela Data API; a chave só é lida quando alguém pede títulos."""
    return FonteDetalhesSobDemanda(fonte_de_candidatos)


def fonte_de_videos() -> FonteVideos:
    return _fonte_data_api()


def fonte_de_canais() -> FonteCanais:
    return _fonte_data_api()


def _fonte_data_api() -> FonteDataApi:
    return FonteDataApi(TransporteGoogle.com_chave(ler_chave(CAMINHO_CHAVE)))


def repositorio_ajustes() -> RepositorioAjustes:
    return RepositorioAjustesSqlite(CAMINHO_BANCO)


def limite_poucos_dados() -> int:
    """Impressões abaixo das quais o CTR ainda diz pouco (padrão de fábrica ou ajuste do usuário)."""
    return _limite_poucos_dados(repositorio_ajustes())


def estado_da_configuracao() -> EstadoConfiguracao:
    """O que já está pronto em config/segredos/ (sem rede, sem imprimir segredo)."""
    return ler_estado_da_configuracao(PASTA_SEGREDOS, CAMINHO_CHAVE, CAMINHO_TOKEN)


def fazer_login() -> None:
    """Login do canal no navegador (Analytics API); grava o token em config/segredos/."""
    _fazer_login(localizar_cliente(PASTA_SEGREDOS), CAMINHO_TOKEN)
    registrar_login(repositorio_ajustes(), agora())  # só chega aqui se o login deu certo


def status_do_login() -> StatusDoLogin:
    """Estimativa de vencimento do login (7 dias): pelo registro nos ajustes ou pela data do token."""
    return consultar_status_do_login(repositorio_ajustes(), _data_do_token(), agora())


def _data_do_token() -> datetime | None:
    try:
        return datetime.fromtimestamp(CAMINHO_TOKEN.stat().st_mtime).astimezone()
    except OSError:
        return None


def gerenciador_de_jobs() -> GerenciadorJobs:
    """Jobs da Reporting API, com o login do canal (renova o token se preciso)."""
    return relatorios_em_lote()


def relatorios_em_lote() -> RelatoriosEmLote:
    """A Reporting API inteira (jobs e download), com o login do canal."""
    return RelatoriosEmLote.com_credenciais(obter_credenciais(CAMINHO_TOKEN))


def repositorio_alcance() -> RepositorioAlcance:
    return RepositorioAlcanceSqlite(CAMINHO_BANCO)


def fonte_de_analytics() -> FonteAnalytics:
    """A Analytics API inteira (desempenho, retenção e fontes), com o login do canal."""
    return AnalyticsApi.com_credenciais(obter_credenciais(CAMINHO_TOKEN))


def fonte_de_desempenho() -> FonteDesempenho:
    """Analytics API (consulta direta), com o login do canal (renova o token se preciso)."""
    return AnalyticsApi.com_credenciais(obter_credenciais(CAMINHO_TOKEN))


def repositorio_desempenho() -> RepositorioDesempenho:
    return RepositorioDesempenhoSqlite(CAMINHO_BANCO)


def fonte_de_retencao() -> FonteRetencao:
    """Analytics API (consulta direta), com o login do canal (renova o token se preciso)."""
    return AnalyticsApi.com_credenciais(obter_credenciais(CAMINHO_TOKEN))


def repositorio_retencao() -> RepositorioRetencao:
    return RepositorioRetencaoSqlite(CAMINHO_BANCO)


def fonte_de_trafego() -> FonteTrafego:
    """Analytics API (consulta direta), com o login do canal (renova o token se preciso)."""
    return AnalyticsApi.com_credenciais(obter_credenciais(CAMINHO_TOKEN))


def repositorio_trafego() -> RepositorioTrafego:
    return RepositorioTrafegoSqlite(CAMINHO_BANCO)
