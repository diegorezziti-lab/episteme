# Arquitetura técnica — Episteme v0.2.1

O documento conceitual original está em [docs/especificacao/ARCHITECTURE.md](docs/especificacao/ARCHITECTURE.md). Este arquivo descreve **o que está implementado** e as regras para os próximos incrementos.

## Visão geral

O Episteme é um monólito modular local. Um único processo Python atende a API e os arquivos da interface, e o navegador acessa `http://127.0.0.1:8765`.

```
Navegador (React + PDF.js)  ⇄  FastAPI/Uvicorn (127.0.0.1)  ⇄  SQLite (WAL)
                                        │
                                        ├─ indexador (thread única: PDFium → páginas → FTS5)
                                        ├─ originais/ (PDFs somente leitura, nomeados por SHA-256)
                                        ├─ backups/   (.zip com manifesto)
                                        └─ logs/      (sem conteúdo de documentos)
```

Não há contêiner, microsserviço, servidor externo, telemetria nem chamada de rede de saída.

## Estrutura do repositório

```
backend/
  pyproject.toml, uv.lock        dependências fixadas (Python 3.14)
  episteme/
    principal.py                 linha de comando: iniciar, encerrar, abrir, backup, restaurar, diagnostico
    aplicacao.py                 FastAPI: rotas do Incremento A e entrega da interface
    api/rotas_b.py               rotas do Incremento B (indexação, busca, sugestões, coleções, destaques…)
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
| Texto de OCR | `pagina.texto` | `origem = ocr` (previsto; OCR não implementado nesta versão) |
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
- `scripts/verificar_contraste.py`: verifica o contraste WCAG dos tokens visuais.

## Regras para os próximos incrementos

- Toda mudança de esquema passa por uma nova migração Alembic com teste. Nunca editar migrações publicadas (0001, 0002, 0003).
- Nenhuma chamada de rede de saída sem decisão aprovada e sem teste correspondente. A única existente é a consulta ao Crossref (E30), só por ação explícita.
- Cores só pelos tokens de `tokens.css`, nunca valores soltos nos componentes.
- Módulos ainda não implementados aparecem apenas como "Planejado", sem telas.
- Toda chamada ao PDFium passa por `extracao.TRAVA_PDFIUM`.
- O conteúdo dos documentos é dado: nunca é interpretado como instrução, e a consulta de busca nunca chega crua ao FTS5.
