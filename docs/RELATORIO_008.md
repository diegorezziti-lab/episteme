# Relatório do PROMPT 008: candidata corretiva v0.4.3

Data: 29/12/2026. Base: v0.4.2 (commit `a8c19a6`). Banco: revisão `0008`, **sem migração**.

**Situação**
- Implementado e testado no **Linux**.
- **Nada foi executado no Windows nem no Microsoft Office.** O roteiro de homologação é `HOMOLOGACAO_WINDOWS_v0.4.3.md`.
- Nenhuma funcionalidade do Incremento C, nenhum LLM, nenhum serviço externo, nenhuma telemetria e nenhum modelo baixado automaticamente.

## 1. Planejado × implementado × testado × validado

| Item (§) | Planejado | Implementado | Testado (Linux) | Validado (PO/Windows) |
|---|---|---|---|---|
| §3 Instalação, Python assinado, caminhos com espaços/acentos, sem administrador | sim | mantido (sem mudança nos scripts) | 11 testes de scripts com `pwsh`, inclusive caminhos acentuados e ausência de elevação; teste cruzado real | não |
| §3 Atualização direta 0.4.2 → 0.4.3 com backup e volta | sim | sem migração; mesmo `atualizar.cmd` | cruzado real 0.4.2 → 0.4.3 → 0.4.2 em `/tmp/cruzado 043 ação`: sem diferenças; restauração isolada com integridade ok | não |
| §4 Exportação do histórico a partir das execuções gravadas | sim | sim (E98, E99) | `test_008.py`, e2e 008 (exportação MD), cruzado (exportação de execução da 0.4.2) | não (Word não aberto) |
| §4 Matriz XLSX/MD | sim | sim (E100) | `test_008.py`; CSV pelo LibreOffice mostra `=1+1`, `+2+3`, `@SUM(1)`, `-4+1` como texto | não (Excel não aberto) |
| §5 Interface | sim | sim (E101–E103) | `test_fluxo_008.py` (navegador real, larguras estreitas) | não |
| §6.1 Classificador de referências | sim | v2 (E104, E107) | testes sintéticos; avaliação | não (o PDF real da pág. 17/18 não está disponível) |
| §6.2 IDF / termos discriminativos | sim | opção explícita (E105) | testes; avaliação | não |
| §6.3 Métricas 0.4.2 × candidata | sim | P@5, P@10, R@10, R@todos, MRR, nDCG@10 | executado (seção 5) | — |
| §6.4 Reordenação (*reranking*) | só estudo | **não implementado** | — | — |
| §7 Desempenho 25k | sim | medido; uma regressão corrigida | executado (seção 6) | — |
| §7 100k textuais + vetores sintéticos | sim | medido | ver seção 6 | — |
| §8 Incremento C | só documentação | `BACKLOG.md` (preparação) | — | — |

## 2. Arquivos

**Novos**
- `backend/episteme/servicos/registro_execucao.py`
- `backend/tests/test_008.py`
- `backend/tests/e2e/test_fluxo_008.py`
- `backend/tests/carga/medir_008.py`
- `backend/tests/carga/cruzado_v042_v043.py`
- `docs/ATUALIZACAO_v0.4.3.md`, `docs/HOMOLOGACAO_WINDOWS_v0.4.3.md`, este relatório
- `docs/carga/008/*.json`

**Alterados**
- Backend:
  - `servicos/`: `investigacao.py`, `exportacao.py`, `fontes.py`, `palavras_funcionais.py`, `busca_mecanismos.py`, `tipo_pagina.py`, `filtros_recuperacao.py`
  - `api/`: `rotas_investigacao.py`, `rotas_evidencias.py`, `rotas_fichamentos.py`, `rotas_b.py`, `esquemas.py`
- Interface:
  - `componentes/Recuperacao.tsx`
  - `paginas/Busca.tsx`, `paginas/Investigacao.tsx`
  - `tipos.ts`, `estilos/global.css`
- Testes: `test_007.py` e `e2e/test_fluxo_007.py` (rótulos novos), `test_scripts_windows.py`, `tests/qualidade/*`
- Versão 0.4.3: `pyproject.toml`, `__init__.py`, `package.json`, `package-lock.json`, `uv.lock`
- Documentação: README, CHANGELOG, DECISIONS (E98–E107), BACKLOG, ARCHITECTURE

