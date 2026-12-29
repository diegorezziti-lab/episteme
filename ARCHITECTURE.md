# Arquitetura técnica — Episteme v0.4.0

O documento conceitual original está em [docs/especificacao/ARCHITECTURE.md](docs/especificacao/ARCHITECTURE.md). Este arquivo descreve **o que está implementado** e as regras para os próximos incrementos.

## Visão geral

O Episteme é um monólito modular local. Um único processo Python atende a API e os arquivos da interface, e o navegador acessa `http://127.0.0.1:8765`.

```
Navegador (React + PDF.js)  ⇄  FastAPI/Uvicorn (127.0.0.1)  ⇄  SQLite (WAL)
                                        │
                                        ├─ indexador (thread única: PDFium → páginas → FTS5, gravação em lotes curtos)
                                        ├─ executor de tarefas (thread única: OCR local por página, sob demanda)
                                        ├─ Tesseract (opcional, instalado pelo pesquisador; chamado como subprocesso)
                                        ├─ fila semântica (opcional; thread própria) ⇄ processo auxiliar do modelo
                                        │     (python -m episteme.semantica_processo; stdin/stdout, sem rede; E76)
                                        ├─ originais/ (PDFs somente leitura, nomeados por SHA-256)
                                        ├─ backups/   (.zip com manifesto)
                                        └─ logs/      (sem conteúdo de documentos)
```

Não há contêiner, microsserviço, servidor externo, telemetria nem chamada de rede de saída (exceto a consulta ao Crossref por ação explícita, E30). O OCR roda no próprio computador, com o Tesseract que o pesquisador instalar; o Episteme não baixa programas nem idiomas (E33).

## Estrutura do repositório

```
backend/
  pyproject.toml, uv.lock        dependências fixadas (Python 3.14)
  episteme/
    principal.py                 linha de comando: iniciar, encerrar, abrir, backup, restaurar, diagnostico
    aplicacao.py                 FastAPI: rotas do Incremento A e entrega da interface
    api/rotas_b.py               rotas do Incremento B (indexação, busca, sugestões, coleções, destaques…)
    api/rotas_c.py               rotas da v0.2.1 (paginação editorial, indexação detalhada, coleções, etiquetas, Crossref)
    api/rotas_d.py               v0.3.0 Frente A: OCR, tarefas, fila de indexação, contagens hierárquicas, vínculo em lote,
                                 autorias, revisão de metadados, marcadores
    api/rotas_fichamentos.py     v0.3.0 Frente B: modelos, fichamentos, itens, fontes, versões, reutilização, exportação
    api/rotas_evidencias.py      v0.3.0 Frente C: matrizes, células e fontes, conceitos, argumentos, exportação
    api/listagem.py              listagem de documentos em lote, filtros e possíveis duplicatas
    seguranca.py                 Host, token de sessão, anti-CSRF, CSP
    config.py                    pastas e configuracao.json
    banco.py                     engine SQLite, migrações (Alembic), verificações
    modelos.py                   modelo de dados (SQLAlchemy 2)
    migracoes/versions/          migrações versionadas (0001 = esquema inicial; 0002 = biblioteca científica)
    servicos/armazenamento.py    importação de PDF, hash, deduplicação, exclusão
    servicos/backup.py           backup e restauração verificados
    servicos/extracao.py         texto por página, rótulos editoriais, propriedades e sumário do PDF (pypdfium2)
    servicos/indexador.py        fila de indexação em segundo plano (lotes, cancelamento, retomada)
    servicos/busca.py            tradução segura da consulta para FTS5, trechos e cobertura
    servicos/sugestoes.py        sugestões de metadados com origem; aceitar/rejeitar
    servicos/auditoria.py        eventos sem conteúdo sensível
    api/esquemas.py              validação de entrada e saída (Pydantic)
    static/interface/            interface compilada (gerada; fora do Git, dentro do ZIP)
  tests/                         pytest (unidade e integração) e e2e/ (Playwright)
frontend/
  src/                           React + TypeScript
    estilos/tokens.css           tokens visuais: fonte única de cores dos temas
    componentes/                 Layout (três painéis), VisualizadorPdf, PainelLeitura, PainelDocumento, GerenciarAgrupadores…
    paginas/                     VisaoGeral, Projetos, ProjetoDetalhe, Biblioteca, Busca, DocumentoVisualizar, Configuracoes
scripts/                         instalar/iniciar/encerrar/testar (.cmd + .ps1), atalho, empacotamento
docs/                            relatório, backup, licenças, contraste, especificação, capturas
```

## Modelo de dados (revisão 0001)

