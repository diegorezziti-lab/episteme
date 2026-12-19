"""v0.4.0 (etapa 006-B): módulo de Investigação.

Tabelas novas (nada existente é alterado ou apagado):
- investigacao: investigações por projeto (questão, objetivo, problema, hipóteses, conceitos,
  referenciais, observações metodológicas, campos do protocolo, estado, arquivamento, versão);
- estrategia_busca: termos planejados e expressão booleana executável, com escopo documental;
- execucao_busca / resultado_execucao: registro imutável de cada execução e instantâneo das
  páginas encontradas (texto, páginas e estado como estavam);
- classificacao_resultado: classificação do pesquisador por página (pendente, relevante…);
- investigacao_vinculo: rastreabilidade até os registros derivados;
- investigacao_nota: dúvidas, pendências, contrapontos, lacunas, interpretações alternativas.

Revisão: 0006
Anterior: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def _id():
    return sa.Column("id", sa.String(length=36), nullable=False)


def _quando(nome="criado_em"):
    return sa.Column(nome, sa.DateTime(timezone=True), nullable=False)


def _fk(col, alvo, ondelete="CASCADE"):
    return sa.ForeignKeyConstraint([col], [alvo], ondelete=ondelete)


def upgrade() -> None:
    op.create_table(
        "investigacao",
        _id(),
        sa.Column("projeto_id", sa.String(length=36), nullable=False),
        sa.Column("titulo", sa.String(length=300), nullable=False),
        sa.Column("modelo", sa.String(length=20), nullable=False),
        sa.Column("questao", sa.Text(), nullable=True),
        sa.Column("objetivo", sa.Text(), nullable=True),
        sa.Column("problema", sa.Text(), nullable=True),
        sa.Column("hipoteses", sa.Text(), nullable=True),
        sa.Column("conceitos_centrais", sa.JSON(), nullable=False),
        sa.Column("referenciais", sa.JSON(), nullable=False),
        sa.Column("observacoes_metodologicas", sa.Text(), nullable=True),
        sa.Column("protocolo", sa.JSON(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("arquivada", sa.Boolean(), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("origem_investigacao_id", sa.String(length=36), nullable=True),
        _quando(),
        _quando("atualizado_em"),
        _fk("projeto_id", "projeto.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigacao_projeto_id", "investigacao", ["projeto_id"])
    op.create_table(
        "estrategia_busca",
        _id(),
        sa.Column("investigacao_id", sa.String(length=36), nullable=False),
        sa.Column("nome", sa.String(length=200), nullable=False),
        sa.Column("expressao", sa.Text(), nullable=False),
        sa.Column("termos", sa.JSON(), nullable=False),
        sa.Column("escopo", sa.JSON(), nullable=False),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False),
        _quando(),
        _quando("atualizado_em"),
        _fk("investigacao_id", "investigacao.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_estrategia_busca_investigacao_id", "estrategia_busca", ["investigacao_id"])
    op.create_table(
        "execucao_busca",
        _id(),
        sa.Column("investigacao_id", sa.String(length=36), nullable=False),
        sa.Column("estrategia_id", sa.String(length=36), nullable=True),
        sa.Column("estrategia_nome", sa.String(length=200), nullable=False),
        sa.Column("estrategia_versao", sa.Integer(), nullable=False),
        sa.Column("expressao", sa.Text(), nullable=False),
        sa.Column("expressao_fts", sa.Text(), nullable=False),
        sa.Column("mecanismo", sa.String(length=30), nullable=False),
        sa.Column("escopo", sa.JSON(), nullable=False),
        sa.Column("projeto_id", sa.String(length=36), nullable=True),
        sa.Column("total_paginas", sa.Integer(), nullable=False),
        sa.Column("total_documentos", sa.Integer(), nullable=False),
        sa.Column("resultados_guardados", sa.Integer(), nullable=False),
        sa.Column("truncada", sa.Boolean(), nullable=False),
        sa.Column("cobertura", sa.JSON(), nullable=False),
        sa.Column("corpus", sa.JSON(), nullable=False),
        sa.Column("versao_episteme", sa.String(length=20), nullable=False),
        sa.Column("revisao_esquema", sa.String(length=20), nullable=True),
        sa.Column("duracao_ms", sa.Integer(), nullable=False),
        _quando(),
        _fk("investigacao_id", "investigacao.id"),
        _fk("estrategia_id", "estrategia_busca.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execucao_busca_investigacao_id", "execucao_busca", ["investigacao_id"])
    op.create_index("ix_execucao_busca_estrategia_id", "execucao_busca", ["estrategia_id"])
    op.create_table(
        "resultado_execucao",
        _id(),
        sa.Column("execucao_id", sa.String(length=36), nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("documento_id", sa.String(length=36), nullable=False),
        sa.Column("arquivo_sha256", sa.String(length=64), nullable=True),
        sa.Column("titulo", sa.Text(), nullable=True),
        sa.Column("pagina", sa.Integer(), nullable=False),
        sa.Column("pagina_editorial", sa.JSON(), nullable=True),
        sa.Column("origem_texto", sa.String(length=20), nullable=True),
        sa.Column("estado_pagina", sa.String(length=20), nullable=True),
        sa.Column("pontuacao", sa.Float(), nullable=True),
        sa.Column("ocorrencias", sa.Integer(), nullable=True),
        sa.Column("trecho", sa.JSON(), nullable=False),
        sa.Column("contexto", sa.JSON(), nullable=False),
        sa.Column("trecho_sugerido", sa.Text(), nullable=True),
        _fk("execucao_id", "execucao_busca.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resultado_execucao_execucao_id", "resultado_execucao", ["execucao_id"])
    op.create_index("ix_resultado_execucao_documento_id", "resultado_execucao", ["documento_id"])
    op.create_table(
        "classificacao_resultado",
        _id(),
        sa.Column("investigacao_id", sa.String(length=36), nullable=False),
        sa.Column("documento_id", sa.String(length=36), nullable=False),
        sa.Column("pagina", sa.Integer(), nullable=False),
        sa.Column("classe", sa.String(length=20), nullable=False),
        sa.Column("justificativa", sa.Text(), nullable=True),
        sa.Column("nota", sa.Text(), nullable=True),
        sa.Column("resultado_id", sa.String(length=36), nullable=True),
        sa.Column("versao", sa.Integer(), nullable=False),
        _quando("atualizado_em"),
        _fk("investigacao_id", "investigacao.id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("investigacao_id", "documento_id", "pagina"),
    )
    op.create_index("ix_classificacao_resultado_investigacao_id", "classificacao_resultado", ["investigacao_id"])
    op.create_table(
        "investigacao_vinculo",
        _id(),
        sa.Column("investigacao_id", sa.String(length=36), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("registro_id", sa.String(length=36), nullable=False),
        sa.Column("resultado_id", sa.String(length=36), nullable=True),
        sa.Column("execucao_id", sa.String(length=36), nullable=True),
        sa.Column("estrategia_id", sa.String(length=36), nullable=True),
        sa.Column("documento_id", sa.String(length=36), nullable=True),
        sa.Column("pagina", sa.Integer(), nullable=True),
        sa.Column("nota", sa.Text(), nullable=True),
        _quando(),
        _fk("investigacao_id", "investigacao.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigacao_vinculo_investigacao_id", "investigacao_vinculo", ["investigacao_id"])
    op.create_table(
        "investigacao_nota",
        _id(),
        sa.Column("investigacao_id", sa.String(length=36), nullable=False),
        sa.Column("tipo", sa.String(length=30), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("resolvida", sa.Boolean(), nullable=False),
        _quando(),
        _quando("atualizado_em"),
        _fk("investigacao_id", "investigacao.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigacao_nota_investigacao_id", "investigacao_nota", ["investigacao_id"])


def downgrade() -> None:
    for t in ("investigacao_nota", "investigacao_vinculo", "classificacao_resultado", "resultado_execucao",
              "execucao_busca", "estrategia_busca", "investigacao"):
        op.drop_table(t)
