"""v0.4.0 (etapa 006-D): histórico dos resultados além do instantâneo detalhado.

- pagina.impressao: identificação curta (16 hex do SHA-256) do texto pesquisável de cada página,
  calculada a partir do texto que já está no banco (nenhum documento é relido) e mantida a cada
  alteração do texto. Permite dizer, página a página, se o texto atual é o mesmo da execução.
- resultado_execucao.impressao_pagina: a mesma identificação no momento do instantâneo.
- resultado_execucao.preservado_apos_execucao / preservado_em / texto_igual_ao_da_execucao: quando
  o pesquisador classifica ou vincula uma página que ficou fora do instantâneo das 2.000 primeiras,
  o trecho é preservado nesse momento, marcado como tal (nunca se passa por trecho da execução).

- fonte_documental.formato_citacao: "curta" ou "longa" quando o pesquisador decide o formato da
  citação direta (NULL = critério automático com faixa limítrofe; ver DECISIONS E80).

O formato da lista compacta de páginas (execucao_busca.paginas_compactadas) ganhou uma versão 2
(mecanismos, segmento semântico e impressão por página), gravada só nas execuções novas; a versão 1
continua legível. Nada é apagado.

Revisão: 0008
Anterior: 0007
"""

import hashlib

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pagina", sa.Column("impressao", sa.String(16), nullable=True))
    with op.batch_alter_table("fonte_documental") as b:
        b.add_column(sa.Column("formato_citacao", sa.String(10), nullable=True))
    with op.batch_alter_table("resultado_execucao") as b:
        b.add_column(sa.Column("impressao_pagina", sa.String(16), nullable=True))
        b.add_column(sa.Column("preservado_apos_execucao", sa.Boolean(), nullable=False, server_default=sa.false()))
        b.add_column(sa.Column("preservado_em", sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column("texto_igual_ao_da_execucao", sa.Boolean(), nullable=True))
    con = op.get_bind()
    ultimo = 0
    while True:  # em lotes: o texto de todas as páginas nunca fica inteiro na memória
        linhas = con.execute(sa.text("SELECT id, texto FROM pagina WHERE id > :u ORDER BY id LIMIT 2000"), {"u": ultimo}).all()
        if not linhas:
            break
        con.execute(sa.text("UPDATE pagina SET impressao = :h WHERE id = :i"),
                    [{"i": i, "h": hashlib.sha256((t or "").encode("utf-8")).hexdigest()[:16]} for i, t in linhas])
        ultimo = linhas[-1][0]


def downgrade() -> None:
    with op.batch_alter_table("resultado_execucao") as b:
        b.drop_column("texto_igual_ao_da_execucao")
        b.drop_column("preservado_em")
        b.drop_column("preservado_apos_execucao")
        b.drop_column("impressao_pagina")
    with op.batch_alter_table("fonte_documental") as b:
        b.drop_column("formato_citacao")
    op.drop_column("pagina", "impressao")
