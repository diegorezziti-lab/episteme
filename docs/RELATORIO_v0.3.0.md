# Relatório de entrega — Episteme v0.3.0

| Item | Valor |
|---|---|
| Versão | 0.3.0 — Biblioteca consolidada, OCR local, fichamentos e matriz de evidências (PROMPT 005) |
| Data | 18/12/2026 |
| Banco | revisão `0004` (migração automática com backup prévio; o índice de busca é reconstruído sem reextrair texto) |
| Atualização | direta a partir da v0.2.1 (`docs/ATUALIZACAO_v0.3.0.md`) |
| IA | nenhuma (sem modelos de linguagem, embeddings, bancos vetoriais ou agentes) |
| Downloads | nenhum: o OCR usa o Tesseract **se** o pesquisador o tiver instalado |
| Windows | **não testado** nesta versão; roteiro em `docs/HOMOLOGACAO_WINDOWS_v0.3.0.md` |
| Homologação | pendente de validação pelo Product Owner |

## 1. Resumo

As três frentes do PROMPT 005 foram implementadas e testadas no Linux (contêiner de desenvolvimento): Frente A (consolidação da biblioteca, OCR local sob demanda, fila de trabalho e correção do travamento), Frente B (fichamentos nas seis modalidades) e Frente C (matriz de evidências, banco de conceitos e banco de argumentos), mais as exportações DOCX, XLSX e Markdown com ABNT montada só com metadados aprovados.

Ficaram **parciais** quatro pontos de interface, todos com o comportamento disponível pela API e testado: editor visual de modelos próprios (fichamento e matriz), restauração de versão anterior pela interface (as versões são gravadas e listadas), cópia "rica" para o Word (a cópia é texto simples com a chamada e a referência) e reordenação de colunas de PDF por geometria (limitação herdada da v0.2.1). Estão no `BACKLOG.md`.

Nada foi executado no Windows. Os arquivos DOCX e XLSX não foram abertos no Word nem no Excel (foram validados pela estrutura OOXML e pela leitura de volta nos testes).

## 2. Causas investigadas e correções

| Problema relatado (homologação da v0.2.1) | Causa encontrada | Correção | Situação |
|---|---|---|---|
| Interface travou durante a indexação dos 21 PDFs (SIS-002) | Reproduzida com corpus sintético de 4.781 páginas: a extração gravava dentro de uma transação de escrita longa (gravar o estado de leitura chegou a 5 s) e a contagem de ocorrências da busca era feita em Python (busca com mediana de 3,2 s e máximo de 6,8 s durante a indexação) | Gravação em lotes curtos, prioridade às requisições da interface, contagem por expressão regular (E36) | Medido no Linux (seção 4.3). Efeito do antivírus e do agendador do Windows **não medido** |
| Livros sem texto (Bardin, Bowlby) apareciam como "Pesquisável" (INT-007) | O selo só olhava o estado da tarefa, não as páginas com texto | Sete estados de pesquisabilidade com contagem de páginas; estados sem texto não usam a cor de sucesso | Testado (`test_04`) |
| Unificação de etiquetas falhou na 1ª tentativa (BIB-011) | **Não reproduzida.** Encontradas três causas possíveis: filtro apontando para etiqueta já incorporada, prévia que continuava válida após mudar a seleção, bloqueio de escrita durante a indexação | As três foram corrigidas (404 com orientação e limpeza do filtro; prévia descartada; SIS-002) | Hipótese **não confirmada**; pedir atenção na homologação |
| Importação com projeto ativo vinculou tudo ao projeto (BIB-012) | Vínculo implícito ao projeto ativo | Destino explícito antes de confirmar, padrão "só biblioteca central"; vínculo/desvínculo em lote com prévia (E38) | Testado (`test_10`, `test_11`, e2e) |
| "John M. Violanti" × "Violanti, John M." acusado como divergência (BIB-013) | Comparação textual simples | Comparação por classes (E43) | Testado (`test_12`) |
| Paginação editorial não aparecia nos resultados (INT-005) | Resultados só traziam a página física | Página física e editorial com a origem; página dupla nunca presumida (E40) | Testado (`test_01`, `test_02`) |
| Marcadores de sumário técnicos (UX-015) | Marcadores do PDF exibidos sem tratamento | Sinalização de marcadores técnicos; renomear, ocultar e criar marcadores locais (o PDF não muda) | Testado (`test_ux015`) |

## 3. Escopo: implementado, parcial, adiado

Checklist detalhado por requisito, com os testes correspondentes: `docs/ACEITE_v0.3.0.md`. Resumo:

