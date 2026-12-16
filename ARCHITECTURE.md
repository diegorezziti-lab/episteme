# Arquitetura técnica — Episteme v0.1.0

O documento conceitual original está em [docs/especificacao/ARCHITECTURE.md](docs/especificacao/ARCHITECTURE.md). Este arquivo descreve **o que está implementado** e as regras para os próximos incrementos.

## Visão geral

O Episteme é um monólito modular local. Um único processo Python atende a API e os arquivos da interface, e o navegador acessa `http://127.0.0.1:8765`.

```
Navegador (React + PDF.js)  ⇄  FastAPI/Uvicorn (127.0.0.1)  ⇄  SQLite (WAL)
                                        │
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
    aplicacao.py                 FastAPI: rotas da API e entrega da interface
    seguranca.py                 Host, token de sessão, anti-CSRF, CSP
    config.py                    pastas e configuracao.json
    banco.py                     engine SQLite, migrações (Alembic), verificações
    modelos.py                   modelo de dados (SQLAlchemy 2)
    migracoes/versions/          migrações versionadas (0001 = esquema inicial)
    servicos/armazenamento.py    importação de PDF, hash, deduplicação, exclusão
    servicos/backup.py           backup e restauração verificados
    servicos/auditoria.py        eventos sem conteúdo sensível
    api/esquemas.py              validação de entrada e saída (Pydantic)
    static/interface/            interface compilada (gerada; fora do Git, dentro do ZIP)
  tests/                         pytest (unidade e integração) e e2e/ (Playwright)
frontend/
  src/                           React + TypeScript
    estilos/tokens.css           tokens visuais: fonte única de cores dos temas
    componentes/                 Layout (três painéis), VisualizadorPdf, PainelDocumento…
    paginas/                     VisaoGeral, Projetos, ProjetoDetalhe, Biblioteca, DocumentoVisualizar, Configuracoes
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

As tabelas de incrementos futuros (páginas, destaques, consultas, evidências, verificações, matrizes) serão criadas por migrações próprias quando forem usadas, e não antecipadamente.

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
3. se o banco existe e há migração pendente, cria um **backup automático**;
4. aplica as migrações;
5. gera o token, grava `instancia.json` e inicia o Uvicorn;
6. abre o navegador quando o serviço está pronto.

O encerramento acontece pela rota `/api/sistema/encerrar` (botão na interface ou `episteme encerrar`). Se o serviço não responder, o processo é terminado pelo PID.

## Testes

- `backend/tests/` (pytest): segurança, projetos, notas, biblioteca, backup e sistema. Usam pastas temporárias e PDFs sintéticos gerados por `tests/pdf_sintetico.py`.
- `backend/tests/e2e/` (marcador `e2e`): inicia o Episteme como processo real e percorre o fluxo no navegador (Chrome no Linux, Edge no Windows).
- `scripts/verificar_contraste.py`: verifica o contraste WCAG dos tokens visuais.

## Regras para os próximos incrementos

- Toda mudança de esquema passa por uma nova migração Alembic com teste. Nunca editar a migração 0001.
- Nenhuma chamada de rede de saída sem decisão aprovada e sem teste correspondente.
- Cores só pelos tokens de `tokens.css`, nunca valores soltos nos componentes.
- Módulos ainda não implementados aparecem apenas como "Planejado", sem telas.