| Tabela | Finalidade | Regras |
|---|---|---|
| `projeto` | projetos de pesquisa | tipos fixos (mestrado profissional etc.); pode ser arquivado |
| `nota_projeto` | notas simples por projeto | apagadas junto com o projeto (CASCADE) |
| `arquivo_original` | arquivo físico | chave = SHA-256; caminho relativo à pasta de dados; nº de páginas |
| `documento` | item da biblioteca central | no máximo 1 documento por arquivo (UNIQUE), o que garante a deduplicação |
| `metadado_documento` | metadados bibliográficos | **versionados**: cada edição cria uma linha (`versao` 1, 2…); campos ausentes ficam NULL |
| `projeto_documento` | vínculo N:N | apagado junto com o projeto ou o documento |
| `evento_auditoria` | registro de operações | apenas tipo, entidade e ID; **nunca** títulos ou conteúdo |

### Revisão 0002 (Incremento B)

| Tabela | Finalidade | Regras |
|---|---|---|
| `pagina` | texto **extraído** de uma página física | chave (documento, número); guarda SHA-256 do arquivo, rótulo editorial (se o PDF declarar), `origem` (`camada_texto` ou `ocr`), `estado` (`ok`, `sem_texto`, `problema`), extrator e data; derivado e reconstruível |
| `pagina_fts` | índice FTS5 externo sobre `pagina.texto` | `unicode61 remove_diacritics 2`; mantido por gatilhos de inserção, exclusão e atualização |
| `indexacao` | fila e progresso por documento | `pendente`, `processando`, `concluido`, `erro`, `cancelado`; páginas processadas, sem texto e com problema |
| `metadado_sugerido` | sugestão automática | campo, valor, origem, detalhe, estado (`pendente`, `aceita`, `rejeitada`); só vira metadado aprovado por decisão humana |
| `colecao`, `colecao_documento` | agrupamento virtual | N:N; excluir a coleção não exclui documentos |
| `etiqueta`, `etiqueta_documento` | etiquetas com cor | N:N |
| `destaque` | marcação do pesquisador | projeto (ou biblioteca central), documento, SHA-256, página, cor, trecho, retângulos normalizados |
| `anotacao` | texto autoral | projeto (ou biblioteca central), documento, página e, opcionalmente, destaque |
| `estado_leitura` | última página e zoom por documento | — |
| `projeto.nome_curto` | nome para o seletor | opcional, até 40 caracteres |

A migração 0002 também enfileira, como `pendente`, todos os documentos já existentes. Tabelas de incrementos futuros (consultas, evidências, verificações, matrizes) só serão criadas por migrações próprias quando forem usadas.

### Revisão 0003 (v0.2.1, consolidação da biblioteca)

| Tabela / coluna | Finalidade | Regras |
|---|---|---|
| `pagina.texto_extraido` | texto **bruto** como o PDFium entrega (inclui a marca U+FFFE de hífen de fim de linha) | nunca alterado depois de gravado; base para refazer a normalização |
| `pagina.texto` | texto **normalizado** usado pelo índice FTS5 | gerado de `texto_extraido` pela normalização `n1` (`servicos/normalizacao.py`, DECISIONS E24) |
| `pagina.normalizacao`, `pagina.ajustes` | versão da normalização (`n1` ou `provisoria` durante a extração) e contagem de ajustes por página | uniões de hífen presumidas ficam contadas e aparecem em Detalhes técnicos |
| `pagina_editorial` | paginação editorial cadastrada pelo pesquisador | uma linha por página física: início, fim (página dupla), sem número; rótulos do PDF continuam em `pagina.rotulo`, como "declarados" |
| `destaque.pagina_editorial_inicio/fim` | página editorial registrada no destaque | só por ação do pesquisador; não é preenchida retroativamente |
| `destaque.origem_destaque_id`, `anotacao.origem_anotacao_id` | reutilização no projeto de marcação da biblioteca central | cópia com vínculo à original (E32) |
| `colecao.pai_id` | hierarquia de coleções | sem ciclos; excluir promove as filhas (E27) |
| `significado_cor` | significado das cores de destaque | global; vazio remove |
| `metadado_documento`: `versao_documental`, `issn`, `data_disponibilizacao`, `outros_identificadores` | novos campos bibliográficos | versionados como os demais (E29) |

A migração 0003 marca para reprocessamento (`pendente`, mensagem própria) os documentos cujas páginas ainda não têm normalização. O indexador reextrai essas páginas **no lugar** (atualiza a linha existente), de modo que o texto antigo continua pesquisável até ser substituído; a normalização final roda sobre o documento inteiro ao fim da extração, porque a decisão sobre hífens usa o vocabulário do documento.

### Revisão 0004 (v0.3.0, fichamentos e evidências)

