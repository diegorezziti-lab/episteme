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