## 3. Decisões (detalhe em `DECISIONS.md`)

- **E98**: uma só representação do registro de execução, usada por exportação, comparador e interface.
  - Lê só o que foi gravado; o que a versão gravadora não registrava aparece como "não registrado nesta execução".
  - Execuções 0.4.1–0.4.2 sem opções: "a versão X só gravava opções ativas; nenhuma estava ativa".
- **E99**: tabela-resumo mais o registro completo por execução; tabelas reais no DOCX; as páginas compactadas não são carregadas para exportar.
- **E100**: papel da célula, estado de verificação legível, fontes numeradas e proteção contra fórmulas na matriz. A regra E45 não muda.
- **E101–E103**: interface e diagnóstico de palavras funcionais.
- **E104**: heurística v2 com o tipo "mista", que **não** é ocultado pelo filtro de referências.
- **E105**: termos discriminativos como opção explícita, desligada por padrão; nenhum limiar universal.
- **E106**: versão sem migração.
- **E107**: classificação em dois passos com cache, para corrigir a regressão medida.

**Alternativas não destrutivas recusadas**
- Coluna ou índice persistente do tipo de página: exigiria migração e reclassificação.
- IDF como peso da ordenação: mudaria a semântica da pontuação.
- Recalcular diagnósticos de execuções antigas: alteraria o registro histórico.

## 4. Cenários de reprodução (achados da homologação)

Os passos completos para o Windows estão em `HOMOLOGACAO_WINDOWS_v0.4.3.md` §2. O que foi reproduzido no Linux:

1. **0,85 digitado**:
   - O campo guarda o texto em edição separado do número.
   - `0` e `0.` mostram "Valor incompleto… nenhum limiar"; `0.85` e `0,85` são aplicados; colar `0.9` também.
   - O corpo da requisição leva `similaridade_minima: 0.9` (verificado no navegador, `test_fluxo_008`).
   - A estratégia salva com `0,8` volta como `0,8` após recarregar.
2. **53 × 67**: a 0.4.2 gravava antes/depois só quando havia opção ativa. Na 0.4.3, toda execução grava:
   - `filtros`, inclusive vazio;
   - `filtragem` (antes, ocultadas por motivo, depois);
   - a consulta lexical efetiva;
   - a versão da heurística.

   Para v2 (tipos + 0,85) e v3 (sem tipos + 0,85), o comparador deve mostrar:
   - em "Configuração", a linha "Ocultar tipos de página" com o valor de A (os tipos ocultados) e o de B ("desligado");
   - em "Diagnóstico", "Páginas depois das opções" com os dois totais (53 × 67 na homologação).

   As 14 páginas "só em B" da homologação coincidem em número com as 14 que as opções de v2 ocultaram (1 pré-textual e 13 referências). Isso só pôde ser conferido em número, não página a página, porque os dados do PO não estão aqui. Com a heurística v2, os números podem mudar, porque páginas mistas deixam de ser ocultadas; o registro diz a versão usada.

   Cobertura com dados sintéticos:
   - `test_comparador_diferencas_rotuladas_e_agrupadas`: rótulos em português, grupos, valores de A e B;
   - `test_registro_novo_grava_opcoes_desligadas_e_consulta_lexical`;
   - `test_exportacao_usa_registro_da_execucao_e_nao_a_estrategia_atual`.

3. **Conteúdo exportado**: o DOCX e o MD da investigação trazem:
   - a tabela-resumo;
   - para cada execução, as seções Identificação, Consulta, Escopo/corpus/cobertura, Mecanismo e parâmetros, Opções de recuperação, Diagnóstico registrado e Resultados;
   - o aviso de que as contagens não certificam relevância.

   Os testes verificam que mudar a estratégia **depois** da execução não muda a exportação daquela execução. Uma execução feita pela 0.4.2 é exportada com "não registrado nesta execução" (teste cruzado real).
4. **Controle negativo** (corpus sintético, 25 documentos, 3 controles negativos N01–N03):
   - Sem opção: as páginas aparecem, com similaridade de 0,80 a 0,83 (N01: máx. 0,825, mediana 0,806).
   - Com "exigir termo discriminativo": **0 páginas** nos três controles, nas modalidades semântica e híbrida.
   - Com "exigir algum termo" (0.4.1): também 0, mas no caso real da homologação ("desenvolvimento" em 70 de 168 páginas) a 0.4.2 deixava 39 páginas.
   - A frequência na biblioteca de cada termo agora aparece no resumo.

   O caso real com 25 documentos **não foi reproduzido** (o acervo do PO não está aqui).