| Tabela / coluna | Finalidade | Regras |
|---|---|---|
| `pagina.variantes` | formas alternativas de palavras hifenizadas no fim da linha (ex.: `psico-logica` quando a união foi presumida) | só para **recuperação** (FTS indexa `texto` e `variantes`); nunca exibidas como texto literal (E34). Bases antigas são completadas quando a fila fica ociosa |
| `metadado_documento.numero_paginas` | total de páginas de livro/tese/relatório | distinto de `paginas` (intervalo de artigo/capítulo); valores existentes não são convertidos, apenas sinalizados (BIB-016) |
| `pagina_ocr` | texto de OCR por página, **separado** do texto do PDF | ferramenta, versão, idioma, parâmetros, confiança média, SHA-256 do arquivo; substitui o texto de busca só em página sem camada de texto (E35) |
| `tarefa` | fila persistente de trabalho (OCR) | estados pendente/processando/pausada/concluída/erro/cancelada; retomada após reinício |
| `preferencia` | preferências persistentes (ex.: indexação pausada) | chave/valor |
| `marcador_documento` | ajustes locais do sumário do PDF e marcadores manuais | o PDF não é alterado |
| `fonte_documental` | localização rastreável de um trecho (documento, SHA-256, página física, página editorial e sua origem, trecho, origem do texto, conferência automática e humana) | criada por item de fichamento, célula, definição ou evidência; cópia em reutilização |
| `modelo_registro` | modelos próprios de fichamento e de matriz | os modelos do sistema ficam em `servicos/modelos_padrao.py` |
| `fichamento`, `fichamento_trecho` | fichamentos (6 modalidades + modelos próprios) e seus itens tipados | `projeto_id` nulo = biblioteca central; `origem_fichamento_id` registra reutilização |
| `registro_versao` | versões anteriores de fichamentos, matrizes, células, conceitos e argumentos | gravado antes de cada alteração |
| `matriz`, `matriz_linha`, `matriz_celula`, `celula_fonte` | matrizes de evidências com colunas tipadas e várias fontes por célula | natureza da célula: documental, autoral ou não informada; célula sem suporte é sinalizada |
| `conceito`, `definicao_conceito`, `relacao_definicao` | banco de conceitos | definições lado a lado; relações declaradas pelo pesquisador; nada é consolidado |
| `argumento`, `argumento_evidencia`, `argumento_nota` | banco de argumentos | evidências favoráveis, contrárias, contextuais e limitadoras; notas separadas; contagens não expressam verdade |

A migração 0004 recria a tabela FTS5 com as colunas `texto` e `variantes`, recria os gatilhos e reconstrói o índice a partir de `pagina` (nenhum texto é reextraído).

### Revisão 0005 (v0.4.0, etapa 006-A: integridade e fontes)

| Tabela / coluna | Finalidade | Regras |
|---|---|---|
| `fonte_documental.conferencia_resultado`, `conferencia_justificativa`, `conferencia_verificacao` | resultado da conferência humana, justificativa e a verificação automática no momento da conferência | conferências da v0.3.0 migram como `confere` (E46) |
| `fonte_documental.versao`, `origem_fonte_id` | versão da fonte (histórico em `registro_versao`, entidade `fonte`) e origem quando reaproveitada | alterar trecho/documento/página invalida a conferência humana |
| `matriz_celula.estado_preenchimento` | `preenchida`, `vazia`, `nao_informado`, `nao_aplicavel` | separado da natureza (E50) |
| `metadado_documento.organizadores`, `editores` | responsáveis "(org.)" e "(ed.)" | separados dos autores |
| `estado_leitura.rotacao`, `rotacoes` | rotação de visualização do documento e por página | o PDF não é alterado (E51) |

A integridade de cada citação é calculada no servidor (`servicos/fontes.integridade`) e devolvida com itens, definições, evidências e células; as rotas de cópia (`GET /api/fontes/{id}/citacao`) e de exportação recusam o modo final com `IntegridadeBloqueada` (409 + `pendencias`) e aceitam `modo=rascunho`.

### Revisão 0006 (v0.4.0, etapa 006-B: Investigação)

| Tabela | Finalidade | Regras |
|---|---|---|
| `investigacao` | investigação de um projeto (questão, objetivo, problema, hipóteses, conceitos, referenciais, observações, protocolo JSON, modelo, estado, arquivada, versão, origem) | edição versionada em `registro_versao` (entidade `investigacao`); reutilização cria cópia com `origem_investigacao_id` |
| `estrategia_busca` | expressão, termos planejados (JSON), escopo (JSON), notas, ordem, versão | edição versionada (entidade `estrategia`); excluir não apaga execuções |
| `execucao_busca` | registro imutável de cada execução: expressão e expressão FTS5, mecanismo, escopo (definição, descrição, documentos resolvidos), cobertura, assinatura do corpus, totais, truncagem, versão, revisão do esquema, duração | `estrategia_id` com `ON DELETE SET NULL`; nome e versão da estratégia gravados (E56) |
| `resultado_execucao` | instantâneo das até 2.000 páginas mais bem pontuadas: documento, SHA-256, título, página física e editorial, origem e estado da página, pontuação, ocorrências, trecho, contexto, trecho sugerido | nunca atualizado |
| `classificacao_resultado` | decisão do pesquisador por (investigação, documento, página) | única por chave; alterações versionadas (entidade `classificacao`); excluído exige justificativa (E58) |
| `investigacao_vinculo` | rastreabilidade de registros derivados (tipo, registro, resultado, execução, estratégia, documento, página) | não apaga o registro ao desvincular (E59) |
| `investigacao_nota` | dúvidas, pendências, notas metodológicas, contrapontos, contradições, lacunas, interpretações alternativas | edição e exclusão versionadas |

