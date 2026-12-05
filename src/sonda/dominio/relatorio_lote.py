"""Um relatório já gerado pelo YouTube para um job em lote (sem o conteúdo)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RelatorioGerado:
    inicio: datetime  # início do período coberto (UTC)
    fim: datetime  # fim do período coberto (UTC)
    pronto_em: datetime  # quando o YouTube terminou de gerar o arquivo
    endereco: str = ""  # de onde baixar o arquivo (vem da API; nunca mostrar ao usuário)
