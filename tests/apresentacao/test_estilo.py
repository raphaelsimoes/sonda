"""Regra da Fase 2: o estilo mora num lugar só (`apresentacao/estilo.py`).

As telas usam só os nomes de lá; o redesenho depois troca esse módulo, e não cada tela. O estilo
usa só o vocabulário padrão do Quasar/NiceGUI: nada de cor em hexadecimal nem de fonte própria.
"""

import re
from pathlib import Path

import pytest

import sonda.apresentacao.estilo as estilo

PASTA = Path(estilo.__file__).parent
ESTILO = PASTA / "estilo.py"

# Cores nomeadas do Quasar (a paleta padrão e as semânticas).
CORES_DO_QUASAR = (
    "primary|secondary|accent|dark|positive|negative|info|warning|white|black|"
    "red|pink|purple|deep-purple|indigo|blue|light-blue|cyan|teal|green|light-green|lime|yellow|"
    "amber|orange|deep-orange|brown|grey|blue-grey"
)


TIPOGRAFIA_DO_QUASAR = r"h[1-6]|subtitle[12]|body[12]|caption|overline"


def _telas() -> list[Path]:
    """Todo módulo da apresentação que desenha com o NiceGUI, menos o próprio estilo."""
    return [
        arquivo
        for arquivo in sorted(PASTA.glob("*.py"))
        if arquivo != ESTILO and re.search(r"^(from|import) nicegui", arquivo.read_text(encoding="utf-8"), re.M)
    ]


def test_ha_telas_para_vigiar() -> None:
    nomes = {arquivo.name for arquivo in _telas()}

    assert {"app.py", "painel_configuracao.py"} <= nomes


@pytest.mark.parametrize("tela", _telas(), ids=lambda arquivo: arquivo.name)
def test_a_tela_nao_escreve_estilo_no_proprio_codigo(tela: Path) -> None:
    codigo = tela.read_text(encoding="utf-8")
    proibidos = {
        "classe escrita direto: .classes(\"...\")": r"\.classes\(\s*[\"']",
        "propriedade escrita direto: .props(\"...\")": r"\.props\(\s*[\"']",
        "estilo CSS escrito direto: .style(...)": r"\.style\(",
        "cor em hexadecimal": r"#[0-9a-fA-F]{3,8}\b",
        "cor escrita direto: color=...": r"\bcolor\s*=",
        "tamanho escrito direto: size=\"...\"": r"\bsize\s*=\s*[\"']",
        "fonte escrita direto": r"font[-_ ]?(family|size|weight)",
    }

    achados = [descricao for descricao, padrao in proibidos.items() if re.search(padrao, codigo)]

    assert achados == [], f"{tela.name} tem estilo fora de estilo.py: {achados}"


def _constantes_de_texto() -> dict[str, str]:
    return {
        nome: valor
        for nome, valor in vars(estilo).items()
        if nome.isupper() and isinstance(valor, str)
    }


def test_o_estilo_so_usa_cores_padrao_do_quasar() -> None:
    codigo = ESTILO.read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", codigo), "sem cor em hexadecimal"
    assert not re.search(r"rgb|hsl|font[-_ ]?(family|size|weight)", codigo, re.I)

    for nome, valor in _constantes_de_texto().items():
        for cor in re.findall(r"(?:text|bg|color)[-=]([a-z-]+?)(?:-\d+)?(?:\s|$)", valor):
            if re.fullmatch(TIPOGRAFIA_DO_QUASAR, cor):
                continue  # text-h5, text-caption...: tamanho de letra, não cor
            assert re.fullmatch(CORES_DO_QUASAR, cor), f"{nome}: '{cor}' não é cor padrão do Quasar"


def test_o_estilo_so_usa_classes_de_texto_e_espacamento_do_quasar() -> None:
    permitidas = re.compile(
        r"^(text-(h[1-6]|subtitle[12]|body[12]|caption|overline|(%s)(-\d+)?)"
        r"|q-m[tblrxya]-(none|xs|sm|md|lg|xl)|q-p[tblrxya]-(none|xs|sm|md|lg|xl)"
        r"|w-full|w-96|max-w-md|items-center|justify-end|justify-between"
        r"|sonda-[a-z0-9-]+)$" % CORES_DO_QUASAR  # sonda-*: classe própria, definida em assets/sonda.css
    )
    for nome, valor in _constantes_de_texto().items():
        if nome.startswith("PROP_") or nome in {"TAMANHO_DO_SPINNER"}:
            continue
        for classe in valor.split():
            assert permitidas.match(classe), f"{nome}: '{classe}' não é uma classe padrão prevista"


def test_toda_classe_sonda_do_estilo_esta_definida_no_css() -> None:
    css = (PASTA / "assets" / "sonda.css").read_text(encoding="utf-8")
    usadas = {
        classe
        for nome, valor in _constantes_de_texto().items()
        if not nome.startswith("PROP_")
        for classe in valor.split()
        if classe.startswith("sonda-")
    }

    assert usadas, "o estilo deveria ter classes sonda-*"
    for classe in sorted(usadas):
        assert re.search(rf"\.{re.escape(classe)}(?![a-z0-9-])", css), f".{classe} não está definida em sonda.css"