Componentes: `servicos/consulta_booleana.py` (analisador recursivo → FTS5, E54), `servicos/investigacao.py` (escopo, assinatura do corpus, mecanismos de busca, execução, trecho sugerido), `api/rotas_investigacao.py` (rotas, área de trabalho, comparação, exportação), `frontend/src/paginas/Investigacao.tsx`. A execução consulta o índice `pagina_fts` existente restrito ao escopo por `json_each`, ordena por bm25 e lê o texto só das páginas guardadas; nada do corpus é carregado inteiro em memória e nenhum texto é duplicado além dos trechos do instantâneo.

**Preparação para busca semântica (§12, E60):** `MecanismoBusca` (`nome`, `rotulo`, `preparar(expressao)`, `executar(s, preparada, ids, limite)` → `RespostaMecanismo` com `PaginaEncontrada`) e o registro `MECANISMOS` (hoje só `lexical`). Um mecanismo semântico ou híbrido futuro seria registrado ali, gravaria seus parâmetros na execução e reaproveitaria resultados, classificação, vínculos, comparação e exportação. Nenhum modelo, embedding, dependência ou controle de interface foi adicionado.

### Revisão 0007 (v0.4.0, etapa 006-C: escala e busca semântica opcional)

| Tabela / coluna | Finalidade |
|---|---|
| `execucao_busca.paginas_compactadas`, `documentos_resultado` | TODAS as páginas encontradas (índice do documento, página, pontuação; 12 bytes por página, zlib). O instantâneo detalhado (`resultado_execucao`) continua limitado às 2.000 primeiras; as demais são montadas sob demanda (E63) |
| `execucao_busca.impressoes` | impressão de cada documento do resultado no momento da execução, para indicar se o texto atual ainda é o mesmo |
| `execucao_busca.parametros` | parâmetros do mecanismo (modelo, revisão, segmentação, quantização, k, fusão, cobertura semântica, limite operacional) |
| `estrategia_busca.mecanismo`, `parametros` | `lexical` (padrão), `semantico` ou `hibrido`; consulta semântica e k |
| `classificacao_resultado.execucao_id` | execução de onde a página foi classificada (páginas fora do instantâneo, E64) |
| `resultado_execucao.recuperacao` | mecanismos que encontraram a página, segmento semântico e similaridade |

### Revisão 0008 (v0.4.0, etapa 006-D: histórico além do instantâneo e formato da citação)

| Tabela / coluna | Finalidade |
|---|---|
| `pagina.impressao` | 16 hex do SHA-256 do texto da página, mantida por evento do ORM em `Pagina.texto` e preenchida pela migração em lotes; permite dizer, página a página, se o texto mudou desde a execução sem guardar o texto (E78) |
| `execucao_busca.paginas_compactadas` (formato v2, `EPC2`) | além de documento, página e pontuação: mecanismos (lexical/semântico), posição do trecho semântico, similaridade e impressão da página; o formato v1 continua legível |
| `resultado_execucao.impressao_pagina`, `preservado_apos_execucao`, `preservado_em`, `texto_igual_ao_da_execucao` | trecho de página fora do instantâneo guardado quando o pesquisador classifica ou vincula; diferencia "preservado na execução", "preservado depois" e "recuperado agora" |
| `fonte_documental.formato_citacao` | decisão do pesquisador entre citação curta e longa (NULL = critério automático; E80) |

### Camadas (006-C, E65)

1. **Permanente** — `episteme.db` (documentos, páginas e textos, metadados, projetos, fontes, anotações, fichamentos, matrizes, conceitos, argumentos, investigações, execuções) e `originais/`. Vai inteiro para o backup. Não depende de nenhum índice nem de modelo.
2. **Recuperação** — FTS5 (`pagina_fts`, no próprio banco, reconstruível pela reindexação) e índice semântico em `<pasta de dados>/indices/semantico/<modelo>/` (`vetores.i8` + `indice.db`), fora do backup e reconstruível. Mecanismos em `servicos/recuperacao.py` (`MecanismoBusca`, `lexical`) e `servicos/semantica.py` (`semantico`, `hibrido`, registrados ao iniciar). Sem modelo, os dois últimos aparecem como indisponíveis e recusam a execução; nada é simulado.
3. **IA** — futura (não iniciada).

### Busca semântica local (006-C, E66–E73)

