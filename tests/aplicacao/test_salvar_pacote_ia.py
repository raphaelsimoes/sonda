from pathlib import Path

import pytest

from sonda.aplicacao.salvar_pacote_ia import salvar_pacote_ia
from sonda.dominio.erros import ErroSonda


class _Gravador:
    def __init__(self, erro: OSError | None = None) -> None:
        self.chamadas: list[tuple[str, str]] = []
        self.erro = erro

    def gravar_pacote_ia(self, texto: str, nome_base: str) -> Path:
        if self.erro:
            raise self.erro
        self.chamadas.append((texto, nome_base))
        return Path("relatorios") / f"{nome_base}.md"


def test_salva_o_texto_com_o_nome_base_e_devolve_o_caminho() -> None:
    gravador = _Gravador()

    caminho = salvar_pacote_ia(gravador, "# Pedido\n", "2026-12-06_1042_pacote_ia")

    assert caminho == Path("relatorios/2026-12-06_1042_pacote_ia.md")
    assert gravador.chamadas == [("# Pedido\n", "2026-12-06_1042_pacote_ia")]


def test_erro_de_gravacao_vira_mensagem_em_portugues_sem_traceback() -> None:
    gravador = _Gravador(PermissionError(13, "Permissão negada"))

    with pytest.raises(ErroSonda) as erro:
        salvar_pacote_ia(gravador, "texto", "nome")

    assert str(erro.value) == "Não consegui salvar o pacote na pasta de relatórios: Permissão negada."


def test_erro_de_gravacao_sem_descricao_ainda_explica() -> None:
    with pytest.raises(ErroSonda) as erro:
        salvar_pacote_ia(_Gravador(OSError()), "texto", "nome")

    assert str(erro.value).startswith("Não consegui salvar o pacote na pasta de relatórios")
