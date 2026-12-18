# Progresso da v0.4.0 (em desenvolvimento)

Documento persistente para retomar o trabalho em outra sessão. Atualize ao fim de cada etapa.

- **Estado:** etapa **006-A concluída no Linux** em 18/12/2026. Aguardando o PROMPT 006-B.
- **Não há pacote** (ZIP, instalador) nem pedido de nova instalação nesta etapa. A versão instalável continua sendo a 0.3.0. O número de versão no código continua `0.3.0` até o fechamento da v0.4.0 (E53).
- **Esquema do banco:** revisão `0005` (`backend/episteme/migracoes/versions/0005_integridade_fontes.py`). Migração testada a partir de bancos 0004.
- **Commits:** `1894cef` (servidor), `b33b2c6` (interface e testes), e o commit desta documentação, todos em `main`.
- **Windows:** nada desta etapa foi executado no Windows. Nenhum item abaixo está "validado".

Legenda: **I** = implementado; **T** = coberto por teste automatizado executado no Linux; **V** = validado pelo PO (nenhum ainda).

## O que a etapa 006-A entregou

| § | Item | Estado | Onde |
|---|---|---|---|
| 2 | Tipos explícitos e regra de integridade (localização literal válida; demais exigem conferência; justificativa quando diverge) — decisão do PO | I, T | `servicos/fontes.py` (`integridade`, `registrar_conferencia`), E45 |
| 2 | Cópia e exportação definitivas bloqueadas no servidor (409 + pendências); rascunho marcado | I, T | `api/rotas_fichamentos.py`, `api/rotas_evidencias.py`, `componentes/Integridade.tsx` |
| 2 | Conferência manual sem camada de texto; invalidação ao mudar trecho/documento/página; versões da fonte | I, T | `fontes.alterar_fonte`, E46 |
| 2 | Paráfrase sem teste literal; páginas física e editorial distintas | I, T | `FonteInfo.tsx` (`tipo="indireta"`), `test_006a` |
| 3 | Seletor de fonte comum (nova / registrada / destaque ou anotação); reuso por cópia vinculada; correção com histórico | I, T | `SeletorFonte.tsx`, `GET/PUT /api/fontes`, E47 |
| 4 | Revisão estrutural de formulários e modais (4 causas) | I, T (e2e em 1280×650) | `estilos/global.css`, `FormularioProjeto.tsx` (Modal), E49 |
| 5 | Importação: destino explícito mantido, resumo do destino, nomes longos, progresso por contagens reais | I, T (e2e) | `ImportarDestino.tsx`, `FilaTrabalho.tsx` |
| 6 | Metadados: preenchimento direto dos ausentes, aprovação múltipla, origem, organizadores/editores, equivalência só quando comparável, histórico (já existia) | I; T parcial (servidor) | `RevisaoMetadados.tsx`, `PainelDocumento.tsx`, `abnt._responsaveis` |
| 7 | Fichamento: trecho largo, redação do pesquisador separada, documental × autoral visível, temas, versões consultáveis | I; T (e2e v0.3.0) | `NovoFichamento.tsx`, `Fichamentos.tsx` |
| 8 | Matriz: prévia do mapeamento, autor/ano dos metadados, sem classificação automática, estados de célula, largura ajustável, expandir, cabeçalho/1ª coluna fixos, editor grande | I, T | `Evidencias.tsx`, `GET …/de-fichamento/previa`, E50 |
| 9 | Conceitos: edição completa com histórico, sem excluir para corrigir natureza | I, T (API + e2e) | `PUT /api/definicoes/{id}`, `EditarDefinicao` |
| 10 | Argumentos: enunciado, reclassificação com justificativa, notas, histórico, "Favorável" | I, T (API + e2e) | `PUT /api/argumentos/evidencias/{id}` etc. |
| 11 | Rotação de visualização (90° nos dois sentidos, restaurar, documento ou página), destaques preservados, PDF intocado; OCR pode considerar a rotação | I, T (API + e2e) | `VisualizadorPdf.tsx`, `estado_leitura.rotacao/rotacoes`, E51 |
| 12 | Exportações: NBR 10520:2023, curta/longa, documental × autoral, pendências, XLSX formatado, rastreabilidade e referências | I, T (estrutura do arquivo) | `servicos/exportacao.py`, `servicos/abnt.py`, E48, E52 |
| 13 | Preservação de dados, migração 0005, backup isolado com os campos novos | I, T | `test_006a::test_migracao_da_v030…`, `test_backup_restaurado…` |

