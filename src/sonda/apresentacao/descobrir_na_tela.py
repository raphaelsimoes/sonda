"""A descoberta de candidatos na janela: opções, plano de cota e resultado. Sem NiceGUI.

É a única parte do app que gasta a cota de BUSCA (`search.list`, 100 por dia). O plano mostra
quanto vai gastar antes, e a janela recusa o que não cabe no saldo de hoje.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.descobrir_candidatos import ResultadoDescoberta
from sonda.aplicacao.planejar_busca import planejar_busca
from sonda.dominio.janelas import janelas_recentes
from sonda.dominio.palavras import Idioma, Palavra

ULTIMOS_MESES_PADRAO = 24  # decidido em 29/11/2026
JANELA_MESES_PADRAO = 3  # trimestre
TEXTO_DE_NUMERO_INVALIDO = "Use números inteiros de 1 em diante nos campos de período, janela e mínimo de termos."
TODOS_OS_IDIOMAS = "Todos"


@dataclass(frozen=True)
class OpcoesDaBusca:
    ultimos_meses: int
    janela_meses: int
    idioma: Idioma | None
    minimo_termos: int


@dataclass(frozen=True)
class PlanoDaTela:
    buscas: int
    texto: str
    bloqueio: str | None
    palavras: int | None = None  # None: plano de erro, sem números para mostrar
    janelas: int = 0
    disponiveis: int = 0

    @property
    def cabe(self) -> bool:
        return self.bloqueio is None

    @property
    def numeros(self) -> list[tuple[str, str]]:
        """Os números do plano, separados, para os cartões da tela (a frase fica como apoio)."""
        if self.palavras is None:
            return []
        return [
            ("Palavras", str(self.palavras)),
            ("Janelas", str(self.janelas)),
            ("Buscas", str(self.buscas)),
            ("Restam hoje", str(self.disponiveis)),
        ]

    @property
    def fracao_do_saldo(self) -> float:
        """Quanto do saldo de hoje o plano gasta, de 0 a 1 (trava em 1 se não cabe ou não há saldo)."""
        if not self.palavras or self.buscas == 0:
            return 0.0
        if self.disponiveis <= 0:
            return 1.0
        return min(1.0, self.buscas / self.disponiveis)


def opcoes_da_tela(
    ultimos_meses: float | None, janela_meses: float | None, idioma: str, minimo_termos: float | None
) -> OpcoesDaBusca | str:
    """As opções dos campos, ou a mensagem em português se algum número não servir."""
    numeros = [_inteiro_positivo(valor) for valor in (ultimos_meses, janela_meses, minimo_termos)]
    if any(numero is None for numero in numeros):
        return TEXTO_DE_NUMERO_INVALIDO
    escolhido = None if idioma == TODOS_OS_IDIOMAS else Idioma(idioma)
    return OpcoesDaBusca(numeros[0], numeros[1], escolhido, numeros[2])  # type: ignore[arg-type]


def montar_plano(
    opcoes: OpcoesDaBusca,
    palavras: Sequence[Palavra],
    disponiveis: int,
    limite_diario: int,
    margem_seguranca: float,
    hoje: date,
) -> PlanoDaTela:
    """Quanto a busca vai gastar e se cabe no saldo; não chama a API."""
    usadas = [p for p in palavras if opcoes.idioma is None or p.idioma is opcoes.idioma]
    janelas = janelas_recentes(hoje, opcoes.ultimos_meses, opcoes.janela_meses)
    plano = planejar_busca(usadas, janelas, disponiveis)
    de, ate = janelas[0].inicio.strftime("%d/%m/%Y"), janelas[-1].fim.strftime("%d/%m/%Y")
    texto = (
        f"Palavras: {len(usadas)} | Janelas: {len(janelas)} (de {de} a {ate}, de {opcoes.janela_meses} em "
        f"{opcoes.janela_meses} meses). Vai gastar {_buscas(plano.buscas)}. Hoje restam {disponiveis} "
        f"(limite {limite_diario}, margem de segurança de {margem_seguranca:.0%})."
    )
    if not usadas:
        bloqueio = "Nenhuma palavra cadastrada para este idioma. Cadastre na aba Palavras-chave."
    elif not plano.cabe:
        bloqueio = (
            f"Não cabe no saldo de hoje: {plano.buscas} buscas e restam {disponiveis}. "
            "Reduza o período, aumente a janela ou use menos palavras."
        )
    else:
        bloqueio = None
    return PlanoDaTela(plano.buscas, texto, bloqueio, len(usadas), len(janelas), disponiveis)


def texto_da_confirmacao(plano: PlanoDaTela) -> str:
    return (
        f"{plano.texto} Isso usa a cota de busca (a que tem só 100 por dia) e mais algumas unidades da cota "
        "geral para conferir inscritos. Os canais achados vão para a aba Candidatos; nada entra na lista "
        "sem você aprovar. Pode levar alguns minutos."
    )


def linhas_do_resultado(resultado: ResultadoDescoberta) -> list[str]:
    linhas = [f"Pronto: {_buscas(resultado.buscas_feitas)} feita{'' if resultado.buscas_feitas == 1 else 's'}."]
    quantos = len(resultado.registrados)
    if quantos:
        novos = "candidato novo ou atualizado" if quantos == 1 else "candidatos novos ou atualizados"
        linhas.append(f"{quantos} {novos}. Decida na aba Candidatos.")
    else:
        linhas.append("Nenhum candidato novo.")
    if resultado.sem_inscritos:
        nomes = ", ".join(canal.nome for canal in resultado.sem_inscritos)
        linhas.append(f"Canais sem inscritos visíveis (ficaram de fora): {nomes}")
    return linhas


def _buscas(quantidade: int) -> str:
    return f"{quantidade} busca" if quantidade == 1 else f"{quantidade} buscas"


def _inteiro_positivo(valor: float | None) -> int | None:
    if valor is None or float(valor) != int(valor) or int(valor) < 1:
        return None
    return int(valor)
