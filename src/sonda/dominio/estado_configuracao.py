"""O que já está pronto na configuração do app. Só fatos: nunca guarda segredo."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EstadoConfiguracao:
    chave: bool
    clientes: int
    login: bool

    @property
    def tudo_pronto(self) -> bool:
        return self.chave and self.clientes == 1 and self.login
