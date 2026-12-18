# Relatório de entrega — Episteme v0.2.1

| Item | Valor |
|---|---|
| Versão | 0.2.1 — Consolidação da Biblioteca Científica (PROMPT 004) |
| Data | 18/12/2026 |
| Banco | revisão `0003` (migração automática com backup prévio) |
| Substitui | o pacote preliminar da v0.2.1 de 17/12/2026 (só TEC-005) |
| IA | nenhuma |
| Incremento C | não iniciado |

## 1. Resumo

Todos os itens P0 (TEC-005, INT-001, INT-002, INT-003) e todos os itens P1 foram implementados e testados no Linux. Um P0 ficou parcialmente atendido: o tratamento de **colunas** em INT-002 (o texto segue a ordem do arquivo; não há reordenação por posição, ver seção 6). Nada foi testado no Windows nesta versão.

Achado central: o PDFium (motor de extração) troca **todo** hífen de fim de linha pelo caractere U+FFFE e junta as duas linhas. Era a origem dos "caracteres corrompidos" e de palavras que a busca não encontrava ("prevenção" escrita "pre-/venção"). Confirmado com o código real da v0.2.0: a busca por "prevenção" devolvia 0 páginas e "pre venção" devolvia 1; na v0.2.1, "prevenção" devolve 1 e "pre venção" 0.

## 2. Causa raiz e correções

| Problema relatado | Causa | Correção |
|---|---|---|
| Reinício do serviço falhava nos testes do Windows (TEC-005) | Mecanismo de testes: encerramento sem limpeza (`TerminateProcess`) e prontidão que aceitava o estado anterior. Não é regressão da aplicação | Encerramento pela rota real e prontidão só com token novo aceito; `iniciar`/`abrir` conferem o token. Detalhes: `docs/TEC-005_CAUSA_RAIZ.md` |
| Caracteres estranhos e palavras partidas | PDFium: U+FFFE no lugar do hífen de fim de linha, linhas juntadas | Normalização `n1` (DECISIONS E24): decide unir ou manter cada hífen, guarda o texto bruto e conta os ajustes por página |
| Busca entre aspas trazia páginas sem a frase; realce de palavras soltas | Contagem e realce por termo isolado; frase não atravessava quebra de linha | Contagem e realce por sequência de palavras, iguais no servidor e no visualizador (E25) |
| Página impressa diferente da página do PDF | Só havia o rótulo declarado no arquivo | Paginação editorial cadastrada pelo pesquisador (E26) |

## 3. Checklist de aceitação

Legenda: ✓ sim · ◐ parcial · — não · "Validado pelo PO" fica para Diego.

| Requisito | Planejado | Implementado | Testado no Linux | Testado no Windows | Validado pelo PO |
|---|---|---|---|---|---|
| TEC-005 verificação do serviço, ciclos de reinício | ✓ | ✓ | ✓ (6 testes + e2e, várias rodadas) | — | — |
| INT-001 paginação física × editorial, intervalos, página dupla, sem número, origem, sem inferência, sem retroatividade | ✓ | ✓ | ✓ (7 testes + e2e) | — | — |
| INT-002 três representações, normalização documentada, hífens, invisíveis, ligaduras | ✓ | ✓ | ✓ (22 testes + PDF público) | — | — |
| INT-002 colunas | ✓ | ◐ ordem do arquivo, sem reordenação | ◐ (1 PDF público em duas colunas) | — | — |
| INT-002 páginas duplas | ✓ | ✓ na paginação editorial | ✓ | — | — |
| INT-003 frase exata, realce da frase inteira, exata × palavras, entre linhas, contagens coerentes, acentos, booleanos, hífen | ✓ | ✓ | ✓ (11 testes + e2e + PDF público) | — | — |
| INT-004 transparência da indexação, páginas sem texto com link, motivos | ✓ | ✓ | ✓ | — | — |
| BIB-001/002 árvore de coleções, mover sem ciclo, excluir sem excluir documentos | ✓ | ✓ | ✓ | — | — |
| BIB-003 classificação em lote com resumo | ✓ | ✓ | ✓ | — | — |
| BIB-004/005 etiquetas: busca, autocompletar, criação, cores, renomear, unificar com prévia, contagem | ✓ | ✓ (cores: paleta de 10, E28) | ✓ | — | — |
| BIB-006/007 metadados novos, versões documentais, datas distintas, aceitação conjunta com conflitos | ✓ | ✓ | ✓ | — | — |
| BIB-008 Crossref por DOI, explícito, divergências | ✓ | ✓ | ✓ (consulta simulada; nenhuma chamada real ao Crossref nos testes) | — | — |
| UX-009 painel em abas | ✓ | ✓ | ✓ (e2e) | — | — |
| UX-010 busca agrupada, ordenação, contexto, contagens separadas, estado preservado | ✓ | ✓ | ✓ (e2e) | — | — |
| UX-011 significado das cores e filtro | ✓ | ✓ | ✓ (e2e) | — | — |
| UX-012 reutilizar marcação da biblioteca no projeto | ✓ | ✓ | ✓ (API); interface sem e2e | — | — |
| SIS-001 atualização por ZIP local | ✓ | ✓ | ◐ etapas em Python testadas (12 testes); `atualizar.ps1` só com verificação de sintaxe | — | — |
| Preservação de dados 0.2.0 → 0.2.1 com backup | ✓ | ✓ | ✓ (teste automatizado + teste cruzado com o código real da v0.2.0, ida e volta) | — | — |
| Biblioteca sintética de 500 registros, 30 coleções, 100 etiquetas | ✓ | ✓ | ✓ (< 5 s) | — | — |

