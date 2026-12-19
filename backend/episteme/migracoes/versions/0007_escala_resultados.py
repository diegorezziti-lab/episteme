"""v0.4.0 (etapa 006-C): resultados completos das execuções e parâmetros de mecanismo.

Colunas novas em execucao_busca (nada é apagado; execuções antigas continuam válidas):
- paginas_compactadas: TODAS as páginas encontradas (índice do documento, página, pontuação), em
  formato binário compacto (12 bytes por página, compactado com zlib). Antes só as 2.000 mais
  bem pontuadas ficavam acessíveis;
- documentos_resultado: lista dos documentos referidos por paginas_compactadas;
- impressoes: identificação de cada documento do resultado no momento da execução (para indicar se
  o texto atual ainda é o mesmo quando um trecho é montado depois);
- parametros: parâmetros do mecanismo (modelo semântico, revisão, segmentação, método de
  combinação da busca híbrida, k).

Colunas novas em estrategia_busca: mecanismo ("lexical" por padrão, o comportamento homologado) e
parametros (por exemplo, a consulta em linguagem natural da busca híbrida).
Coluna nova em classificacao_resultado: execucao_id (execução de onde a página foi classificada,
necessária quando a página está fora do instantâneo detalhado).
Coluna nova em resultado_execucao: recuperacao (mecanismos que encontraram a página, segmento
semântico e similaridade), gravada só nas execuções novas.

Revisão: 0007
Anterior: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("execucao_busca") as b:
        b.add_column(sa.Column("paginas_compactadas", sa.LargeBinary(), nullable=True))
        b.add_column(sa.Column("documentos_resultado", sa.JSON(), nullable=True))
        b.add_column(sa.Column("impressoes", sa.JSON(), nullable=True))
        b.add_column(sa.Column("parametros", sa.JSON(), nullable=True))
    with op.batch_alter_table("estrategia_busca") as b:
        b.add_column(sa.Column("mecanismo", sa.String(20), nullable=False, server_default="lexical"))
        b.add_column(sa.Column("parametros", sa.JSON(), nullable=True))
    with op.batch_alter_table("classificacao_resultado") as b:
        b.add_column(sa.Column("execucao_id", sa.String(36), nullable=True))
    with op.batch_alter_table("resultado_execucao") as b:
        b.add_column(sa.Column("recuperacao", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("resultado_execucao") as b:
        b.drop_column("recuperacao")
    with op.batch_alter_table("classificacao_resultado") as b:
        b.drop_column("execucao_id")
    with op.batch_alter_table("estrategia_busca") as b:
        b.drop_column("parametros")
        b.drop_column("mecanismo")
    with op.batch_alter_table("execucao_busca") as b:
        b.drop_column("parametros")
        b.drop_column("impressoes")
        b.drop_column("documentos_resultado")
        b.drop_column("paginas_compactadas")
