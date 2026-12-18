"""v0.2.1: consolidação da biblioteca científica.

- pagina: texto extraído original, versão da normalização e ajustes (INT-002);
- pagina_editorial: paginação editorial cadastrada pelo pesquisador (INT-001);
- destaque: página editorial do destaque e origem de reutilização (INT-001, UX-012);
- anotacao: origem de reutilização (UX-012);
- colecao: hierarquia (BIB-001/002);
- significado_cor: legenda das cores de destaque (UX-011);
- metadado_documento: versão documental, ISSN, data de disponibilização, outros identificadores.

Nada é apagado. Os documentos já indexados voltam à fila para gravar o texto extraído
original e aplicar a normalização n1; o texto atual continua pesquisável até ser substituído,
página por página. Destaques e anotações não dependem do texto e não são alterados.

Revisão: 0003
Anterior: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("pagina", recreate="never") as b:
        b.add_column(sa.Column("texto_extraido", sa.Text(), nullable=True))
        b.add_column(sa.Column("normalizacao", sa.String(length=20), nullable=True))
        b.add_column(sa.Column("ajustes", sa.JSON(), nullable=True))
    with op.batch_alter_table("colecao", recreate="never") as b:
        b.add_column(sa.Column("pai_id", sa.String(length=36), nullable=True))
    op.create_index("ix_colecao_pai_id", "colecao", ["pai_id"])
    with op.batch_alter_table("destaque", recreate="never") as b:
        b.add_column(sa.Column("pagina_editorial_inicio", sa.String(length=20), nullable=True))
        b.add_column(sa.Column("pagina_editorial_fim", sa.String(length=20), nullable=True))
        b.add_column(sa.Column("origem_destaque_id", sa.String(length=36), nullable=True))
    op.create_index("ix_destaque_origem_destaque_id", "destaque", ["origem_destaque_id"])
    with op.batch_alter_table("anotacao", recreate="never") as b:
        b.add_column(sa.Column("origem_anotacao_id", sa.String(length=36), nullable=True))
    op.create_index("ix_anotacao_origem_anotacao_id", "anotacao", ["origem_anotacao_id"])
    with op.batch_alter_table("metadado_documento", recreate="never") as b:
        b.add_column(sa.Column("versao_documental", sa.String(length=40), nullable=True))
        b.add_column(sa.Column("issn", sa.String(length=40), nullable=True))
        b.add_column(sa.Column("data_disponibilizacao", sa.String(length=30), nullable=True))
        b.add_column(sa.Column("outros_identificadores", sa.Text(), nullable=True))
    op.create_table(
        "pagina_editorial",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("documento_id", sa.String(length=36), nullable=False),
        sa.Column("pagina_fisica", sa.Integer(), nullable=False),
        sa.Column("inicio", sa.String(length=20), nullable=True),
        sa.Column("fim", sa.String(length=20), nullable=True),
        sa.Column("sem_numero", sa.Boolean(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["documento_id"], ["documento.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("documento_id", "pagina_fisica"),
    )
    op.create_index("ix_pagina_editorial_documento_id", "pagina_editorial", ["documento_id"])
    op.create_table(
        "significado_cor",
        sa.Column("cor", sa.String(length=20), nullable=False),
        sa.Column("significado", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("cor"),
    )
    # Reprocessamento do texto (sem apagar o atual): documentos com páginas sem normalização n1.
    op.execute(
        "UPDATE indexacao SET estado = 'pendente', "
        "mensagem = 'Atualização do texto (v0.2.1): o texto atual continua pesquisável durante o processo.' "
        "WHERE estado IN ('concluido', 'processando') "
        "AND documento_id IN (SELECT DISTINCT documento_id FROM pagina WHERE normalizacao IS NULL)"
    )


def downgrade() -> None:
    op.drop_index("ix_pagina_editorial_documento_id", table_name="pagina_editorial")
    op.drop_table("pagina_editorial")
    op.drop_table("significado_cor")
    op.drop_index("ix_anotacao_origem_anotacao_id", table_name="anotacao")
    op.drop_index("ix_destaque_origem_destaque_id", table_name="destaque")
    op.drop_index("ix_colecao_pai_id", table_name="colecao")
    with op.batch_alter_table("metadado_documento") as b:
        for c in ("outros_identificadores", "data_disponibilizacao", "issn", "versao_documental"):
            b.drop_column(c)
    with op.batch_alter_table("anotacao") as b:
        b.drop_column("origem_anotacao_id")
    with op.batch_alter_table("destaque") as b:
        for c in ("origem_destaque_id", "pagina_editorial_fim", "pagina_editorial_inicio"):
            b.drop_column(c)
    with op.batch_alter_table("colecao") as b:
        b.drop_column("pai_id")
    with op.batch_alter_table("pagina") as b:
        for c in ("ajustes", "normalizacao", "texto_extraido"):
            b.drop_column(c)