## 5. Avaliação da recuperação (corpus sintético, modelo e5-small int8, k = 20)

- Corpus: 25 documentos, 45 páginas, 24 consultas (21 positivas, 3 negativas).
- Novos casos: D24 (página mista e continuação), D25 e Q20 (booleana com NOT), Q21 (ambígua).
- Gabarito definido pela engenharia: os rótulos de relevância são da engenharia, **não validados cientificamente**.
- Resultados completos: `docs/carga/008/qualidade-v04{2,3}-e5-small-qint8.json`.

Médias das consultas positivas (0.4.2 → 0.4.3):

| Configuração | P@5 | P@10 | R@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| lexical | 0,152 → 0,152 | 0,086 → 0,086 | 0,333 → 0,333 | 0,527 → 0,527 | 0,357 → 0,357 |
| lexical + ocultar tipos | 0,162 → **0,171** | 0,081 → 0,086 | 0,309 → **0,333** | 0,587 → **0,643** | 0,363 → **0,399** |
| semântico | 0,276 → 0,276 | 0,157 → 0,157 | 0,644 → 0,644 | 0,664 → 0,664 | 0,548 → 0,548 |
| semântico + ocultar | 0,295 → **0,305** | 0,186 → 0,190 | 0,710 → **0,734** | 0,804 → 0,804 | 0,656 → **0,674** |
| híbrido + ocultar | 0,286 → **0,305** | 0,186 → 0,190 | 0,710 → **0,734** | 0,825 → 0,825 | 0,667 → **0,686** |
| semântico + ocultar + discriminativos (só 0.4.3) | 0,295 → 0,210 | 0,186 → 0,114 | 0,710 → 0,420 | 0,804 → 0,690 | 0,656 → 0,462 |
| híbrido + ocultar + discriminativos (só 0.4.3) | 0,286 → 0,238 | 0,186 → 0,129 | 0,710 → 0,465 | 0,825 → 0,786 | 0,667 → 0,522 |

Leitura:
- Sem opções, as duas versões dão resultados idênticos: a ordenação não mudou.
- Com "ocultar tipos", a v2 melhora todas as métricas porque deixa de esconder a página mista D24 p2 (Q19) e continua escondendo a continuação D24 p3.
- Os termos discriminativos eliminam os controles negativos, mas **reduzem muito a revocação** nas consultas positivas: 42% das páginas relevantes ficam no top 10, contra 73%. Por isso a opção é explícita e não vem ligada.
- Na 0.4.2 essa opção não existe, e as linhas "0.4.2" repetem a configuração sem ela.
- A otimização E107 foi conferida: a avaliação repetida depois dela deu métricas e resultados por consulta idênticos.

## 6. Desempenho

**Ambiente**: contêiner Linux x86-64, não o hardware do PO. 10 repetições por operação, servidor real em processo separado, modelo e5-small int8 no processo auxiliar. Arquivos: `docs/carga/008/medicao-25k-v04{2,3}.json`.

### 6.1 25 mil páginas (mediana / p95, ms)

| Operação | 0.4.2 | 0.4.3 |
|---|---|---|
| Listar biblioteca | 139 / 195 | 147 / 234 |
| Busca lexical, palavra comum | 302 / 314 | 311 / 326 |
| Busca lexical booleana | 490 / 500 | 512 / 589 |
| Busca lexical com ocultar tipos | 510 / 1.918 | **479** / 3.288 |
| Estratégia lexical, palavra comum | 1.212 / 1.311 | 1.259 / 1.332 |
| Estratégia lexical com ocultar tipos | 1.478 / 1.569 | **1.404** / 1.471 |
| Estratégia booleana | 1.637 / 1.720 | 1.649 / 2.945 |
| Comparar contagens | 16 / 19 | 15 / 104 |
| Exportar investigação MD | 32 / 43 | 41 / 81 |
| Exportar investigação DOCX | 32 / 33 | 41 / 47 |
| Busca semântica | 106 / 116 | 134 / 145 |
| Busca híbrida | 156 / 225 | 184 / 253 |
| Estratégia semântica | 237 / 254 | 263 / 280 |
| Estratégia híbrida | 1.666 / 1.776 | 1.699 / 3.056 |