- **Modelo**: `intfloat/multilingual-e5-small` (ONNX), instalado pelo pesquisador em `%LOCALAPPDATA%\Episteme\modelos\<id>\` com `episteme-modelo.json` (procedência, revisão, licença, SHA-256). `episteme/instalar_modelo.py` é o único código que baixa algo, e só quando executado pelo pesquisador.
- **Execução**: `Codificador` (onnxruntime na CPU, tokenizers, pooling por média, vetores normalizados); núcleos conforme o perfil; carregado sob demanda e retirado da memória após inatividade.
- **Segmentação** (`segmentar`): janelas de palavras por página com sobreposição e segmentos-ponte entre páginas; posições de caractere e resumo SHA-1 de cada trecho.
- **Índice** (`IndiceVetorial`): int8 em arquivo plano só de acréscimo (memmap), metadados em SQLite (conexão compartilhada sob trava), busca exata em blocos com filtro de escopo; recuperação de gravação interrompida na abertura.
- **Fila** (`ServicoSemantico`): thread própria, um documento por vez, lotes do perfil, pausa persistente, cancelamento, espera OCR e indexação de texto por padrão, cede a vez à interface (`Prioridade`), refaz documento cujo texto mudou.
- **Consulta**: k trechos mais próximos → páginas (melhor trecho); híbrido por RRF; trechos recortados do texto atual e conferidos.
- **Rotas**: `api/rotas_semantica.py` (`/api/semantica…`); interface em `componentes/DesempenhoSemantica.tsx` (Configurações) e no editor de estratégia da Investigação.

### Estabilização e recuperação (0.4.1, PROMPT 007, E84–E94)

- **Situação do modelo** (`semantica.situacao_modelo`, `problemas_instalacao`): estados sem dependências / nenhum instalado / instalação incompleta / não selecionado / selecionado ausente / pronto; conferência proporcional (existência e tamanho). `ServicoSemantico.manifesto()` usa o único modelo completo quando não há escolha gravada.
- **Opções de recuperação** (`servicos/filtros_recuperacao.py`): `limpar` (valida), `aplicar` (tipo de página → exigir termo → similaridade mínima; os dois últimos só em páginas encontradas apenas pela semântica) e `diagnostico` (composição da híbrida, similaridade, presença dos termos). Usadas por `busca.buscar` (lexical), `busca_mecanismos.buscar` (semântica/híbrida) e `investigacao.executar`, que grava `filtros`, `filtragem`, `palavras_funcionais` e `diagnostico` em `parametros` (JSON; sem migração).
- **Palavras funcionais** (`servicos/palavras_funcionais.py`) e **tipo de página** (`servicos/tipo_pagina.py`, heurística com cache por impressão da página, calculada na consulta).
- **Comparador** (`api/rotas_investigacao.py`): `/comparar` (contagens pelas listas compactas, diferenças de parâmetros) e `/comparar/grupo` (paginado por documento).
- **XLSX** (`servicos/exportacao.xlsx`): duas passagens (larguras pelo conteúdo, depois alturas), estilo explícito em todas as células, aba "Notas da exportação" quando algo excede os limites do formato.
- **Interface**: `componentes/Recuperacao.tsx` (opções, resumo do diagnóstico, prévia expansível, copiar trecho, tipo de página) reutilizado na Busca e na Investigação.

### Registro das execuções, interface e recuperação (0.4.3, PROMPT 008, E98–E106)

- **Registro de execução** (`servicos/registro_execucao.py`): `secoes(x)` produz as seções rótulo/valor do registro de uma `ExecucaoBusca` só com o que foi gravado nela (`NAO_REGISTRADO` para campos que a versão gravadora não tinha); `diferencas(xa, xb)` compara dois registros e classifica cada diferença em `configuracao`, `corpus` ou `diagnostico`; `resumo_linha` alimenta a tabela-resumo. Usado por `exportar_investigacao` (DOCX/MD), pelo comparador (`/comparar`) e pela API (`registro` em cada execução), que a interface mostra no "Registro técnico da execução". `investigacao.executar` grava `registro: 2`, `filtros` (inclusive vazio), `filtragem`, `consulta_lexical` e `heuristica_tipo_pagina`.
- **Exportação** (`servicos/exportacao.py`): blocos novos `subsubsecao`, `campos` (pares rótulo/valor) e `grade` (tabela real do Word em DOCX; tabela em MD). XLSX: estilos com `quotePrefix` para textos que começam com `= + - @` (células continuam `inlineStr`, nunca fórmula).
- **Tipo de página v2** (`servicos/tipo_pagina.py`, `VERSAO_REGRAS = 2`): `classificar(texto, numero, anterior, seguinte, tipo_anterior)`; `classificar_paginas` lê também as páginas vizinhas (n−2, n−1, n+1) num único lote e guarda o resultado em cache por (id, impressões da página e das vizinhas, versão). Tipos: `referencias`, `pre_textual`, `mista` (não ocultável), `corpo`.
- **Termos discriminativos** (`filtros_recuperacao.frequencia_corpus/discriminativos`): frequência documental de cada termo no índice FTS5 da biblioteca; opção `termos_discriminativos` aplicada depois do tipo e do "exigir termo", antes da similaridade mínima.
- **Interface**: `CampoSimilaridade` (texto × número confirmado), `PreviaTrecho` com medição de transbordamento, `BotaoCopiar` com estado de falha; comparador agrupado por tipo de diferença.

### Consolidação (006-D, E76–E82)

- **Processo auxiliar do modelo** (`semantica.CodificadorProcesso` ↔ `episteme/semantica_processo.py`): o `Codificador` roda num processo filho aberto sob demanda; protocolo de quadros (4 bytes de tamanho + cabeçalho JSON, depois N×D float32). Liberar o modelo encerra o processo e devolve a memória. Morte do processo → `ErroModelo` (409) e `falha_modelo` no serviço; a fila espera o pesquisador ("Tentar novamente" = `retomar`).
- **Autoverificação** (`semantica.autoverificar`): sondas sintéticas comparadas com `servicos/referencia_semantica.json` (fp32, por `repositório@revisão`), cosseno mínimo 0,98; reprovada → semântica indisponível com recomendação da fp32.
- **Busca rápida por mecanismo** (`servicos/busca_mecanismos.py`): `/api/busca` com `mecanismo` = `semantico`/`hibrido` usa os mesmos mecanismos da Investigação sobre o escopo da tela; `lexical` continua em `busca.buscar` sem mudança.
- **Histórico além do instantâneo**: `recuperacao.compactar/descompactar_detalhes` (v2), `investigacao.montar_fora_do_instantaneo` (comparação por página, trecho semântico reconstruído do texto atual quando a página não mudou) e `investigacao.preservar_resultado`.
- **Citação**: `abnt.formato_citacao` (curta ≤ 200, longa ≥ 320, limítrofe entre os dois, decisão do pesquisador prevalece); `fontes.registrar_formato` versiona sem invalidar a conferência.

### Indexação sem travar a interface (SIS-002, v0.3.0)

Causa medida: a extração e a normalização de um documento rodavam dentro de uma única transação de escrita longa, e a busca contava ocorrências em Python palavra a palavra. Correção: a extração grava em lotes curtos (`_gravar_lote`), sem transação aberta durante o PDFium; a normalização também grava em lotes; `Prioridade` + `MiddlewarePrioridade` fazem o trabalho de fundo ceder a vez sempre que há uma requisição da interface em andamento (folga de 20 ms, espera máxima de 0,5 s); a contagem de ocorrências usa expressões regulares compiladas. A pausa da indexação é persistente (`preferencia`), e a fila (`/api/indexacao/fila`) mostra o documento atual, páginas processadas, pendentes e erros, sem percentuais estimados. Medições em `docs/carga/`.

### OCR local (BIB-009, v0.3.0)

`servicos/ocr.py` localiza o Tesseract (caminho configurado, PATH, pastas padrão do Windows), confere versão e idiomas (`por`, `eng`), renderiza a página com o PDFium (300 dpi, tons de cinza) e chama `tesseract … tsv` como subprocesso (sem shell, sem janela, tempo-limite de 180 s, 2 threads). `servicos/tarefas.py` executa a tarefa página a página em transações curtas, com pausa, retomada, cancelamento e falha isolada por página. O texto fica em `pagina_ocr`; só nas páginas sem camada de texto ele passa a ser o texto pesquisável (`pagina.origem = ocr`). Nada é executado na inicialização nem automaticamente sobre a biblioteca.

### Fontes, conferência de citações e ABNT (v0.3.0)

`servicos/fontes.py` confere o trecho com o texto do documento, em níveis: literal no texto bruto → `localizada`; no texto normalizado → `localizada_normalizada`; só com tolerância (espaços, hifenização, acentos), atravessando páginas ou em outra página → `ambigua`; página de OCR → `ocr`; senão `nao_localizada`. A conferência humana é registrada à parte e é desfeita se o texto mudar. `servicos/abnt.py` monta referência e chamada só com metadados aprovados; elementos ausentes são omitidos e listados como pendências; a página editorial só entra na chamada quando confirmada (paginação do pesquisador ou confirmação no trecho). `servicos/autores.py` estrutura nomes (sobrenome, prenomes, partículas, institucionais) e compara listas em classes (idêntica, apresentação, ordem, faltam, extras, diferente, informação insuficiente).

### Exportação (v0.3.0)

`servicos/exportacao.py` gera DOCX e XLSX escrevendo o OOXML diretamente (sem dependência nova) e Markdown. Fichamentos e bancos → DOCX/Markdown (citações longas com recuo ABNT); matrizes → XLSX com abas da matriz, rastreabilidade (fonte de cada célula) e referências. Referências incompletas saem marcadas.

### Interface (v0.3.0)

Novas telas: Fichamentos (`#/fichamentos[/id]`), Evidências (`#/evidencias/matrizes|conceitos|argumentos`), Revisão de metadados (`#/revisao`). Componentes: `FonteInfo` (página física e editorial com origem, origem do texto, conferência), `SeletorFonte`, `NovoFichamento` (a partir da seleção no visualizador ou de um destaque), `FilaTrabalho` (rodapé), `PainelOcr` (aba técnica), `ImportarDestino` e `VincularProjetoLote`. Menu recolhível em modo ícones; lateral da biblioteca redimensionável e com pesquisa.