## 4. Testes efetivamente executados (Linux, contêiner de desenvolvimento)

| Comando ou procedimento | Resultado |
|---|---|
| `uv run pytest` (backend) | **188 aprovados** (112 da v0.2.0 + 76 novos) |
| `uv run pytest -m e2e` (Chrome) | **4 aprovados**, em 3 rodadas seguidas depois da última alteração de interface (e em 4 rodadas anteriores) |
| `npx tsc --noEmit` e `npm run build` | sem erros |
| `scripts/verificar_contraste.py` e cálculo das 4 cores novas de etiqueta | aprovado; cores novas ≥ 3,3:1 nos dois temas |
| `pwsh` (análise de sintaxe de `atualizar.ps1`) | sem erros |
| Teste cruzado real: dados criados pelo **código da v0.2.0** (commit `78bdb7e`) via API, abertos pela v0.2.1 | backup automático criado (revisão `0002` dentro dele); migração para `0003`; metadados, coleção, etiqueta, projeto, destaque, anotação, última página e zoom preservados; originais com SHA-256 conferido; texto reprocessado (`n1`), bruto preservado com U+FFFE |
| Volta para a v0.2.0: `episteme restaurar` (código da v0.2.0) com o backup automático | contagens conferem; a v0.2.0 abre os dados (revisão `0002`) com metadados, coleção, etiqueta e destaque |
| PDF público em duas colunas (artigo "Trace-based Just-in-Time Type Specialization", corpus de testes do PDF.js; não incluído no repositório) | 14 páginas pesquisáveis; 124 hífens unidos com evidência, 25 por presunção (cerca de 5 erradas: "mixed-mode", "non-negligible", "bitwise-and", "φ-nodes"), 11 mantidos; `"trace tree"`: 5 páginas e 22 ocorrências, iguais à contagem independente feita sobre o texto normalizado |

Testes novos por arquivo: `test_normalizacao.py` (22), `test_busca_exata.py` (11), `test_paginacao_editorial.py` (7), `test_biblioteca_v021.py` (16), `test_atualizacao.py` (12), `test_ciclo_servidor.py` (6), `test_migracao_0003.py` (2), `e2e/test_fluxo_v021.py` (1). Ajustados: `test_sistema.py` e `test_migracao.py` (revisão `0003`), `e2e/test_fluxo_navegador.py` (coleções e etiquetas pela lateral nova; rótulos novos).

**Não executado:** nenhum teste no Windows; fluxo completo de `atualizar.cmd`; consulta real ao Crossref (os testes substituem a chamada de rede); PDFs reais do pesquisador; PDFs públicos em português.

## 5. Decisões técnicas