def test_os_nomes_do_estilo_que_as_telas_usam_existem() -> None:
    for nome in (
        "TITULO_DO_APP", "TITULO_DE_SECAO", "SUBTITULO", "TEXTO", "TEXTO_COM_MARGEM", "DISCRETO",
        "ERRO", "ERRO_COM_MARGEM", "SUCESSO_COM_MARGEM", "AVISO", "AVISO_DISCRETO",
        "LARGURA_TOTAL", "CAIXA_DE_TEXTO", "CAMPO_LARGO", "LINHA_CENTRALIZADA", "LINHA_A_DIREITA",
        "PROP_BOTAO_SECUNDARIO", "PROP_BOTAO_DE_ALERTA", "PROP_ICONE_PRONTO", "PROP_ICONE_PENDENTE",
        "PROP_ENVIO_DE_JSON", "PROP_DIALOGO_LARGO", "PROP_BARRA", "TAMANHO_DO_SPINNER", "TAMANHO_DA_JANELA",
        "PROP_MENU_LATERAL", "MARCA", "LOGO", "MARCA_NOME", "GRUPO_DO_MENU", "ITEM_DO_MENU",
        "ITEM_DO_MENU_ATIVO", "ICONE_DO_MENU", "CONTADOR_DO_MENU", "ESPACO_FLEXIVEL", "CONTEUDO",
        "GRADE_DE_CARTOES", "CARTAO", "CARTAO_ROTULO", "CARTAO_VALOR", "CARTAO_APOIO", "NOTA_INFORMATIVA",
        "NOTA_DE_ALERTA", "FILTRO", "TABELA", "PROP_PAINEL_LATERAL", "PAINEL_LATERAL", "PAINEL_TITULO",
        "GRADE_DE_NUMEROS", "NUMERO_ROTULO", "NUMERO_VALOR", "DESTAQUE_DA_QUEDA", "PROP_CELULA_DO_TIPO",
        "PROP_CELULA_DA_RETENCAO", "BARRA_DE_ACAO", "CONTAGEM_DA_SELECAO",
        "PROP_CELULA_DA_RAZAO", "PROP_CELULA_DA_SITUACAO", "PROP_CELULA_DOS_TERMOS", "PROP_CELULA_DO_ENDERECO",
        "CARTAO_DE_SECAO", "TITULO_DO_CARTAO", "LINHA_DE_CAMPOS", "CAMPO_MEDIO", "AREA_DE_ENVIO",
        "CABECALHO", "CABECALHO_TEXTOS", "TITULO_DA_TELA", "APOIO_DA_TELA", "ACOES_DO_CABECALHO",
        "GRADE_DA_RETENCAO", "GRADE_DAS_FONTES", "NOME_DA_FONTE",
        "GRADE_DE_DUAS_COLUNAS", "COLUNA_DA_GRADE", "OPCAO_DO_PACOTE", "PREVIA_DO_PACOTE", "CONTAGEM_DA_PREVIA",
        "CONTAGEM_EM_ALERTA", "FAIXA_DO_LOGIN",
    ):
        assert hasattr(estilo, nome), nome


def test_toda_classe_sonda_dos_modelos_de_celula_esta_definida_no_css() -> None:
    css = (PASTA / "assets" / "sonda.css").read_text(encoding="utf-8")
    modelos = [
        valor for nome, valor in _constantes_de_texto().items() if nome.startswith("PROP_CELULA_")
    ]
    classes = {c for m in modelos for c in re.findall(r"sonda-[a-z0-9]+(?:-[a-z0-9]+)*", m)}

    assert {"sonda-etiqueta", "sonda-barra", "sonda-retencao"} <= classes
    for classe in sorted(classes):
        assert re.search(rf"\.{re.escape(classe)}(?![a-z0-9-])", css), f".{classe} não está em sonda.css"
    # a classe da etiqueta por tipo é montada no modelo: cada código da tela precisa de regra no CSS
    for codigo in ("longo", "short", "novo", "adiado"):
        assert f".sonda-etiqueta-{codigo}" in css


def test_os_conteineres_do_quasar_seguem_o_tema_nos_tres_temas() -> None:
    css = (PASTA / "assets" / "sonda.css").read_text(encoding="utf-8")

    # `body ...` vence o `.q-dark` do Quasar (fundo cinza no modo escuro); sem o prefixo o cinza volta
    for seletor in ("body .q-tab-panels", "body .q-tab-panel", "body .q-card", "body .q-menu", "body .q-table__card"):
        assert re.search(rf"{re.escape(seletor)}[^{{]*{{[^}}]*background[^}}]*}}", css), seletor
    for regra in re.findall(r"body \.q-(?:card|menu)\s*{[^}]*}", css):
        assert "var(--" in regra and not re.search(r"#[0-9a-fA-F]{3,8}\b", regra)


def test_a_nota_tem_variante_informativa_e_de_alerta_com_icone_de_cor_propria() -> None:
    css = (PASTA / "assets" / "sonda.css").read_text(encoding="utf-8")

    assert estilo.NOTA_INFORMATIVA == "sonda-nota"
    assert estilo.NOTA_DE_ALERTA.split() == ["sonda-nota", "sonda-nota-alerta"]
    assert re.search(r"\.sonda-nota \.q-icon\s*{[^}]*var\(--destaque\)", css)
    assert re.search(r"\.sonda-nota-alerta \.q-icon\s*{[^}]*var\(--aviso\)", css)