## Testes executados (Linux, contêiner de desenvolvimento)

| Conjunto | Comando | Resultado |
|---|---|---|
| Servidor (unidade e integração) | `cd backend && uv run pytest -q -p no:cacheprovider` | **241 aprovados** |
| Navegador real (Chrome) | `cd backend && uv run pytest -q -p no:cacheprovider -m e2e` | **6 aprovados** (inclui o novo `e2e/test_fluxo_006a.py`) |
| Tipos da interface | `cd frontend && npx tsc --noEmit -p .` | sem erros |
| Compilação da interface | `cd frontend && npm run build` | concluída |

Testes direcionados exigidos pelo §13 e onde estão:

- citação adulterada: `test_006a::test_citacao_adulterada…` e e2e (botão "Copiar como rascunho", diálogo de pendências);
- edição de citação conferida: `test_006a::test_alterar_citacao_conferida…`;
- exportação com pendências: `test_006a::test_exportacoes_dos_bancos…` e e2e;
- reutilização de fontes: `test_006a::test_reutilizar_fonte_registrada…`;
- edição de conceitos e argumentos: `test_006a::test_editar_conceito…`, `test_editar_argumento…` e e2e;
- fichamento → matriz: `test_006a::test_previa_do_mapeamento…`, `test_v030::test_evi007` e e2e;
- páginas física × editorial: `test_006a::test_pagina_fisica_e_editorial…`;
- rotação sem alterar o PDF: `test_006a::test_rotacao…` (SHA-256 antes/depois) e e2e (orientação do desenho, persistência após recarregar, restaurar);
- navegação durante a indexação: `test_v030::test_07_acoes_interativas_respondem_durante_a_indexacao` (sem mudança nesta etapa);
- compatibilidade com dados da v0.3.0: `test_006a::test_migracao_da_v030…`, `test_conferencia_da_v030_sem_justificativa…`;
- restauração isolada de backup: `test_006a::test_backup_restaurado_em_pasta_isolada…`;
- responsividade dos formulários: e2e em 1280×650 (sem rolagem horizontal no modal e ações visíveis).

Testes antigos alterados por mudança de requisito: ver CHANGELOG, seção "Testes alterados".

## Limitações e pendências reais

- Não testado no Windows; exportações com os novos estilos não foram abertas no Word/Excel.
- OCR com rotação testado só na função auxiliar e na passagem do parâmetro; o OCR real continua dependendo do Tesseract instalado pelo pesquisador (não instalado no ambiente de homologação).
- Histórico de versões da célula da matriz existe na API, mas não há tela para consultá-lo.
- Posição de rolagem da matriz é preservada só enquanto a tela está aberta.
- Equivalência de metadados além de autores ainda é textual (sem distinção de maiúsculas).
- Limite curta/longa da citação é heurístico (240 caracteres).
- Ruff acusa cerca de 230 avisos anteriores a esta etapa; não é critério de aceite.

## Como retomar

1. `git pull` em `main`; ler este documento, `DECISIONS.md` (E45–E53) e o CHANGELOG.
2. Servidor: `cd backend && uv sync && uv run pytest -q -p no:cacheprovider` (esperado: 241).
3. Interface: `cd frontend && npm ci && npm run build`; navegador: `cd backend && uv run pytest -q -p no:cacheprovider -m e2e` (esperado: 6).
4. Nova mudança de esquema → nova revisão `0006` (nunca editar a 0005 depois de publicada).
5. Não gerar pacote nem iniciar o módulo de investigação sem autorização explícita do PO.