### Interface (v0.4.0, etapa 006-A)

`componentes/Integridade.tsx`: `SeloIntegridade`, `AvisoIntegridade`, `ConferenciaHumana` e `BotaoExportar` (baixa por `fetch`; em 409 mostra as pendências e oferece o rascunho). `SeletorFonte` com abas (nova fonte, fonte registrada, destaque/anotação). Formulários seguem o padrão `.grade-form` (rótulo acima), `.linha-campos` (campos curtos lado a lado, com quebra) e `label.campo > span` (rótulo embutido); o `Modal` tem corpo rolável e ações fixas. Visualizador converte destaques entre a orientação original e a exibida (`paraExibicao`/`paraOriginal`).

### Busca (v0.2.1)

`servicos/busca.py` traduz a consulta em itens (`expressao` entre aspas ou `palavra`), monta a expressão FTS5 sempre com termos entre aspas (E17) e conta ocorrências e intervalos de realce com as mesmas regras de palavra do tokenizador (E25). A resposta traz modo, totais de documentos, páginas e ocorrências, ocorrências por página e, opcionalmente, grupos por documento. O visualizador aplica a mesma regra à camada de texto do PDF.js da página inteira, juntando trechos e hifenizações de fim de linha.

### Atualização por ZIP (SIS-001)

