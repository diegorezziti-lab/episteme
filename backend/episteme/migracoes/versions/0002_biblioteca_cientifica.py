"""Incremento B: biblioteca científica (texto por página, FTS5, sugestões de metadados,
coleções, etiquetas, destaques, anotações, estado de leitura, nome curto do projeto).

Não altera nem remove dados da revisão 0001.

Revisão: 0002
Anterior: 0001
Criada em: 2026-12-16 22:25:49.305026
"""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('colecao',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('nome', sa.String(length=120), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('nome')
    )
    op.create_table('etiqueta',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('nome', sa.String(length=60), nullable=False),
    sa.Column('cor', sa.String(length=20), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('nome')
    )
    op.create_table('colecao_documento',
    sa.Column('colecao_id', sa.String(length=36), nullable=False),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.ForeignKeyConstraint(['colecao_id'], ['colecao.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('colecao_id', 'documento_id')
    )
    op.create_table('destaque',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('projeto_id', sa.String(length=36), nullable=True),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('arquivo_sha256', sa.String(length=64), nullable=False),
    sa.Column('pagina', sa.Integer(), nullable=False),
    sa.Column('cor', sa.String(length=20), nullable=False),
    sa.Column('trecho', sa.Text(), nullable=False),
    sa.Column('retangulos', sa.JSON(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['projeto_id'], ['projeto.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('destaque', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_destaque_documento_id'), ['documento_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_destaque_projeto_id'), ['projeto_id'], unique=False)

    op.create_table('estado_leitura',
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('pagina', sa.Integer(), nullable=False),
    sa.Column('zoom', sa.String(length=20), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('documento_id')
    )
    op.create_table('etiqueta_documento',
    sa.Column('etiqueta_id', sa.String(length=36), nullable=False),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['etiqueta_id'], ['etiqueta.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('etiqueta_id', 'documento_id')
    )
    op.create_table('indexacao',
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('arquivo_sha256', sa.String(length=64), nullable=False),
    sa.Column('estado', sa.String(length=20), nullable=False),
    sa.Column('total_paginas', sa.Integer(), nullable=True),
    sa.Column('paginas_processadas', sa.Integer(), nullable=False),
    sa.Column('paginas_sem_texto', sa.Integer(), nullable=False),
    sa.Column('paginas_problema', sa.Integer(), nullable=False),
    sa.Column('mensagem', sa.String(length=300), nullable=True),
    sa.Column('extrator', sa.String(length=60), nullable=True),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('documento_id')
    )
    op.create_table('metadado_sugerido',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('campo', sa.String(length=40), nullable=False),
    sa.Column('valor', sa.Text(), nullable=False),
    sa.Column('origem', sa.String(length=40), nullable=False),
    sa.Column('detalhe', sa.String(length=300), nullable=True),
    sa.Column('estado', sa.String(length=20), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('decidido_em', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('metadado_sugerido', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_metadado_sugerido_documento_id'), ['documento_id'], unique=False)

    op.create_table('pagina',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('arquivo_sha256', sa.String(length=64), nullable=False),
    sa.Column('numero', sa.Integer(), nullable=False),
    sa.Column('rotulo', sa.String(length=40), nullable=True),
    sa.Column('texto', sa.Text(), nullable=False),
    sa.Column('origem', sa.String(length=20), nullable=False),
    sa.Column('estado', sa.String(length=20), nullable=False),
    sa.Column('num_caracteres', sa.Integer(), nullable=False),
    sa.Column('extrator', sa.String(length=60), nullable=False),
    sa.Column('extraido_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('documento_id', 'numero')
    )
    with op.batch_alter_table('pagina', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_pagina_documento_id'), ['documento_id'], unique=False)

    op.create_table('anotacao',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('projeto_id', sa.String(length=36), nullable=True),
    sa.Column('documento_id', sa.String(length=36), nullable=False),
    sa.Column('destaque_id', sa.String(length=36), nullable=True),
    sa.Column('pagina', sa.Integer(), nullable=True),
    sa.Column('texto', sa.Text(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['destaque_id'], ['destaque.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['documento_id'], ['documento.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['projeto_id'], ['projeto.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('anotacao', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_anotacao_documento_id'), ['documento_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_anotacao_projeto_id'), ['projeto_id'], unique=False)

    with op.batch_alter_table('projeto', schema=None) as batch_op:
        batch_op.add_column(sa.Column('nome_curto', sa.String(length=40), nullable=True))


    # Índice de texto completo (FTS5) sobre o texto extraído das páginas.
    # unicode61 + remove_diacritics 2: ignora maiúsculas/minúsculas e acentos.
    op.execute(
        "CREATE VIRTUAL TABLE pagina_fts USING fts5("
        "texto, content='pagina', content_rowid='id', "
        "tokenize='unicode61 remove_diacritics 2')"
    )
    op.execute(
        "CREATE TRIGGER pagina_ai AFTER INSERT ON pagina BEGIN "
        "INSERT INTO pagina_fts(rowid, texto) VALUES (new.id, new.texto); END"
    )
    op.execute(
        "CREATE TRIGGER pagina_ad AFTER DELETE ON pagina BEGIN "
        "INSERT INTO pagina_fts(pagina_fts, rowid, texto) VALUES ('delete', old.id, old.texto); END"
    )
    op.execute(
        "CREATE TRIGGER pagina_au AFTER UPDATE ON pagina BEGIN "
        "INSERT INTO pagina_fts(pagina_fts, rowid, texto) VALUES ('delete', old.id, old.texto); "
        "INSERT INTO pagina_fts(rowid, texto) VALUES (new.id, new.texto); END"
    )
    # Documentos já importados entram na fila de indexação (indexação posterior).
    op.execute(
        "INSERT INTO indexacao (documento_id, arquivo_sha256, estado, paginas_processadas, "
        "paginas_sem_texto, paginas_problema, atualizado_em) "
        "SELECT id, arquivo_sha256, 'pendente', 0, 0, 0, CURRENT_TIMESTAMP FROM documento "
        "WHERE arquivo_sha256 IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS pagina_au")
    op.execute("DROP TRIGGER IF EXISTS pagina_ad")
    op.execute("DROP TRIGGER IF EXISTS pagina_ai")
    op.execute("DROP TABLE IF EXISTS pagina_fts")
    with op.batch_alter_table('projeto', schema=None) as batch_op:
        batch_op.drop_column('nome_curto')

    with op.batch_alter_table('anotacao', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_anotacao_projeto_id'))
        batch_op.drop_index(batch_op.f('ix_anotacao_documento_id'))

    op.drop_table('anotacao')
    with op.batch_alter_table('pagina', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_pagina_documento_id'))

    op.drop_table('pagina')
    with op.batch_alter_table('metadado_sugerido', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_metadado_sugerido_documento_id'))

    op.drop_table('metadado_sugerido')
    op.drop_table('indexacao')
    op.drop_table('etiqueta_documento')
    op.drop_table('estado_leitura')
    with op.batch_alter_table('destaque', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_destaque_projeto_id'))
        batch_op.drop_index(batch_op.f('ix_destaque_documento_id'))

    op.drop_table('destaque')
    op.drop_table('colecao_documento')
    op.drop_table('etiqueta')
    op.drop_table('colecao')
