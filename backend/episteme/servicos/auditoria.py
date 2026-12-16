"""Registro de eventos sem conteúdo sensível (apenas tipo, entidade e ID)."""

from sqlalchemy.orm import Session

from episteme.modelos import EventoAuditoria


def registrar(sessao: Session, tipo: str, entidade: str, entidade_id: str | None = None, resumo: str | None = None) -> None:
    sessao.add(EventoAuditoria(tipo=tipo, entidade=entidade, entidade_id=entidade_id, resumo=resumo))