`servicos/atualizacao.py` + `episteme atualizacao verificar|extrair|conferir` + `scripts/atualizar.ps1`. O pacote gerado por `scripts/empacotar.sh` contém `MANIFESTO.json` com o SHA-256 de cada arquivo. Ver DECISIONS E31 e `docs/ATUALIZACAO_v0.2.1.md`.

### Tipos de texto distinguidos (PROMPT 003, item 7)

| Tipo | Onde fica | Como é identificado |
|---|---|---|
| Texto original | o PDF em `originais/` | imutável, SHA-256 |
| Texto extraído (bruto) | `pagina.texto_extraido` | `origem = camada_texto`, extrator e data |
| Texto normalizado | `pagina.texto` | `normalizacao = n1`; ajustes contados em `pagina.ajustes` |
| Texto de OCR | `pagina_ocr.texto` (e `pagina.texto` só em página sem camada de texto) | `origem = ocr`, ferramenta, versão, idioma, confiança média; v0.3.0 |
| Forma alternativa de hifenização | `pagina.variantes` | só para recuperação; a busca avisa "encontrada por forma alternativa" |
| Citação direta em fichamento | `fonte_documental.trecho` | conferência automática (níveis) e conferência humana separadas |
| Redação do pesquisador | `fichamento_trecho.texto` (paráfrase, síntese, interpretação, comentário, hipótese, questão) | tipada; nunca tratada como texto do documento |
| Trecho destacado | `destaque.trecho` | cópia do que a camada de texto forneceu na seleção, com página e posição |
| Anotação do pesquisador | `anotacao.texto` | sempre autoral; rotulada "Anotação" na interface |
| Metadado sugerido | `metadado_sugerido` | origem e detalhe (ex.: "Texto extraído da página 1") |
| Metadado aprovado | `metadado_documento` | versionado; `origem` = `manual` ou `sugestao_aceita` |

### Distinções de integridade científica previstas (PROMPT 002, item 4)

Quando as evidências e verificações forem implementadas (Incrementos C e D), cada dimensão abaixo será um **registro separado**, com origem (regra determinística, sugestão de IA ou pessoa), data e versão do documento. Nenhuma dimensão será inferida a partir de outra:

| Dimensão | Como será registrada | Implica outra? |
|---|---|---|
| Existência bibliográfica | verificação de identificador/metadado (P1: bases externas autorizadas) | não |
| Localização documental | documento, versão, página física/editorial, posição | não |
| Correspondência literal | comparação determinística do trecho com o original, após normalizações documentadas | **não** implica sustentação nem aprovação |
| Sustentação semântica | sustentada / parcial / contradita / insuficiente (sugestão falível ou humana) | não |
| Adequação contextual | população, período, delineamento, rastreio × diagnóstico | não |
| Qualidade metodológica | instrumento específico por delineamento, revisão humana | não |
| Aprovação humana | ato explícito registrado, por versão; não se transfere entre versões | não |

