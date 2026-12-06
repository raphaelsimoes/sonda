"""O CSS e as fontes moram dentro do projeto: o app tem de funcionar offline e sem cor escrita à mão."""

import re
from pathlib import Path

import sonda.apresentacao.temas as temas

ASSETS = Path(temas.__file__).parent / "assets"
CSS = ASSETS / "sonda.css"
PREFIXO_DA_URL = "/sonda-assets/"


def test_o_css_existe_e_nao_escreve_cor_nem_busca_nada_na_internet() -> None:
    css = CSS.read_text(encoding="utf-8")

    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css), "cor em hexadecimal fora de temas.py"
    assert not re.search(r"rgba?\(|hsla?\(", css)
    assert not re.search(r"https?://|fonts\.googleapis|@import", css), "o app não pode depender da internet"


def test_toda_url_do_css_aponta_para_um_arquivo_que_existe_na_pasta_de_assets() -> None:
    urls = re.findall(r"url\('([^']+)'\)", CSS.read_text(encoding="utf-8"))

    assert urls, "o CSS deveria carregar as fontes por url()"
    for url in urls:
        assert url.startswith(PREFIXO_DA_URL), url
        assert (ASSETS / url.removeprefix(PREFIXO_DA_URL)).is_file(), f"falta o arquivo {url}"


def test_as_fontes_dos_temas_estao_declaradas_no_css() -> None:
    css = CSS.read_text(encoding="utf-8")

    for familia in ("Inter", "Cormorant Garamond", "Courier Prime"):
        assert f"font-family: '{familia}'" in css


def test_cada_familia_de_fonte_guarda_a_licenca_ofl_ao_lado() -> None:
    licencas = sorted(p.name for p in (ASSETS / "fontes").glob("OFL*.txt"))

    assert len(licencas) >= 3, licencas  # uma por família
