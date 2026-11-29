from pathlib import Path

import pytest

from sonda.dominio.outliers import Limiares
from sonda.infraestrutura.config import ErroDeConfiguracao, carregar_configuracao

CONFIG_DO_PROJETO = Path(__file__).parents[2] / "config" / "sonda.toml"

TOML_VALIDO = """
[descoberta]
palavras_pt = ["lovecraft", "horror cósmico"]
palavras_en = ["cosmic horror"]

[outliers]
razao_minima = 3
idade_minima_dias = 14
videos_minimos_canal = 10
vizinhos = 20
"""


def _escrever(pasta: Path, conteudo: str) -> Path:
    caminho = pasta / "sonda.toml"
    caminho.write_text(conteudo, encoding="utf-8")
    return caminho


def test_le_os_limiares(tmp_path: Path) -> None:
    config = carregar_configuracao(_escrever(tmp_path, TOML_VALIDO))
    assert config.limiares == Limiares(
        razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10, vizinhos=20
    )


def test_le_as_palavras_chave_por_idioma(tmp_path: Path) -> None:
    config = carregar_configuracao(_escrever(tmp_path, TOML_VALIDO))
    assert config.palavras_pt == ["lovecraft", "horror cósmico"]
    assert config.palavras_en == ["cosmic horror"]


def test_arquivo_inexistente_explica_o_caminho(tmp_path: Path) -> None:
    caminho = tmp_path / "nao_existe.toml"
    with pytest.raises(ErroDeConfiguracao, match="nao_existe.toml"):
        carregar_configuracao(caminho)


def test_toml_mal_escrito_vira_erro_de_configuracao(tmp_path: Path) -> None:
    with pytest.raises(ErroDeConfiguracao, match="TOML"):
        carregar_configuracao(_escrever(tmp_path, "[outliers\nrazao_minima = 3"))


def test_chave_faltando_diz_qual_e(tmp_path: Path) -> None:
    sem_razao = TOML_VALIDO.replace("razao_minima = 3\n", "")
    with pytest.raises(ErroDeConfiguracao, match=r"outliers\.razao_minima"):
        carregar_configuracao(_escrever(tmp_path, sem_razao))


def test_valor_com_tipo_errado_diz_qual_e(tmp_path: Path) -> None:
    texto_no_lugar_de_numero = TOML_VALIDO.replace("idade_minima_dias = 14", 'idade_minima_dias = "14"')
    with pytest.raises(ErroDeConfiguracao, match=r"outliers\.idade_minima_dias"):
        carregar_configuracao(_escrever(tmp_path, texto_no_lugar_de_numero))


def test_o_sonda_toml_do_projeto_e_valido() -> None:
    config = carregar_configuracao(CONFIG_DO_PROJETO)
    assert config.limiares.razao_minima > 0


def test_booleano_nao_passa_como_numero(tmp_path: Path) -> None:
    booleano = TOML_VALIDO.replace("videos_minimos_canal = 10", "videos_minimos_canal = true")
    with pytest.raises(ErroDeConfiguracao, match=r"outliers\.videos_minimos_canal"):
        carregar_configuracao(_escrever(tmp_path, booleano))
