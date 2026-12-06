"""A última leitura de outliers, guardada no SQLite (dados/sonda.db).

Duas tabelas novas: `leitura_outliers` (uma linha: quando foi lida, com quais limiares e quais
canais) e `outliers_lidos` (um vídeo por linha, na ordem em que a tela os mostra). Cada leitura
nova apaga a anterior; as outras tabelas do banco não são tocadas.
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from sonda.dominio.modelos import Canal, Outlier, Video
from sonda.dominio.outliers import Limiares
from sonda.dominio.relatorio import RelatorioOutliers
from sonda.dominio.tipo_video import TipoVideo
from sonda.infraestrutura.banco import transacao

_CRIAR_LEITURA = """
CREATE TABLE IF NOT EXISTS leitura_outliers (
    id                   INTEGER PRIMARY KEY CHECK (id = 1),
    lida_em              TEXT NOT NULL,
    razao_minima         REAL NOT NULL,
    idade_minima_dias    INTEGER NOT NULL,
    videos_minimos_canal INTEGER NOT NULL,
    vizinhos             INTEGER NOT NULL,
    canais               TEXT NOT NULL
)
"""
_CRIAR_OUTLIERS = """
CREATE TABLE IF NOT EXISTS outliers_lidos (
    posicao         INTEGER PRIMARY KEY,
    razao           REAL NOT NULL,
    video_id        TEXT NOT NULL,
    canal_id        TEXT NOT NULL,
    canal_nome      TEXT NOT NULL,
    titulo          TEXT NOT NULL,
    views           INTEGER NOT NULL,
    publicado_em    TEXT NOT NULL,
    tipo            TEXT NOT NULL,
    duracao_segundos REAL
)
"""


class RepositorioLeituraOutliersSqlite:
    """Implementa a porta RepositorioLeituraOutliers."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho

    def carregar(self) -> RelatorioOutliers | None:
        with self._transacao() as conexao:
            cabecalho = conexao.execute(
                "SELECT lida_em, razao_minima, idade_minima_dias, videos_minimos_canal, vizinhos, canais "
                "FROM leitura_outliers"
            ).fetchone()
            if cabecalho is None:
                return None
            linhas = conexao.execute(
                "SELECT razao, video_id, canal_id, canal_nome, titulo, views, publicado_em, tipo, "
                "duracao_segundos FROM outliers_lidos ORDER BY posicao"
            ).fetchall()
        lida_em, *limiares, canais = cabecalho
        return RelatorioOutliers(
            datetime.fromisoformat(lida_em),
            Limiares(*limiares),
            [Canal(id_, nome) for id_, nome in json.loads(canais)],
            [_outlier(linha) for linha in linhas],
        )

    def salvar(self, leitura: RelatorioOutliers) -> None:
        limiares = leitura.limiares
        with self._transacao() as conexao:
            conexao.execute("DELETE FROM leitura_outliers")
            conexao.execute("DELETE FROM outliers_lidos")
            conexao.execute(
                "INSERT INTO leitura_outliers VALUES (1, ?, ?, ?, ?, ?, ?)",
                (
                    leitura.gerado_em.isoformat(), limiares.razao_minima, limiares.idade_minima_dias,
                    limiares.videos_minimos_canal, limiares.vizinhos,
                    json.dumps([[c.id, c.nome] for c in leitura.canais]),
                ),
            )
            conexao.executemany(
                "INSERT INTO outliers_lidos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [_linha(posicao, o) for posicao, o in enumerate(leitura.outliers)],
            )

    @contextmanager
    def _transacao(self) -> Iterator[sqlite3.Connection]:
        with transacao(self._caminho, _CRIAR_LEITURA) as conexao:
            conexao.execute(_CRIAR_OUTLIERS)
            yield conexao


def _linha(posicao: int, outlier: Outlier) -> tuple:
    video = outlier.video
    duracao = video.duracao.total_seconds() if video.duracao is not None else None
    return (
        posicao, outlier.razao, video.id, video.canal_id, video.canal_nome, video.titulo,
        video.views, video.publicado_em.isoformat(), video.tipo.value, duracao,
    )


def _outlier(linha: tuple) -> Outlier:
    razao, video_id, canal_id, canal_nome, titulo, views, publicado_em, tipo, duracao = linha
    video = Video(
        video_id, canal_id, views, datetime.fromisoformat(publicado_em), TipoVideo(tipo), titulo, canal_nome,
        None if duracao is None else timedelta(seconds=duracao),
    )
    return Outlier(video, razao)
