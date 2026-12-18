"""v0.3.0: OCR local, fila persistente, fichamentos e matriz de evidências.

- pagina.variantes: formas alternativas de hífen sem evidência, indexadas só para recuperação (INT-006).
  O índice FTS passa a cobrir (texto, variantes) e é reconstruído a partir da tabela ``pagina``
  (nada é reextraído do PDF). As variantes das páginas existentes são calculadas depois, em
  segundo plano, a partir do texto extraído original já gravado (NULL = ainda não calculadas).
- metadado_documento.numero_paginas: total de páginas de livro, separado do intervalo ``paginas`` (BIB-016).
- preferencia, pagina_ocr, tarefa, marcador_documento.
- fonte_documental, modelo_registro, fichamento, fichamento_trecho, registro_versao.
- matriz, matriz_linha, matriz_celula, celula_fonte, conceito, definicao_conceito,
  relacao_definicao, argumento, argumento_evidencia, argumento_nota.

Nada existente é apagado nem alterado além do índice de busca (derivado e reconstruível).

Revisão: 0004
Anterior: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _id():
    return sa.Column("id", sa.String(length=36), nullable=False)


def _quando(nome="criado_em"):
    return sa.Column(nome, sa.DateTime(timezone=True), nullable=False)


def _fk(col, alvo, ondelete="CASCADE"):
    return sa.ForeignKeyConstraint([col], [alvo], ondelete=ondelete)


def upgrade() -> None:
    with op.batch_alter_table("pagina", recreate="never") as b:
        b.add_column(sa.Column("variantes", sa.Text(), nullable=True))
    with op.batch_alter_table("metadado_documento", recreate="never") as b:
        b.add_column(sa.Column("numero_paginas", sa.String(length=20), nullable=True))

    # Índice de busca: (texto, variantes). Reconstruído a partir de ``pagina``.
    op.execute("DROP TRIGGER IF EXISTS pagina_au")
    op.execute("DROP TRIGGER IF EXISTS pagina_ad")
    op.execute("DROP TRIGGER IF EXISTS pagina_ai")
    op.execute("DROP TABLE IF EXISTS pagina_fts")
    op.execute(
        "CREATE VIRTUAL TABLE pagina_fts USING fts5("
        "texto, variantes, content='pagina', content_rowid='id', "
        "tokenize='unicode61 remove_diacritics 2')"
    )
    op.execute(
        "CREATE TRIGGER pagina_ai AFTER INSERT ON pagina BEGIN "
        "INSERT INTO pagina_fts(rowid, texto, variantes) VALUES (new.id, new.texto, new.variantes); END"
    )
    op.execute(
        "CREATE TRIGGER pagina_ad AFTER DELETE ON pagina BEGIN "
        "INSERT INTO pagina_fts(pagina_fts, rowid, texto, variantes) VALUES ('delete', old.id, old.texto, old.variantes); END"
    )
    op.execute(
        "CREATE TRIGGER pagina_au AFTER UPDATE OF texto, variantes ON pagina BEGIN "
        "INSERT INTO pagina_fts(pagina_fts, rowid, texto, variantes) VALUES ('delete', old.id, old.texto, old.variantes); "
        "INSERT INTO pagina_fts(rowid, texto, variantes) VALUES (new.id, new.texto, new.variantes); END"
    )
    op.execute("INSERT INTO pagina_fts(pagina_fts) VALUES ('rebuild')")

    op.create_table(
        "preferencia",
        sa.Column("chave", sa.String(length=60), nullable=False),
        sa.Column("valor", sa.JSON(), nullable=True),
        _quando("atualizado_em"),
        sa.PrimaryKeyConstraint("chave"),
    )
    op.create_table(
        "pagina_ocr",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("documento_id", sa.String(length=36), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("arquivo_sha256", sa.String(length=64), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("confianca_media", sa.Float(), nullable=True),
        sa.Column("palavras", sa.Integer(), nullable=False),
        sa.Column("ferramenta", sa.String(length=40), nullable=False),
        sa.Column("versao_ferramenta", sa.String(length=60), nullable=True),
        sa.Column("idioma", sa.String(length=40), nullable=False),
        sa.Column("parametros", sa.JSON(), nullable=True),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("mensagem", sa.String(length=300), nullable=True),
        _quando("processado_em"),
        _fk("documento_id", "documento.id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("documento_id", "numero"),
    )
    op.create_index("ix_pagina_ocr_documento_id", "pagina_ocr", ["documento_id"])
    op.create_table(
        "tarefa",
        _id(),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("documento_id", sa.String(length=36), nullable=False),
        sa.Column("parametros", sa.JSON(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("processadas", sa.Integer(), nullable=False),
        sa.Column("falhas", sa.Integer(), nullable=False),
        sa.Column("mensagem", sa.String(length=300), nullable=True),
        _quando(),
        _quando("atualizado_em"),
        _fk("documento_id", "documento.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tarefa_documento_id", "tarefa", ["documento_id"])
    op.create_index("ix_tarefa_estado", "tarefa", ["estado"])
    op.create_table(
        "marcador_documento",
        _id(),
        sa.Column("documento_id", sa.String(length=36), nullable=False),
        sa.Column("chave", sa.String(length=120), nullable=True),
        sa.Column("titulo", sa.String(length=300), nullable=False),
        sa.Column("pagina", sa.Integer(), nullable=True),
        sa.Column("oculto", sa.Boolean(), nullable=False),
        sa.Column("manual", sa.Boolean(), nullable=False),
        _quando(),
        _fk("documento_id", "documento.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_marcador_documento_documento_id", "marcador_documento", ["documento_id"])
    op.create_table(
        "fonte_documental",
        _id(),
        sa.Column("documento_id", sa.String(length=36), nullable=True),
        sa.Column("arquivo_sha256", sa.String(length=64), nullable=True),
        sa.Column("pagina", sa.Integer(), nullable=True),
        sa.Column("pagina_editorial", sa.String(length=40), nullable=True),
        sa.Column("pagina_editorial_origem", sa.String(length=30), nullable=False),
        sa.Column("trecho", sa.Text(), nullable=False),
        sa.Column("origem_texto", sa.String(length=20), nullable=False),
        sa.Column("destaque_id", sa.String(length=36), nullable=True),
        sa.Column("verificacao", sa.String(length=30), nullable=False),
        sa.Column("verificacao_detalhe", sa.Text(), nullable=True),
        sa.Column("verificado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("conferido_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("conferencia_nota", sa.Text(), nullable=True),
        _quando(),
        _fk("documento_id", "documento.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fonte_documental_documento_id", "fonte_documental", ["documento_id"])
    op.create_index("ix_fonte_documental_destaque_id", "fonte_documental", ["destaque_id"])
    op.create_table(
        "modelo_registro",
        _id(),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("chave", sa.String(length=40), nullable=True),
        sa.Column("nome", sa.String(length=200), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("definicao", sa.JSON(), nullable=False),
        sa.Column("sistema", sa.Boolean(), nullable=False),
        _quando(),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "fichamento",
        _id(),
        sa.Column("projeto_id", sa.String(length=36), nullable=True),
        sa.Column("documento_id", sa.String(length=36), nullable=True),
        sa.Column("modalidade", sa.String(length=30), nullable=False),
        sa.Column("modelo_id", sa.String(length=36), nullable=True),
        sa.Column("titulo", sa.String(length=300), nullable=False),
        sa.Column("campos", sa.JSON(), nullable=False),
        sa.Column("temas", sa.JSON(), nullable=False),
        sa.Column("estado_revisao", sa.String(length=20), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("origem_fichamento_id", sa.String(length=36), nullable=True),
        _quando(),
        _quando("atualizado_em"),
        _fk("projeto_id", "projeto.id"),
        _fk("documento_id", "documento.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fichamento_projeto_id", "fichamento", ["projeto_id"])
    op.create_index("ix_fichamento_documento_id", "fichamento", ["documento_id"])
    op.create_index("ix_fichamento_origem_fichamento_id", "fichamento", ["origem_fichamento_id"])
    op.create_table(
        "fichamento_trecho",
        _id(),
        sa.Column("fichamento_id", sa.String(length=36), nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=30), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("fonte_id", sa.String(length=36), nullable=True),
        _quando(),
        _fk("fichamento_id", "fichamento.id"),
        _fk("fonte_id", "fonte_documental.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fichamento_trecho_fichamento_id", "fichamento_trecho", ["fichamento_id"])
    op.create_table(
        "registro_versao",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entidade", sa.String(length=30), nullable=False),
        sa.Column("entidade_id", sa.String(length=36), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("dados", sa.JSON(), nullable=False),
        sa.Column("motivo", sa.String(length=200), nullable=True),
        _quando(),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_registro_versao_entidade_id", "registro_versao", ["entidade_id"])
    op.create_table(
        "matriz",
        _id(),
        sa.Column("projeto_id", sa.String(length=36), nullable=False),
        sa.Column("titulo", sa.String(length=300), nullable=False),
        sa.Column("modelo", sa.String(length=60), nullable=True),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("colunas", sa.JSON(), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("origem_matriz_id", sa.String(length=36), nullable=True),
        _quando(),
        _quando("atualizado_em"),
        _fk("projeto_id", "projeto.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_matriz_projeto_id", "matriz", ["projeto_id"])
    op.create_index("ix_matriz_origem_matriz_id", "matriz", ["origem_matriz_id"])
    op.create_table(
        "matriz_linha",
        _id(),
        sa.Column("matriz_id", sa.String(length=36), nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("documento_id", sa.String(length=36), nullable=True),
        sa.Column("fichamento_id", sa.String(length=36), nullable=True),
        _quando(),
        _fk("matriz_id", "matriz.id"),
        _fk("documento_id", "documento.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_matriz_linha_matriz_id", "matriz_linha", ["matriz_id"])
    op.create_index("ix_matriz_linha_fichamento_id", "matriz_linha", ["fichamento_id"])
    op.create_table(
        "matriz_celula",
        _id(),
        sa.Column("linha_id", sa.String(length=36), nullable=False),
        sa.Column("coluna_id", sa.String(length=40), nullable=False),
        sa.Column("valor", sa.JSON(), nullable=True),
        sa.Column("natureza", sa.String(length=20), nullable=False),
        sa.Column("observacao", sa.Text(), nullable=True),
        sa.Column("versao", sa.Integer(), nullable=False),
        _quando("atualizado_em"),
        _fk("linha_id", "matriz_linha.id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("linha_id", "coluna_id"),
    )
    op.create_index("ix_matriz_celula_linha_id", "matriz_celula", ["linha_id"])
    op.create_table(
        "celula_fonte",
        sa.Column("celula_id", sa.String(length=36), nullable=False),
        sa.Column("fonte_id", sa.String(length=36), nullable=False),
        sa.Column("nota", sa.Text(), nullable=True),
        _fk("celula_id", "matriz_celula.id"),
        _fk("fonte_id", "fonte_documental.id"),
        sa.PrimaryKeyConstraint("celula_id", "fonte_id"),
    )
    op.create_table(
        "conceito",
        _id(),
        sa.Column("projeto_id", sa.String(length=36), nullable=False),
        sa.Column("nome", sa.String(length=200), nullable=False),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("origem_conceito_id", sa.String(length=36), nullable=True),
        _quando(),
        _quando("atualizado_em"),
        _fk("projeto_id", "projeto.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conceito_projeto_id", "conceito", ["projeto_id"])
    op.create_table(
        "definicao_conceito",
        _id(),
        sa.Column("conceito_id", sa.String(length=36), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.Column("natureza", sa.String(length=30), nullable=False),
        sa.Column("autor", sa.String(length=300), nullable=True),
        sa.Column("ano", sa.String(length=20), nullable=True),
        sa.Column("referencial", sa.String(length=300), nullable=True),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("fonte_id", sa.String(length=36), nullable=True),
        _quando(),
        _fk("conceito_id", "conceito.id"),
        _fk("fonte_id", "fonte_documental.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_definicao_conceito_conceito_id", "definicao_conceito", ["conceito_id"])
    op.create_table(
        "relacao_definicao",
        _id(),
        sa.Column("conceito_id", sa.String(length=36), nullable=False),
        sa.Column("origem_id", sa.String(length=36), nullable=False),
        sa.Column("destino_id", sa.String(length=36), nullable=False),
        sa.Column("tipo", sa.String(length=30), nullable=False),
        sa.Column("nota", sa.Text(), nullable=True),
        _fk("conceito_id", "conceito.id"),
        _fk("origem_id", "definicao_conceito.id"),
        _fk("destino_id", "definicao_conceito.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_relacao_definicao_conceito_id", "relacao_definicao", ["conceito_id"])
    op.create_table(
        "argumento",
        _id(),
        sa.Column("projeto_id", sa.String(length=36), nullable=False),
        sa.Column("enunciado", sa.Text(), nullable=False),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("origem_argumento_id", sa.String(length=36), nullable=True),
        _quando(),
        _quando("atualizado_em"),
        _fk("projeto_id", "projeto.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_argumento_projeto_id", "argumento", ["projeto_id"])
    op.create_table(
        "argumento_evidencia",
        _id(),
        sa.Column("argumento_id", sa.String(length=36), nullable=False),
        sa.Column("relacao", sa.String(length=20), nullable=False),
        sa.Column("fonte_id", sa.String(length=36), nullable=True),
        sa.Column("nota", sa.Text(), nullable=True),
        _quando(),
        _fk("argumento_id", "argumento.id"),
        _fk("fonte_id", "fonte_documental.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_argumento_evidencia_argumento_id", "argumento_evidencia", ["argumento_id"])
    op.create_table(
        "argumento_nota",
        _id(),
        sa.Column("argumento_id", sa.String(length=36), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        _quando(),
        _fk("argumento_id", "argumento.id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_argumento_nota_argumento_id", "argumento_nota", ["argumento_id"])


def downgrade() -> None:
    for t in (
        "argumento_nota", "argumento_evidencia", "argumento", "relacao_definicao", "definicao_conceito",
        "conceito", "celula_fonte", "matriz_celula", "matriz_linha", "matriz", "registro_versao",
        "fichamento_trecho", "fichamento", "modelo_registro", "fonte_documental", "marcador_documento",
        "tarefa", "pagina_ocr", "preferencia",
    ):
        op.drop_table(t)
    op.execute("DROP TRIGGER IF EXISTS pagina_au")
    op.execute("DROP TRIGGER IF EXISTS pagina_ad")
    op.execute("DROP TRIGGER IF EXISTS pagina_ai")
    op.execute("DROP TABLE IF EXISTS pagina_fts")
    op.execute(
        "CREATE VIRTUAL TABLE pagina_fts USING fts5("
        "texto, content='pagina', content_rowid='id', tokenize='unicode61 remove_diacritics 2')"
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
    op.execute("INSERT INTO pagina_fts(pagina_fts) VALUES ('rebuild')")
    with op.batch_alter_table("metadado_documento", recreate="never") as b:
        b.drop_column("numero_paginas")
    with op.batch_alter_table("pagina", recreate="never") as b:
        b.drop_column("variantes")