O Incremento A já prepara essa base: originais imutáveis identificados por hash (localização estável), metadados versionados e um registro de auditoria.

## Segurança implementada

- O servidor escuta **apenas em 127.0.0.1**. Um teste confirma que a porta não responde pelo IP de rede.
- O cabeçalho `Host` precisa ser `127.0.0.1:<porta>` ou `localhost:<porta>` (proteção contra *DNS rebinding*).
- Há um **token de sessão** aleatório por execução. O atalho abre `/entrar?t=<token>`, que grava um cookie `HttpOnly` e `SameSite=Strict`, e toda rota `/api` exige esse cookie. O token fica em `%LOCALAPPDATA%\Episteme\execucao\instancia.json`, uma pasta do próprio usuário.
- Requisições que alteram dados exigem o cabeçalho `X-Episteme: 1`, e o `Origin`, quando presente, precisa ser local. Não há CORS.
- Cabeçalhos: CSP `default-src 'self'` (sem `unsafe-eval`), `nosniff`, `X-Frame-Options: DENY`, `no-referrer`, `Cache-Control: no-store` na API.
- A documentação automática da API (`/docs`, `/openapi.json`) está desativada.
- Na importação, o PDF precisa ter a assinatura `%PDF-` e abrir no PDFium. O limite é de 200 MB por arquivo e 100 arquivos por lote. O nome é saneado (sem diretórios nem caracteres de controle) e serve apenas para exibição: o arquivo em disco recebe o nome do hash.
- No PDF.js, XFA fica desativado e os recursos (fontes, cmaps, wasm) são servidos localmente.
- O log de acesso do Uvicorn está desativado, porque a URL de entrada contém o token.

## Execução

`episteme iniciar`:

1. cria as pastas;
2. se já houver uma instância respondendo, apenas abre o navegador;
3. verifica se o SQLite oferece FTS5 (sem ele, para sem alterar os dados);
4. `preparar()`: se o banco existe e há migração pendente, cria um **backup automático**; aplica as migrações; remove originais órfãos (TEC-002);
5. gera o token, grava `instancia.json` e inicia o Uvicorn;
6. ao iniciar o serviço, o indexador devolve à fila o que estava `processando` e começa a trabalhar;
7. abre o navegador quando o serviço está pronto.

O encerramento acontece pela rota `/api/sistema/encerrar` (botão na interface ou `episteme encerrar`). Se o serviço não responder, o processo é terminado pelo PID.

## Testes

- `backend/tests/` (pytest): segurança, projetos, notas, biblioteca, backup, sistema, estabilização (TEC), indexação, busca, organização (sugestões, coleções, destaques, anotações), migração entre versões, normalização, busca exata, paginação editorial, biblioteca v0.2.1 (inclusive 500 registros, 30 coleções e 100 etiquetas), atualização por ZIP e ciclos de reinício do serviço. Usam pastas temporárias e PDFs sintéticos gerados por `tests/pdf_sintetico.py` (que também gera rótulos de página, propriedades e sumário). Nos testes, a fila de indexação é processada de forma síncrona; um teste cobre a thread real.
- `backend/tests/e2e/` (marcador `e2e`): inicia o Episteme como processo real e percorre o fluxo no navegador (Chrome no Linux, Edge no Windows).
- `backend/tests/test_v030.py`: testes 1–22 do PROMPT 005 (OCR real quando o Tesseract com `por` está instalado; senão os dois testes de OCR real são pulados e o restante roda). `backend/tests/corpus_sintetico.py` gera livros, artigos em duas colunas, páginas só com imagem e PDFs sem texto. `backend/tests/carga/medir_carga.py` é o teste de carga (≈25 PDFs, > 5.500 páginas).
- `backend/tests/test_006a.py` … `test_006d.py`: etapas da v0.4.0. O `test_006d` inclui um processo com as bibliotecas opcionais bloqueadas, falhas do processo do modelo, exportações validadas como pacotes OOXML e OCR real de página invertida (pulado sem Tesseract). `tests/carga/cruzado_v030_v040.py` é o teste cruzado com o código real da v0.3.0.
- `scripts/verificar_contraste.py`: verifica o contraste WCAG dos tokens visuais.

## Regras para os próximos incrementos

- Toda mudança de esquema passa por uma nova migração Alembic com teste. Nunca editar migrações publicadas (0001 a 0008).
- Nenhuma chamada de rede de saída sem decisão aprovada e sem teste correspondente. A única existente é a consulta ao Crossref (E30), só por ação explícita.
- Cores só pelos tokens de `tokens.css`, nunca valores soltos nos componentes.
- Módulos ainda não implementados aparecem apenas como "Planejado", sem telas.
- Toda chamada ao PDFium passa por `extracao.TRAVA_PDFIUM`.
- O conteúdo dos documentos é dado: nunca é interpretado como instrução, e a consulta de busca nunca chega crua ao FTS5.
