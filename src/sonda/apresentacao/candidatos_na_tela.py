"""Candidatos da descoberta na janela: linhas da tabela e decisões. Sem NiceGUI, testável sem janela.

Mesma regra da CLI (`candidatos aprovar|rejeitar|adiar`): cada canal é decidido por conta própria e
um desconhecido não impede os outros. Decidir nunca chama a API (não gasta cota).
"""

from dataclasses import dataclass, field

from sonda.aplicacao.gerenciar_candidatos import (
    CandidatoDesconhecido,
    ResultadoDecisao,
    candidatos_para_decidir,
    decidir,
)
from sonda.aplicacao.portas import RepositorioCandidatos, RepositorioLista
from sonda.dominio.candidatos import Decisao

ROTULO_DE_CADA_DECISAO = {
    Decisao.APROVADO: "Aprovado",
    Decisao.REJEITADO: "Rejeitado",
    Decisao.ADIADO: "Adiado",
}
EFEITO_DE_CADA_DECISAO = {
    Decisao.APROVADO: "o canal entra na lista de acompanhamento",
    Decisao.REJEITADO: "descarta o canal para sempre; ele nunca mais volta como candidato",
    Decisao.ADIADO: "deixa para decidir depois; o canal continua na fila",
}
TEXTO_DE_FILA_VAZIA = "Nenhum candidato a decidir. A descoberta por palavras-chave é que enche esta fila."


@dataclass(frozen=True)
class LinhaDeCandidato:
    canal_id: str
    razao: str
    canal: str
    video: str
    endereco: str
    termos: str
    situacao: str  # "Novo" ou "Adiado"
    termos_lista: list[str] = field(default_factory=list)  # um a um, para as etiquetas
    situacao_codigo: str = "novo"  # novo | adiado


@dataclass(frozen=True)
class ResultadoDasDecisoes:
    linhas: list[str] = field(default_factory=list)
    desconhecidos: list[str] = field(default_factory=list)


def texto_da_selecao(quantos: int) -> str:
    if quantos == 0:
        return "Nenhum selecionado"
    return f"{quantos} selecionado" if quantos == 1 else f"{quantos} selecionados"


def linhas_de_candidatos(repositorio: RepositorioCandidatos) -> list[LinhaDeCandidato]:
    return [
        LinhaDeCandidato(
            canal_id=c.canal.id,
            razao=f"{c.razao:.1f}".replace(".", ",") + "x",
            canal=c.canal.nome,
            video=c.video_titulo,
            endereco=f"https://youtu.be/{c.video_id}",
            termos=", ".join(c.termos),
            situacao="Adiado" if c.decisao is Decisao.ADIADO else "Novo",
            termos_lista=list(c.termos),
            situacao_codigo="adiado" if c.decisao is Decisao.ADIADO else "novo",
        )
        for c in candidatos_para_decidir(repositorio)
    ]


def decidir_varios(
    ids: list[str], decisao: Decisao, repositorio: RepositorioCandidatos, lista: RepositorioLista
) -> ResultadoDasDecisoes:
    linhas: list[str] = []
    desconhecidos: list[str] = []
    for canal_id in dict.fromkeys(ids):
        try:
            resultado = decidir(repositorio, lista, canal_id, decisao)
        except CandidatoDesconhecido:
            desconhecidos.append(canal_id)
            continue
        canal = resultado.candidato.canal
        linhas.append(f"{ROTULO_DE_CADA_DECISAO[decisao]}: {canal.nome} ({canal.id}): {_efeito(decisao, resultado)}")
    return ResultadoDasDecisoes(linhas, desconhecidos)


def _efeito(decisao: Decisao, resultado: ResultadoDecisao) -> str:
    if decisao is Decisao.APROVADO:
        return "entrou na lista de acompanhamento" if resultado.entrou_na_lista else "já estava na lista de acompanhamento"
    if decisao is Decisao.REJEITADO:
        efeito = "descartado para sempre: não volta como candidato"
    else:
        efeito = "fica para decidir depois: continua na fila de candidatos"
    return f"{efeito}; saiu da lista de acompanhamento" if resultado.saiu_da_lista else efeito