DECISIONS E24 a E32: normalização `n1` e três representações (E24); contagem e realce pelas regras do índice (E25); modelo de paginação editorial (E26); coleções hierárquicas, com nomes únicos mantidos (E27); paleta de 10 cores de etiqueta (E28); novos campos e aceitação em conjunto (E29); Crossref (E30); atualização por ZIP sem assinatura criptográfica (E31); reutilização por cópia vinculada (E32).

## 6. Problemas conhecidos e limitações

- **Uniões presumidas de hífen.** Quando o documento não traz evidência, um hífen de fim de linha é unido e contado como "presumido" (Detalhes técnicos). No PDF público avaliado, cerca de 1 em 5 uniões presumidas errou em compostos raros; a busca por esses compostos com hífen não os encontra naquela ocorrência. Proposta no BACKLOG: indexar também a variante com hífen.
- **Colunas.** O texto segue a ordem do fluxo de conteúdo do PDF. No PDF avaliado a ordem estava correta, mas PDFs com fluxo desordenado podem misturar colunas. Não há reordenação por posição (seria inferência sem teste comparativo).
- **Contagem do visualizador.** Quando a camada de texto do PDF.js difere do texto normalizado do índice, o painel mostra as duas contagens.
- **Contagem de coleção** é a de documentos ligados diretamente a ela, sem somar as subcoleções.
- **Atualização 0.2.0 → 0.2.1** é manual (a v0.2.0 não tem o atualizador). `atualizar.cmd` vale a partir da próxima versão e ainda não foi executado no Windows.
- **Pacote sem assinatura criptográfica:** a origem é conferida pelo SHA-256 entregue junto (E31).
- **Avisos de estilo do Ruff** (91, majoritariamente anteriores) não foram tratados nesta versão.

## 7. Arquivos

- **Backend novos:** `episteme/servicos/normalizacao.py`, `paginacao.py`, `crossref.py`, `atualizacao.py`; `episteme/api/rotas_c.py`; `migracoes/versions/0003_consolidacao_biblioteca.py`; testes listados na seção 4; `tests/servidor_teste.py`.
- **Backend alterados:** `modelos.py`, `servicos/extracao.py`, `indexador.py`, `busca.py`, `sugestoes.py`, `api/rotas_b.py`, `api/esquemas.py`, `aplicacao.py`, `principal.py`, versão em `__init__.py`, `pyproject.toml`, `uv.lock`.
- **Interface novos:** `componentes/LateralBiblioteca.tsx`, `Etiquetas.tsx`, `ClassificarLote.tsx`, `AbasDocumento.tsx`, `PaginacaoEditorial.tsx`, `util/paginacao.ts`. **Removido:** `componentes/GerenciarAgrupadores.tsx` (substituído pela lateral e pelo gerenciador de etiquetas).
- **Interface alterados:** `PainelDocumento.tsx`, `PainelLeitura.tsx`, `VisualizadorPdf.tsx`, `FormularioProjeto.tsx`, `paginas/Biblioteca.tsx`, `Busca.tsx`, `Configuracoes.tsx`, `rotas.ts`, `App.tsx`, `tipos.ts`, `estilos/global.css`, `tokens.css`, `package.json`.
- **Scripts:** `scripts/atualizar.ps1` e `atualizar.cmd` (novos); `scripts/empacotar.sh` (manifesto e `.sha256`).
- **Documentação:** `CHANGELOG.md`, `BACKLOG.md`, `DECISIONS.md`, `ARCHITECTURE.md`, `README.md`, `docs/ATUALIZACAO_v0.2.1.md`, este relatório, `docs/TEC-005_CAUSA_RAIZ.md`, capturas em `docs/capturas/` (01–18 refeitas; 20–26 novas).

## 8. Instruções

1. Atualizar: `docs/ATUALIZACAO_v0.2.1.md` (backup automático na primeira abertura; reprocessamento do texto em segundo plano).
2. Testar no Windows: `scripts\testar.cmd` (esperado: 188 + 4).
3. Conferir com seus PDFs: uma busca entre aspas que quebre de linha, a aba **Detalhes técnicos** (uniões presumidas), a paginação editorial de um livro com preliminares e a lateral de coleções.
