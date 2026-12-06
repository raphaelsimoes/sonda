"""Portas: o que os casos de uso precisam do mundo externo.

A infraestrutura implementa estes Protocols; os testes usam versões falsas.
"""

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Protocol

from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.aparicoes import Achado
from sonda.dominio.backup import InfoDoBackup
from sonda.dominio.candidatos import Candidato
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.fontes_de_trafego import TrafegoDoVideo
from sonda.dominio.janelas import Janela
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.palavras import Idioma, Palavra
from sonda.dominio.relatorio import RelatorioOutliers
from sonda.dominio.relatorio_canal import RelatorioCanal
from sonda.dominio.relatorio_lote import RelatorioGerado
from sonda.dominio.retencao import CurvaDeRetencao


class FonteVideos(Protocol):
    def videos_do_canal(self, canal_id: str) -> Sequence[Video]: ...


class FonteDetalhesDeVideos(Protocol):
    """Dados públicos de vídeos pelo ID (título etc.); a Data API cobra 1 unidade por 50 IDs."""

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]: ...


class FonteCanais(Protocol):
    def canal(self, canal_id: str) -> Canal: ...


class FonteBusca(Protocol):
    def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]: ...


class GravadorRelatorios(Protocol):
    def gravar_outliers(self, relatorio: RelatorioOutliers) -> list[Path]: ...


class GravadorRelatorioDoCanal(Protocol):
    def gravar_canal(self, relatorio: RelatorioCanal) -> list[Path]: ...


class GravadorDoPacoteDaIA(Protocol):
    def gravar_pacote_ia(self, texto: str, nome_base: str) -> Path: ...


class RegistroConsumo(Protocol):
    """Quantas buscas já foram gastas em cada dia da cota (horário do Pacífico)."""

    def buscas_do_dia(self, dia: date) -> int: ...

    def somar_buscas(self, dia: date, quantidade: int) -> None: ...


class FonteCandidatos(Protocol):
    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]: ...

    def inscritos_dos_canais(self, canal_ids: Sequence[str]) -> dict[str, int | None]: ...


class RepositorioCandidatos(Protocol):
    def carregar(self) -> list[Candidato]: ...

    def salvar(self, candidatos: list[Candidato]) -> None: ...


class RepositorioLeituraOutliers(Protocol):
    """Guarda só a última leitura de outliers: salvar substitui a anterior."""

    def carregar(self) -> RelatorioOutliers | None: ...

    def salvar(self, leitura: RelatorioOutliers) -> None: ...


class CopiadorDoBanco(Protocol):
    """Backup do banco: só o banco, nunca apaga nem sobrescreve backup."""

    def fazer(self, nome_base: str) -> InfoDoBackup: ...

    def ultimo(self) -> InfoDoBackup | None: ...


class RepositorioPalavras(Protocol):
    def carregar(self) -> list[Palavra]: ...

    def salvar(self, palavras: list[Palavra]) -> None: ...


class RepositorioAjustes(Protocol):
    """Ajustes do usuário em chave e valor (texto); None = nunca ajustado."""

    def ler(self, chave: str) -> str | None: ...

    def gravar(self, chave: str, valor: str) -> None: ...

    def apagar(self, chave: str) -> None: ...


class RepositorioLista(Protocol):
    def carregar(self) -> list[Canal]: ...

    def salvar(self, canais: list[Canal]) -> None: ...


class FonteAlcance(Protocol):
    """Baixa o conteúdo de um relatório de alcance já gerado."""

    def baixar(self, relatorio: RelatorioGerado) -> list[AlcanceDiario]: ...


class RepositorioAlcance(Protocol):
    """Alcance diário já guardado; um dia baixado conta mesmo sem nenhuma linha."""

    def dias_baixados(self) -> set[date]: ...

    def guardar_dia(self, dia: date, linhas: Sequence[AlcanceDiario]) -> None: ...

    def carregar(self) -> list[AlcanceDiario]: ...


class FonteDesempenho(Protocol):
    """Desempenho por vídeo num período (Analytics API, consulta direta)."""

    def desempenho_por_video(self, inicio: date, fim: date) -> list[DesempenhoVideo]: ...


class RepositorioDesempenho(Protocol):
    """Desempenho já baixado, por período; None = período nunca baixado, [] = baixado e vazio."""

    def guardar(self, inicio: date, fim: date, videos: Sequence[DesempenhoVideo]) -> None: ...

    def carregar(self, inicio: date, fim: date) -> list[DesempenhoVideo] | None: ...


class FonteRetencao(Protocol):
    """Curva de retenção de UM vídeo num período (Analytics API, consulta direta)."""

    def retencao_do_video(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao: ...


class RepositorioRetencao(Protocol):
    """Curvas já baixadas, por vídeo e período; None = nunca baixada, curva sem pontos = vazia."""

    def guardar(self, inicio: date, fim: date, curva: CurvaDeRetencao) -> None: ...

    def carregar(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao | None: ...


class FonteTrafego(Protocol):
    """Fontes de tráfego de UM vídeo num período (Analytics API, consulta direta)."""

    def trafego_do_video(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo: ...


class RepositorioTrafego(Protocol):
    """Fontes já baixadas, por vídeo e período; None = nunca baixadas, sem fontes = vazio."""

    def guardar(self, inicio: date, fim: date, trafego: TrafegoDoVideo) -> None: ...

    def carregar(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo | None: ...


class GerenciadorJobs(Protocol):
    """Jobs de relatório em lote (Reporting API)."""

    def tipos_disponiveis(self) -> list[str]: ...

    def jobs_do_tipo(self, tipo: str) -> list[str]: ...

    def criar_job(self, tipo: str, nome: str) -> str: ...

    def relatorios_do_job(self, job_id: str) -> list[RelatorioGerado]: ...


class FonteAnalytics(FonteDesempenho, FonteRetencao, FonteTrafego, Protocol):
    """A Analytics API inteira: desempenho, retenção e fontes de tráfego."""


class RelatoriosDoAlcance(GerenciadorJobs, FonteAlcance, Protocol):
    """A Reporting API inteira: jobs e download dos relatórios de alcance."""


class ConferidorDeChave(Protocol):
    """Confere uma chave da Data API com uma consulta de 1 unidade; levanta erro se não servir."""

    def conferir(self, chave: str) -> None: ...


class GuardaDeSegredos(Protocol):
    """Onde o app grava a chave e o client OAuth (config/segredos/, fora do Git)."""

    def salvar_chave(self, chave: str) -> None: ...

    def quantos_clientes(self) -> int: ...

    def arquivar_clientes(self) -> None: ...

    def guardar_cliente(self, conteudo: str) -> None: ...
