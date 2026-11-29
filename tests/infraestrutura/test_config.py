from pathlib import Path

import pytest

from sonda.dominio.outliers import Limiares
from sonda.infraestrutura.config import CotaConfig, ErroDeConfiguracao, carregar_configuracao

CONFIG_DO_PROJETO = Path(__file__).parents[2] / "config" / "sonda.toml"

TOML_VALIDO = """
[outliers]
razao_minima = 3
idade_minima_dias = 14
videos_minimos_canal = 10
vizinhos = 20

[cota]
limite_buscas_dia = 100
margem_seguranca = 0.10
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


def test_le_os_limites_de_cota(tmp_path: Path) -> None:
    config = carregar_configuracao(_escrever(tmp_path, TOML_VALIDO))
    assert config.cota == CotaConfig(limite_buscas_dia=100, margem_seguranca=0.10)


def test_sem_limite_de_buscas_diz_qual_e(tmp_path: Path) -> None:
    sem_limite = TOML_VALIDO.replace("limite_buscas_dia = 100\n", "")
    with pytest.raises(ErroDeConfiguracao, match=r"cota\.limite_buscas_dia"):
        carregar_configuracao(_escrever(tmp_path, sem_limite))


@pytest.mark.parametrize("margem", ["-0.1", "1.0", "1.5"])
def test_margem_de_seguranca_precisa_ficar_entre_zero_e_um(tmp_path: Path, margem: str) -> None:
    fora = TOML_VALIDO.replace("margem_seguranca = 0.10", f"margem_seguranca = {margem}")
    with pytest.raises(ErroDeConfiguracao, match=r"cota\.margem_seguranca"):
        carregar_configuracao(_escrever(tmp_path, fora))


@pytest.mark.parametrize("limite", ["0", "-5"])
def test_limite_de_buscas_precisa_ser_positivo(tmp_path: Path, limite: str) -> None:
    ruim = TOML_VALIDO.replace("limite_buscas_dia = 100", f"limite_buscas_dia = {limite}")
    with pytest.raises(ErroDeConfiguracao, match=r"cota\.limite_buscas_dia"):
        carregar_configuracao(_escrever(tmp_path, ruim))


def test_o_sonda_toml_do_projeto_tem_o_limite_de_buscas_conferido_no_console() -> None:
    assert carregar_configuracao(CONFIG_DO_PROJETO).cota.limite_buscas_dia == 100
