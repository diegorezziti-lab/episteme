class ErroEpisteme(Exception):
    """Erro de regra de negócio com mensagem apresentável ao usuário."""

    status = 400

    def __init__(self, mensagem: str, status: int | None = None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        if status is not None:
            self.status = status


class NaoEncontrado(ErroEpisteme):
    status = 404


class ConfirmacaoNecessaria(ErroEpisteme):
    status = 409


class IntegridadeBloqueada(ErroEpisteme):
    """Cópia ou exportação definitiva recusada: há citações diretas que não podem ser apresentadas
    como citações acadêmicas válidas. ``pendencias`` lista cada item e o motivo; a exportação em
    modo rascunho continua disponível, com as pendências marcadas."""

    status = 409

    def __init__(self, mensagem: str, pendencias: list[dict]):
        super().__init__(mensagem)
        self.pendencias = pendencias