Outros números (0.4.2 → 0.4.3):
- Abertura: 0,74 → 0,83 s.
- Pico de memória dos dois processos somados: 972 → 918 MB.
- Memória por processo: principal 312 → 258 MB; auxiliar 501 → 501 MB.
- Memória após exportar: 224 → 224 MB.
- Backup: 15,1 → 15,5 s.
- Primeira consulta semântica com carga do modelo: 1.382 → 1.451 ms.

Achados:
- **Regressão encontrada e corrigida.** A primeira medição da 0.4.3 deu 1.126 ms de mediana para a busca com ocultar tipos, e a classificação a frio de 18.074 páginas levou 9,8 s. A causa: a v2 lia as vizinhas de todas as páginas.
  - Correção E107: só as candidatas leem vizinhas, e o texto só é lido quando falta no cache.
  - Resultado idêntico conferido página a página nas 18.074 páginas e na avaliação.
  - A classificação **a frio** (primeira busca com o filtro depois de abrir o programa) ainda leva 2,6–3,5 s, contra 1,6 s na 0.4.2. Isso aparece no p95 de 3.288 ms. A frio, o acervo sintético tem 10.122 candidatas (todas as páginas 1–15 de cada documento).
- **Custo do diagnóstico de frequência**: cerca de 30 ms a mais por busca semântica ou híbrida, pela contagem de páginas com texto e uma consulta FTS5 por termo.
- **p95 isolados**: os valores de p95 isolados (estratégia booleana, comparar contagens, híbrida) vêm de uma repetição isolada; a mediana não mudou. Não houve investigação de causa; o contêiner é compartilhado.
- **Exportações**: a exportação ficou cerca de 9 ms mais lenta pelo registro completo, e o histórico continua sem carregar as páginas compactadas.

### 6.2 Vetores sintéticos (busca exata int8, sem modelo)

Arquivo: `vetores-sinteticos-v043.json`.

| Trechos | Disco | Busca na biblioteca | Busca em 10% | RSS após buscas | Pico na criação |
|---|---|---|---|---|---|
| 100.000 | 47,5 MB | 32 ms | 4 ms | 313 MB | 503 MB |
| 500.000 | 221 MB | 199 ms | 23 ms | 393 MB | 1.093 MB |

### 6.3 100 mil páginas textuais (`tests/carga/medir_escala.py --paginas 100000`, 0.4.3, sem modelo)

Arquivo: `escala-100k-textual-v043.json`. Acervo sintético de 2.131 PDFs. **Cada operação foi medida uma vez** (o script é o da 006-C; não há p50/p95 nesta escala), e o filtro de tipos não foi medido nela.

| Medida | Resultado |
|---|---|
| Indexação textual | 2.169 s (36 min), 46 páginas/s |
| Memória: repouso / máximo na indexação / pico | 221 / 221 / 285 MB |
| Disco: banco / originais | 966 / 458 MB |
| Durante a indexação (874 amostras): listar / buscar / abrir documento | mediana 613 / 757 / 91 ms; máx. 3,1 / 3,3 / 2,8 s |
| Listar biblioteca / projeto | 623 / 387 ms |
| Busca palavra comum (71.619 páginas) / agrupada / página 20 | 548 / 1.090 / 547 ms |
| Busca frase / booleana | 317 / 615 ms |
| Estratégia (investigação) palavra comum / frase / booleana | 2.700 / 1.675 / 2.259 ms |
| Backup (646 MB) | 26,3 s |

A estratégia com palavra muito comum passa de 2 s com 100 mil páginas. Os resultados guardados continuam limitados a 2.000 por execução, com o total registrado.

### 6.4 Interrupção e recuperação da indexação
Coberta pelos testes automáticos já existentes, todos executados nesta suíte:
- `test_indexacao_interrompida_retoma_sem_duplicar`;
- `test_cancelamento_seguro_e_retomada`;
- `test_pausar_cancelar_retomar_e_recuperar_interrupcao` (semântica);
- `test_06b_tarefa_de_ocr_pausa_retoma_e_sobrevive_ao_reinicio`.

