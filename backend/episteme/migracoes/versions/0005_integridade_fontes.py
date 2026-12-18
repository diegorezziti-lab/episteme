"""v0.4.0 (etapa 006-A): integridade das citações, fontes reutilizáveis, estados de célula,
papéis de responsabilidade nos metadados e rotação de visualização.

- fonte_documental: resultado e justificativa da conferência humana, estado automático no
  momento da conferência, versão da fonte e origem (quando reaproveitada de outra fonte).
  Fontes já conferidas na v0.3.0 recebem ``conferencia_resultado = 'confere'`` e o estado
  automático atual como estado da conferência (era o que a marcação significava).
- matriz_celula.estado_preenchimento: preenchida | vazia | nao_informado | nao_aplicavel.
  Células existentes: ``preenchida`` se têm valor, ``vazia`` caso contrário.
- metadado_documento.organizadores / editores: responsáveis pela obra, separados dos autores.
- estado_leitura.rotacao / rotacoes: rotação de VISUALIZAÇÃO (o PDF não é alterado).

Só acrescenta colunas; nada é apagado.

Revisão: 0005
Anterior: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("fonte_documental", recreate="never") as b:
        b.add_column(sa.Column("conferencia_resultado", sa.String(length=20), nullable=True))
        b.add_column(sa.Column("conferencia_justificativa", sa.Text(), nullable=True))
        b.add_column(sa.Column("conferencia_verificacao", sa.String(length=30), nullable=True))
        b.add_column(sa.Column("versao", sa.Integer(), nullable=False, server_default="1"))
        b.add_column(sa.Column("origem_fonte_id", sa.String(length=36), nullable=True))
    op.execute(
        "UPDATE fonte_documental SET conferencia_resultado = 'confere', conferencia_verificacao = verificacao "
        "WHERE conferido_em IS NOT NULL"
    )
    with op.batch_alter_table("matriz_celula", recreate="never") as b:
        b.add_column(sa.Column("estado_preenchimento", sa.String(length=20), nullable=False, server_default="preenchida"))
    op.execute("UPDATE matriz_celula SET estado_preenchimento = 'vazia' WHERE valor IS NULL OR valor = 'null' OR valor = '\"\"'")
    with op.batch_alter_table("metadado_documento", recreate="never") as b:
        b.add_column(sa.Column("organizadores", sa.JSON(), nullable=True))
        b.add_column(sa.Column("editores", sa.JSON(), nullable=True))
    with op.batch_alter_table("estado_leitura", recreate="never") as b:
        b.add_column(sa.Column("rotacao", sa.Integer(), nullable=False, server_default="0"))
        b.add_column(sa.Column("rotacoes", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("estado_leitura") as b:
        b.drop_column("rotacoes")
        b.drop_column("rotacao")
    with op.batch_alter_table("metadado_documento") as b:
        b.drop_column("editores")
        b.drop_column("organizadores")
    with op.batch_alter_table("matriz_celula") as b:
        b.drop_column("estado_preenchimento")
    with op.batch_alter_table("fonte_documental") as b:
        for c in ("origem_fonte_id", "versao", "conferencia_verificacao", "conferencia_justificativa", "conferencia_resultado"):
            b.drop_column(c)