| Grupo | Implementado e testado no Linux | Parcial | Adiado |
|---|---|---|---|
| Frente A (SIS-002, INT-005..007, BIB-009..016, UX-013..018) | todos | colunas por geometria (herdado) | — |
| Frente B (FIC-001..006) | modalidades, itens tipados, fonte rastreável e conferência, versões, reutilização com origem, filtros, exportação | modelos próprios só pela API; restaurar versão só pela API | editor visual de modelos; restauração pela interface |
| Frente C (EVI-001..007) | matrizes com modelos, colunas tipadas, várias fontes por célula, célula sem fonte sinalizada, campos metodológicos manuais, conceitos, argumentos, versões, reutilização, linha a partir de fichamento | modelo de matriz próprio só pela API | editor visual de modelos |
| Exportação | DOCX (fichamentos, conceitos, argumentos), XLSX (matrizes, com abas de rastreabilidade e referências), Markdown; ABNT com pendências | cópia para o Word em texto simples | cópia formatada (rica) |

## 4. Testes efetivamente executados (Linux, contêiner de desenvolvimento)

Ambiente: Ubuntu, Python 3.14 (uv), Chrome para os testes de navegador, Tesseract 5.3.4 com `por` e `eng` instalado no contêiner para os testes de OCR.

### 4.1 Backend e navegador

| Comando | Resultado |
|---|---|
| `cd backend && uv run pytest -q` | **220 aprovados**, 5 de navegador não selecionados (execução final, após a última correção) |
| `cd backend && uv run pytest -q -m e2e` | **5 aprovados** (inclui o fluxo novo `test_fluxo_v030.py`) |
| `cd frontend && npm run build` | sem erros de tipo; interface compilada |

Os 220 são os 188 da v0.2.1 mais 32 novos em `test_v030.py` (testes 1 a 21 do PROMPT 005 e complementos). O teste 22 (preservação total dos dados) não tem função própria: está coberto por `test_19`, `test_20`, `test_21` e pelo teste cruzado (4.2). Sem o Tesseract (caso provável no Windows), 2 testes de OCR são marcados como "ignorados" com o motivo; os demais testes de OCR conferem justamente a ausência do Tesseract.

**Alterações em testes existentes (justificadas, nenhum removido ou desativado):**
- Revisão esperada do banco `0003` → `0004` em 7 asserções (`test_migracao_0003.py:100`; `test_migracao.py:112, 159, 191`; `test_atualizacao.py:87`; `test_sistema.py:16, 58`), porque a v0.3.0 adiciona a revisão 0004.
- `test_biblioteca_v021.py`: a contagem direta por coleção passou a pedir `somente_diretos=true` e ganhou a verificação hierárquica, porque BIB-010 mudou o comportamento padrão (coleção inclui subcoleções) por requisito.
- e2e `test_fluxo_navegador.py` e `test_fluxo_v021.py`: depois de escolher os arquivos, confirmam o destino no diálogo de importação (BIB-012) e usam os rótulos novos ("Parcialmente pesquisável · 2/3 pág.", "pág. física 2") (INT-005/INT-007).

### 4.2 Teste cruzado com o código real da v0.2.1

Com o código da v0.2.1 (commit `1d26e88`, em pasta separada) foram criados dados: projeto, documento, metadados, coleção, etiqueta, destaque, anotação e paginação editorial iniciando em 45. Depois:

1. **Ida (v0.2.1 → v0.3.0):** a v0.3.0 fez o backup automático (revisão 0003 dentro dele), migrou para 0004 e preservou todos os dados; a busca funcionou; a página editorial apareceu como p. 45 (origem pesquisador); um fichamento criado a partir do destaque foi conferido como "localizada", com a chamada “saúde mental” (SILVA, 2020, p. 45); SHA-256 do PDF inalterado.
2. **Volta (v0.3.0 → v0.2.1):** o backup automático foi restaurado com `episteme restaurar` **da v0.2.1**. Na primeira execução, a v0.2.1 acusou divergência falsa de contagem (chave nova no backup). Corrigido (E44); na repetição: contagens conferem, integridade ok, revisão 0003, e a v0.2.1 abriu os dados restaurados (título, 1 destaque, busca com 1 resultado).

### 4.3 Teste de carga (memória, tempo, latência)

Corpus sintético e público gerado pelos testes (livros longos, duas colunas, páginas só com imagem, PDFs sem texto). Nenhum documento privado. Resultado completo: `docs/carga/carga-v030-final.json`.

| Medida | v0.2.1 (4.781 páginas) | v0.3.0 (24 PDFs, 5.571 páginas) |
|---|---|---|
| Importação | — | 0,15 s |
| Indexação completa | — | 152,1 s |
| Pico de memória (VmHWM) | — | 181,2 MB |
| Busca durante a indexação (mediana / máx.) | 3,2 s / 6,8 s | 0,59 s / 1,07 s |
| Gravar estado de leitura durante a indexação (máx.) | 5 s | 17 ms |
| Listar biblioteca (mediana / p95 / máx.) | — | 25 / 105 / 382 ms |
| Abrir documento (mediana / máx.) | — | 9 / 58 ms |
| Criar destaque (mediana / máx.) | — | 4 / 8 ms |
| Busca após a indexação | — | 113 ms |
| Erros | — | nenhum |

