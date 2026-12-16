"""esquema inicial do incremento A

Revisão: 0001
Anterior: 
Criada em: 2026-12-16 03:09:21.011041
"""
from alembic import op
import sqlalchemy as sa


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('arquivo_original',
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('tamanho', sa.Integer(), nullable=False),
    sa.Column('tipo_mime', sa.String(length=100), nullable=False),
    sa.Column('nome_original', sa.String(length=500), nullable=False),
    sa.Column('caminho_relativo', sa.String(length=500), nullable=False),
    sa.Column('num_paginas', sa.Integer(), nullable=True),
    sa.Column('importado_em', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('sha256')
    )
    op.create_table('evento_auditoria',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('momento', sa.DateTime(timezone=True), nullable=False),
    sa.Column('tipo', sa.String(length=60), nullable=False),
    sa.Column('entidade', sa.String(length=60), nullable=False),
    sa.Column('entidade_id', sa.String(length=64), nullable=True),
    sa.Column('resumo', sa.String(length=300), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('evento_auditoria', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_evento_auditoria_momento'), ['momento'], unique=False)

    op.create_table('projeto',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('titulo', sa.String(length=300), nullable=False),
    sa.Column('tipo', sa.String(length=40), nullable=False),
    sa.Column('descricao', sa.Text(), nullable=True),
    sa.Column('arquivado', sa.Boolean(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('documento',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('arquivo_sha256', sa.String(length=64), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['arquivo_sha256'], ['arquivo_original.sha256'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('arquivo_sha256')
    )
    op.create_table('nota_projeto',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('projeto_id', sa.String(length=36), nullable=False),
    sa.Column('titulo', sa.String(length=300), nullable=False),
    sa.Column('corpo', sa.Text(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['projeto_id'], ['projeto.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('nota_projeto', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_nota_projeto_projeto_id'), ['projeto_id'], unique=False)

    op.create_table('metadado_documento',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('versao', sa.Integer(), nullable=False),
    sa.Column('origem', sa.String(length=20), nullable=False),
    sa.Column('editado_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('titulo', sa.Text(), nullable=True),
    sa.Column('autores', sa.JSON(), nullable=True),
    sa.Column('ano', sa.String(length=20), nullable=True),
    sa.Column('tipo_documento', sa.String(length=40), nullable=True),
    sa.Column('edicao', sa.String(length=50), nullable=True),
    sa.Column('idioma', sa.String(length=30), nullable=True),
    sa.Column('doi', sa.String(length=200), nullable=True),
    sa.Column('isbn', sa.String(length=40), nullable=True),
    sa.Column('periodico', sa.Text(), nullable=True),
    sa.Column('volume', sa.String(length=30), nullable=True),
    sa.Column('numero', sa.String(length=30), nullable=True),
    sa.Column('paginas', sa.String(length=30), nullable=True),
    sa.Column('editora', sa.Text(), nullable=True),
    sa.Column('local_publicacao', sa.Text(), nullable=True),
    sa.Column('url', sa.Text(), nullable=True),
    sa.Column('emissor', sa.Text(), nullable=True),
    sa.Column('numero_norma', sa.String(length=100), nullable=True),
    sa.Column('data_publicacao', sa.String(length=30), nullable=True),
    sa.Column('vigencia', sa.Text(), nullable=True),
    sa.Column('observacoes', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('documento_id', 'versao')
    )
    with op.batch_alter_table('metadado_documento', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_metadado_documento_documento_id'), ['documento_id'], unique=False)

    op.create_table('projeto_documento',
    sa.Column('projeto_id', sa.String(length=36), nullable=False),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('adicionado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['projeto_id'], ['projeto.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('projeto_id', 'documento_id')
    )


def downgrade() -> None:
    op.drop_table('projeto_documento')
    with op.batch_alter_table('metadado_documento', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_metadado_documento_documento_id'))

    op.drop_table('metadado_documento')
    with op.batch_alter_table('nota_projeto', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_nota_projeto_projeto_id'))

    op.drop_table('nota_projeto')
    op.drop_table('documento')
    op.drop_table('projeto')
    with op.batch_alter_table('evento_auditoria', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_evento_auditoria_momento'))

    op.drop_table('evento_auditoria')
    op.drop_table('arquivo_original')