**Não** houve teste de interrupção forçada (encerrar o processo) durante a indexação de 25k ou 100k páginas.

## 7. Estudo de reordenação (*reranking*) — não implementado

**O que seria**: reordenar os primeiros resultados da híbrida ou da semântica com um modelo de pares consulta-trecho (*cross-encoder*) local.

**Por que não nesta versão**
- Exigiria outro modelo e a autorização do pesquisador para baixá-lo.
- Mudaria a semântica da pontuação e a reprodutibilidade das execuções já gravadas, pois o registro precisaria guardar o modelo de reordenação.
- O custo no hardware do PO não foi medido.
- A avaliação atual tem gabarito da engenharia, pequeno demais para mostrar ganho com confiança.

**Pré-requisitos para decidir**
- Gabarito validado pelo PO com consultas reais.
- Escolha de um modelo multilíngue com licença compatível.
- Medição do tempo por par no Ryzen 7 5800H.
- Registro na execução e opção explícita desligada por padrão.

Nenhuma dessas etapas foi feita.

## 8. Testes executados (Linux)

| Execução | Resultado |
|---|---|
| Suíte completa com o extra semântico (`uv run --extra semantica pytest`) | **367 passaram** |
| Navegador real (`-m e2e`, Chrome) | **11 passaram** (inclui 007 e 008 com o modelo real) |
| Ambiente limpo (`uv sync --frozen`, sem o extra), sem rede (`unshare -n`) | **344 passaram, 23 pulados** (os que exigem o extra semântico) |
| Sem Tesseract (binário ocultado) e sem rede, com o extra | **364 passaram, 3 pulados** (OCR real) |
| Scripts do Windows com `pwsh` (incluídos nos 367) | 11 passaram |
| Cruzado real 0.4.2 ↔ 0.4.3 | sem diferenças nas duas direções; exportações MD/DOCX; restauração isolada código 0 |
| Avaliação de qualidade 0.4.2 e 0.4.3 | executada duas vezes na 0.4.3 (antes/depois de E107): idêntica |

Referência da 0.4.2: 349 + 10. Diferença: 16 testes em `test_008.py`, 2 de scripts e 1 de navegador.


## 9. Pacote

- Gerado por `scripts/empacotar.sh` a partir dos arquivos versionados, com a interface compilada.
- O SHA-256 está no arquivo `.sha256` entregue ao lado do ZIP; ele não pode constar deste relatório, que faz parte do próprio pacote.

Conferido no pacote:
- **Conteúdo**: 685 arquivos. Sem modelos (`.onnx`, `.bin`, `safetensors`), sem bancos, sem `.venv`/`node_modules`, sem credenciais e sem PDFs. As imagens são as capturas sintéticas de `docs/capturas`.
- **CLI da 0.4.2**: com o código real da 0.4.2 (`a8c19a6`), `atualizacao verificar` aceita o ZIP (685 arquivos, revisão 0008) e `atualizacao extrair` extrai para `/tmp/inst 043 ação/`.
- **Instalação limpa**: no pacote extraído, `uv sync --frozen --extra semantica`, seguido de `atualizacao conferir` sem rede, com o código novo, numa cópia de dados que a 0.4.2 abriu (`/tmp/cópia dados 042`). Resultado: versão 0.4.3, revisão 0008, FTS5 ok, serviço iniciado e encerrado.
- **Suíte no pacote extraído**, sem rede: 367 passaram.

## 10. Problemas conhecidos e limitações

- Windows, Word e Excel **não testados**.
- Página 17/18 real não verificada.
- A classificação a frio com o filtro de tipos ficou mais lenta que na 0.4.2 (seção 6.1).
- Os termos discriminativos reduzem a revocação; o limite de 5% é fixo (não configurável na interface) e foi escolhido pela engenharia.
- O gabarito da avaliação é da engenharia, sem validação científica.
- Sem teste de interrupção forçada em escala.
- Execuções antigas não ganham os campos novos: nada é recalculado, de propósito.

## 11. Pendências para o PO

1. Homologar no Windows pelo roteiro.
2. Conferir no Word e no Excel.
3. Testar a página 17/18 real.
4. Decidir se o limite dos termos discriminativos deve ser configurável.
5. Aprovar o próximo incremento.