O alvo do PROMPT era ≈25 PDFs; foram 24 com 5.571 páginas (acima das 5.500). A medição é do Linux; o Windows pode ser mais lento.

### 4.4 Não executado

- Nenhum teste no Windows (backend, navegador, OCR, `atualizar.cmd`, carga).
- DOCX e XLSX não abertos no Microsoft Word/Excel.
- OCR com o Tesseract para Windows (UB Mannheim) não testado.

## 5. Decisões técnicas

Registradas em `DECISIONS.md`, E33 a E44: OCR com o Tesseract do pesquisador (E33); formas alternativas de hifenização só para recuperação (E34); texto de OCR em tabela própria (E35); indexação sem transação longa (E36); filtro hierárquico por coleção e 404 para filtro obsoleto (E37); destino explícito da importação (E38); fonte documental única e conferência em níveis (E39); regras da página editorial (E40); ABNT só com metadados aprovados e pendências explícitas (E41); OOXML escrito diretamente, sem dependência nova (E42); comparação de autorias por classes (E43); compatibilidade do backup com a v0.2.1 (E44).

Nenhuma dependência nova de execução foi adicionada.

## 6. Problemas conhecidos e limitações

- **BIB-011** não reproduzido; corrigidas as causas possíveis encontradas.
- **SIS-002 no Windows**: a melhora foi medida no Linux; antivírus e disco do Windows podem mudar os números.
- **OCR**: depende do Tesseract instalado pelo pesquisador; confiança média exibida não é garantia; citações de páginas com OCR pedem conferência no original. Nada é baixado pelo Episteme.
- **Hifenização**: as uniões presumidas continuam com a taxa de erro da v0.2.1 (~1 em 5 em PDF público em inglês); a busca pela forma alternativa reduz a perda de recuperação.
- **Colunas**: sem reordenação por geometria; o texto segue a ordem do arquivo.
- **Interface**: modelos próprios e restauração de versão só pela API; cópia para o Word em texto simples.
- **Exportações**: formatação simples; não conferidas no Office.
- **`atualizar.cmd`** (atualização por ZIP) ainda não validado no Windows; o caminho manual é o recomendado.
- Volta para a v0.2.1: só restaurando o backup feito antes da migração (dados criados na v0.3.0 não existem na v0.2.1).

## 7. ROADMAP

O ROADMAP aprovado (`docs/especificacao/ROADMAP.md`) não foi alterado. Registro da execução: a v0.3.0 antecipou, por decisão do PO no PROMPT 005, fichamentos, matriz de evidências e ABNT a partir de metadados aprovados. A investigação com IA local (Incremento C) continua **não autorizada**. Pendências e itens adiados: `BACKLOG.md`.

## 8. Arquivos

- Backend: migração `0004`; serviços de OCR, fila, pesquisabilidade, variantes, fontes documentais, ABNT, autoria e exportação OOXML; rotas de fichamentos, evidências, conceitos, argumentos, revisão de metadados e marcadores; ajustes em indexação, busca, coleções, importação e backup.
- Interface: páginas Fichamentos, Evidências e Revisão de metadados; componentes da fila de trabalho, painel de OCR, destino da importação, seletor e informação de fonte; ajustes em Layout, Biblioteca, lateral, Busca, visualizador e sumário.
- Testes: `backend/tests/test_v030.py`, `backend/tests/e2e/test_fluxo_v030.py`, corpus sintético e script de carga.
- Documentação: `CHANGELOG.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `BACKLOG.md`, `README.md`, `docs/ATUALIZACAO_v0.3.0.md`, `docs/HOMOLOGACAO_WINDOWS_v0.3.0.md`, `docs/ACEITE_v0.3.0.md`, este relatório, `docs/carga/`.

Lista completa: `git diff --stat 1d26e88..HEAD`.

## 9. Instruções

1. Atualização: `docs/ATUALIZACAO_v0.3.0.md` (caminho manual recomendado: backup, conferir o SHA-256 do ZIP com o arquivo `.sha256`, desbloquear, extrair em pasta nova, `instalar.cmd`, conferir a revisão `0004`, `testar.cmd`).
2. Resultado esperado de `testar.cmd` no Windows sem Tesseract: 220 de backend (218 aprovados + 2 ignorados) e 5 de navegador.
3. Homologação: `docs/HOMOLOGACAO_WINDOWS_v0.3.0.md`, com a biblioteca real (incluindo Bardin e Bowlby, que devem aparecer como "Não pesquisável — requer OCR").
4. OCR é opcional: instalar o Tesseract é decisão do pesquisador (instruções na atualização).

## 10. Pendências

- Execução no Windows e validação pelo Product Owner.
- Validação de `atualizar.cmd` no Windows.
- Abrir as exportações no Word e no Excel.
- Itens adiados do `BACKLOG.md`.
