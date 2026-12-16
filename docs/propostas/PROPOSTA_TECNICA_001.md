# Episteme — Proposta técnica 001: avaliação e plano do primeiro incremento

Resposta ao PROMPT_001 · 16/12/2026 · Engenharia: Claude · Estado: **aguardando aprovação do Product Owner**

Nenhum código de produção foi escrito e nenhuma dependência foi instalada. Nenhum teste de software foi executado, porque ainda não há software. Todas as afirmações sobre desempenho são hipóteses a medir.

**Convenção de rótulos usada neste documento**

- **[Verificado]**: conferido nesta data em fonte primária (PyPI, registro npm, nodejs.org, documentação oficial). As fontes estão no final.
- **[Fonte secundária]**: obtido em página de terceiros; precisa ser reconferido na fonte oficial antes do uso.
- **[Hipótese]**: julgamento de engenharia ainda não testado.
- **[Decisão PO]**: exige aprovação do Diego.

---

## Resumo executivo

1. Recomendo manter a stack candidata (D15), com dois ajustes: **pypdfium2** no lugar de PyMuPDF para extrair texto de PDF (PyMuPDF é AGPL) e um **adaptador de IA local via HTTP em loopback**, que funciona com Ollama ou com o servidor do llama.cpp, evitando dependência de um único fornecedor.
2. O **Incremento A (Fundação)** entrega: instalação e inicialização no Windows, interface local no navegador, projetos com notas simples, biblioteca central que guarda PDFs originais com hash e deduplicação, metadados manuais editáveis e backup/restauração testados. Não contém IA, extração de texto, busca, visualizador nem exportação.
3. A IA entra só no Incremento C, depois de um **teste de bancada no seu notebook** com dois ou três modelos compactos. Nenhum número de velocidade ou qualidade será prometido antes dessa medição.
4. A verificação de citações será **determinística** (comparação textual com o trecho original, página e ID reais). A IA nunca gera referências: elas são montadas a partir dos registros do banco.
5. Há sete decisões que precisam do seu aval (seção 8). A mais urgente é a **criação de um repositório Git privado** para guardar o código.

---

## 1. Compreensão do fluxo MVP e dos limites

### Fluxo MVP (alvo da entrega utilizável, ao fim de A–D)

Criar projeto → importar PDF → revisar metadados → buscar termo e abrir a página → destacar e anotar → perguntar sobre um corpus selecionado → conferir a fonte no painel direito → aprovar evidência → registrar fichamento e célula de matriz vinculada → copiar citação/referência ABNT para o Word.

O Word continua sendo o editor. O Episteme organiza, recupera, verifica e exporta.

### Limites científicos que a engenharia deve garantir por código, não por instrução ao modelo

- A IA não é fonte. Referências, DOI, páginas e autores vêm sempre de registros do banco. O texto do modelo nunca é gravado como metadado.
- Citação literal só é aceita se o trecho existir no documento citado, na página citada, após normalizações documentadas.
- Afirmações sem sustentação aparecem em seção separada, com advertência, e não podem ser exportadas como citação validada.
- Estados V0–V4 representam etapas de verificação, não qualidade da evidência. Aprovação humana é registrada com data e nunca é simulada.
- Conteúdo importado é dado, nunca instrução.
- Estatística (P2) será sempre cálculo por biblioteca, com script reproduzível.

### Limites de privacidade

- Serviço acessível somente em 127.0.0.1; nenhuma chamada externa no MVP (a descoberta bibliográfica externa é P1).
- Somente dados públicos ou sintéticos no MVP. Nenhum prontuário, entrevista ou dado institucional restrito no repositório nem nos testes.
- Criptografia em repouso, controle de retenção e isolamento de dados empíricos (D16) serão revisados antes de qualquer uso com dados sensíveis.

### Simplificações que proponho (sem eliminar requisitos do horizonte)

- **Uma só fonte de verdade de busca no MVP: texto completo (SQLite FTS5).** Busca semântica (embeddings) só entra se um teste com gabarito mostrar ganho de recuperação mensurável.
- **Esquema de banco cresce por incremento.** Cada tabela é criada na migração do incremento que a usa, em vez de criar agora as ~18 entidades do ARCHITECTURE.md vazias.
- **Interface do Incremento A com tema claro apenas**, já usando tokens de cor da paleta aprovada; tema escuro, abas, tela dividida e paleta de comandos entram quando houver conteúdo que justifique.
- **Módulos futuros (Investigação, Evidências, Laboratório, Auditoria)** aparecem no menu desabilitados com o rótulo "Planejado", sem telas falsas. Alternativa: omiti-los. [Decisão PO, de baixo impacto]

---

## 2. Arquitetura mínima recomendada

### Visão geral

Um **monólito modular local**: um único processo Python serve a API e os arquivos estáticos da interface. O navegador do Windows acessa `http://127.0.0.1:<porta>`. Sem contêiner, sem microsserviços, sem servidor externo.

```
Navegador (React)  ⇄  FastAPI (127.0.0.1)  ⇄  SQLite (+FTS5)
                               │
                               ├─ pasta de originais (somente leitura, por hash)
                               ├─ backups (.zip com manifesto)
                               └─ [Incremento C] adaptador IA → Ollama ou llama-server em 127.0.0.1
```

Módulos internos do backend (pacotes Python, não serviços): `dominio` (projetos, documentos, evidências), `persistencia`, `importacao`, `busca`, `ia` (adaptador), `verificacao` (regras determinísticas), `exportacao`, `backup`, `api`.

### Stack proposta, versões e licenças

Versões atuais conferidas hoje; serão **fixadas** (lockfile) no início do Incremento A.

| Componente | Escolha | Versão atual | Licença | Observação |
|---|---|---|---|---|
| Gerenciador Python | uv | 0.13.15 | MIT ou Apache-2.0 | Instala o próprio Python e fixa dependências; um instalador a menos para você. [Verificado] |
| Python | CPython 3.14 | 3.14.x (3.15.3 é de 08/12/2026) | PSF | Prefiro 3.14 a 3.15 por maturidade do ecossistema; wheels Windows de pydantic-core, rapidfuzz e SQLAlchemy existem para 3.14. [Verificado] |
| API | FastAPI + Uvicorn | 0.168.1 / 0.57.0 | MIT / BSD-3 | [Verificado] |
| Validação | Pydantic | 2.14.4 | MIT | [Verificado] |
| Banco | SQLite (módulo `sqlite3`) + FTS5 | embutido | Domínio público | Disponibilidade de FTS5 no Python Windows será checada por teste automático na inicialização. [Hipótese] |
| ORM e migrações | SQLAlchemy + Alembic | 2.1.10 / 1.20.1 | MIT | Migrações versionadas e testadas. [Verificado] |
| Extração de PDF | **pypdfium2** | 5.15.2 | Apache-2.0 / BSD-3 | Usa o PDFium (motor do Chrome). Fornece texto por página com posições. [Verificado] |
| Rótulos de página PDF | pypdf (auxiliar) | 7.4.0 | BSD-3 | Para ler numeração editorial quando o PDF a declara. [Verificado] |
| DOCX / RIS / BibTeX (Inc. B) | python-docx, rispy, bibtexparser | 1.2.0 / 0.10.0 / 2.1.0 | MIT | [Verificado] |
| Excel (Inc. D) | openpyxl | 3.1.5 | MIT | [Verificado] |
| Comparação aproximada (Inc. C) | rapidfuzz | 3.14.7 | MIT | Só para sugerir "possível correspondência", nunca para validar. [Verificado] |
| Interface | React + TypeScript + Vite | 19.3.1 / 7.0.2 / 8.4.4 | MIT / Apache-2.0 / MIT | [Verificado] |
| Painéis redimensionáveis | react-resizable-panels | 4.27.4 | MIT | [Verificado] |
| Visualizador PDF (Inc. B) | PDF.js (pdfjs-dist) | 6.5.438 | Apache-2.0 | [Verificado] |
| Node.js (apenas para compilar a interface) | Node 26 LTS | 26.15.0 (07/12/2026) | MIT | Não é usado em tempo de execução. [Verificado] |
| Testes | pytest, Vitest, Playwright | 9.2.0 / 5.1.2 / 1.66.0 | MIT / MIT / Apache-2.0 | [Verificado] |
| OCR (Inc. B, opcional) | Tesseract 5.5.3 (instalador UB Mannheim, 24/07/2026) + pytesseract | 5.5.3 / 0.3.13 | Apache-2.0 | Instalação separada e opcional. [Verificado: versão; licença do Tesseract Apache-2.0 conforme projeto] |
| IA local (Inc. C) | Ollama **ou** llama.cpp (`llama-server`) | — | MIT | Ambos expõem API HTTP local; o Episteme fala com qualquer um pelo mesmo adaptador. |

### Alternativas consideradas, somente onde importam

- **PyMuPDF** extrai PDF muito bem, mas é **AGPL-3.0 ou licença comercial** [Verificado]. Para uso pessoal não há problema prático, mas obrigaria todo o Episteme a ser AGPL se um dia for distribuído. pypdfium2 evita esse risco. Se a qualidade de extração do pypdfium2 se mostrar insuficiente nos testes do Incremento B, volto com dados para discutir.
- **OCRmyPDF** (MPL-2.0) é ótimo, mas no Windows depende do Ghostscript (AGPL) e de mais instalações. Para o MVP, Tesseract direto por página é mais simples.
- **HTMX com páginas geradas no servidor** seria mais simples que React no início, mas os requisitos de interface (três painéis, visualizador com destaques, matrizes, abas, tela dividida) favorecem React no horizonte. Mantenho React.
- **Ollama vs. llama.cpp**: Ollama é mais simples de instalar e gerenciar modelos; llama.cpp é mais portátil e sem serviços extras. Ollama tem recursos de nuvem opcionais e atualização automática: o Episteme exigirá `OLLAMA_NO_CLOUD=1` e verificará que o endereço configurado é loopback. [Verificado na documentação do Ollama] Recomendo Ollama como padrão. [Decisão PO]

### Compatibilidade Windows

- Todas as bibliotecas Python listadas publicam wheels para Windows 64 bits ou são Python puro [Verificado no PyPI]. Nenhuma exige compilador.
- Riscos Windows conhecidos e tratamento previsto: caminhos longos (originais salvos com nome curto por hash), antivírus bloqueando arquivos recém-gravados (tentativas com espera curta), e **pastas sincronizadas pelo OneDrive**, que podem corromper SQLite em uso. Por isso a pasta de dados padrão fica fora do OneDrive. [Hipótese de risco; testes no seu Windows confirmarão]
- O GTX 1650 tem capacidade de computação CUDA 7.5, dentro do suportado pelo Ollama (mínimo 5.0, driver ≥ 550). [Verificado na documentação; o modelo GTX 1650 Ti aparece listado nominalmente, o GTX 1650 comum deve ser confirmado no seu driver]

### Segurança do serviço local (Incremento A)

- Vinculação exclusiva a 127.0.0.1 e porta fixa configurável.
- Verificação do cabeçalho `Host` (impede ataques de *DNS rebinding*), sem CORS, e verificação de `Origin` em toda requisição que altera dados.
- **Token de sessão local**: o atalho de inicialização gera um token aleatório e abre o navegador já autenticado (cookie `HttpOnly`, `SameSite=Strict`). Outros sites ou outros usuários do computador não conseguem usar a API. É pouca complexidade para um ganho real.
- Cabeçalho *Content-Security-Policy* restritivo; fontes e ícones empacotados localmente, sem CDN.
- Nenhuma conexão de saída no backend; um teste automático falha se o código tentar abrir conexão para endereço não-loopback.
- Logs de diagnóstico sem conteúdo de documentos nem títulos (somente IDs, tamanhos, tempos e erros).

---

## 3. Modelo de dados, arquivos, migrações e backup

### Princípios

- IDs estáveis (UUID em texto). Datas em UTC ISO-8601.
- Original nunca é alterado: armazenado por **SHA-256**, marcado como somente leitura.
- Deduplicação pelo hash: importar o mesmo arquivo de novo cria um novo vínculo, não uma nova cópia.
- Metadado ausente fica **nulo** e aparece em branco; nunca preenchido por suposição.
- Página física (índice no PDF, começando em 1) separada da página editorial (rótulo impresso, quando conhecido).
- Exclusão com integridade referencial: não se apaga documento que tenha anotações ou evidências sem confirmação explícita; o original só sai do disco quando nenhum registro o referencia.

### Tabelas do Incremento A

| Tabela | Campos principais |
|---|---|
| `projeto` | id, titulo, tipo (mestrado profissional, artigo, livre…), descricao, criado_em, atualizado_em, arquivado |
| `nota_projeto` | id, projeto_id, titulo, corpo (texto simples/Markdown), criado_em, atualizado_em |
| `arquivo_original` | sha256 (chave), tamanho, tipo_mime, nome_original, caminho_relativo, importado_em |
| `documento` | id, arquivo_sha256 (nulo para registros só bibliográficos, Inc. B), tipo_documento, criado_em |
| `metadado_documento` | documento_id, versao, titulo, autores (lista estruturada), ano, edicao, idioma, doi, isbn, periodico, volume, numero, paginas, editora, local, url, origem_do_metadado (manual/arquivo/externo), editado_em |
| `projeto_documento` | projeto_id, documento_id, adicionado_em |
| `evento_auditoria` | id, momento, tipo, entidade, entidade_id, resumo sem conteúdo sensível |

Metadados são versionados (nova linha a cada edição), o que já cumpre "versionar metadados".

### Tabelas por incremento posterior (criadas só quando usadas)

- **B**: `pagina` (documento, número físico, rótulo editorial, texto extraído, origem: camada de texto/OCR/ilegível), índice FTS5 por página, `colecao`, `etiqueta`, `destaque` (projeto, documento, página, retângulos, trecho, cor) e `anotacao`.
- **C**: `consulta` (QueryRun: pergunta, corpus selecionado com IDs e versões, modelo, configuração, data), `trecho_recuperado`, `afirmacao` (Claim, com classificação: evidência direta, paráfrase, síntese, interpretação, inferência, hipótese), `afirmacao_evidencia` (sustenta/contradiz/contextualiza), `verificacao` (estado V0–V4, regra aplicada, resultado), `decisao_humana`.
- **D**: `evidencia` (versão, trecho, localização), `fichamento`, `matriz`, `coluna_matriz`, `celula_matriz` (com valor "não localizado" distinto de "não aplicável" e vínculo à evidência).

### Estratégia de arquivos

Pasta de dados padrão: `%LOCALAPPDATA%\Episteme\` (fora do OneDrive), configurável. [Decisão PO]

```
Episteme\
  episteme.db            banco SQLite (modo WAL)
  originais\ab\abcd…ef.pdf   originais por hash, somente leitura
  indices\               reconstruíveis a partir do banco e dos originais
  backups\               padrão; você pode escolher outra pasta ou disco externo
  logs\                  diagnóstico sem conteúdo sensível
```

### Migrações

- Alembic, com uma migração por mudança de esquema, revisada e testada.
- Antes de aplicar qualquer migração, o Episteme cria automaticamente um backup.
- Teste automático: criar banco na versão anterior com dados sintéticos, migrar, verificar dados e vínculos.

### Backup e restauração

- **Backup**: cópia consistente do banco pela API de backup do SQLite (funciona com o programa aberto) + cópia dos originais + `manifesto.json` (versão do esquema, versão do Episteme, data, SHA-256 de cada arquivo) → um único `.zip` com data no nome.
- **Restauração**: sempre para uma pasta nova (nunca sobrescreve os dados atuais), confere todos os hashes do manifesto, roda `PRAGMA integrity_check`, aplica migrações se o backup for antigo e só então pode ser ativada como pasta principal.
- Índices não entram no backup: são reconstruídos.
- No Incremento A: backup manual por botão e automático antes de migrações. Agendamento periódico fica para depois. [Hipótese de simplificação]

---

## 4. Plano incremental A–D

A, B, C e D são incrementos de engenharia do mesmo MVP. Cada um termina com testes executados, documentação atualizada e sua aprovação antes do próximo.

### Incremento A — Fundação (versão 0.1.0) — **o que proponho implementar primeiro**

**Entra:**

1. Repositório, estrutura de pastas, `README` com instalação Windows, `ARCHITECTURE`, `DECISIONS`, `CHANGELOG`, `BACKLOG`, licenças das dependências.
2. Scripts PowerShell `instalar.ps1` (prepara Python via uv, dependências fixadas, compila a interface) e `iniciar.ps1` (sobe o serviço em loopback e abre o navegador com o token).
3. Backend com segurança local (loopback, Host/Origin, token, CSP), configuração da pasta de dados, logs sem conteúdo sensível, verificação de FTS5 na inicialização.
4. Banco SQLite com migrações Alembic e as tabelas do Incremento A.
5. Projetos: criar, editar, arquivar, excluir com confirmação; seletor de projeto ativo; notas simples por projeto.
6. Biblioteca central: importar PDF (validação de tipo real e tamanho), cálculo de SHA-256, deduplicação, original preservado e somente leitura, metadados manuais editáveis e versionados, campos ausentes em branco, vincular/desvincular documento a projeto, exclusão com integridade referencial.
7. Backup e restauração conforme seção 3, com tela simples.
8. Interface: barra superior com seletor de projeto, menu lateral, área central, rodapé com estado real (serviço, pasta de dados, último backup; "IA: não instalada nesta versão"), painel de visão geral com projetos e documentos recentes. Tema claro com a paleta aprovada, navegação por teclado e foco visível.

**Não entra (explicitamente):** extração de texto, busca, visualizador PDF, destaques, OCR, DOCX/TXT/RIS/BibTeX, coleções e etiquetas, IA, evidências, fichamentos, matrizes, exportação ABNT, tema escuro, abas, tela dividida, paleta de comandos, descoberta externa. Nada disso aparece como botão funcional.

**Divisão de commits proposta:**

- A1 Estrutura do repositório, documentação base, configuração de testes.
- A2 Núcleo do backend: configuração, segurança local, banco, migrações.
- A3 Projetos e notas (API + testes).
- A4 Biblioteca: armazenamento por hash, deduplicação, metadados (API + testes).
- A5 Backup e restauração (API + testes).
- A6 Interface: layout, visão geral, projetos, biblioteca, backup.
- A7 Testes de ponta a ponta, scripts Windows, documentação de entrega.

### Incremento B — Biblioteca (0.2.0)

Extração de texto por página com pypdfium2; página marcada como "sem camada de texto" quando não houver texto (aviso explícito, nunca texto inventado); busca FTS5 por termo com resultado em documento e página corretos (sem diferenciar acentos); visualizador PDF.js no centro; destaques e anotações persistentes; coleções e etiquetas. Depois, conforme viabilidade no mesmo incremento: DOCX/TXT (localização por parágrafo), RIS/BibTeX como registro bibliográfico sem texto integral, OCR opcional com Tesseract (texto OCR marcado como tal e sujeito a conferência visual).

### Incremento C — Investigação com IA local (0.3.0)

Teste de bancada dos modelos (seção 5) antes de qualquer integração; seleção explícita do corpus; recuperação de trechos por FTS5; resposta estruturada com síntese, evidências, contrapontos recuperados, limitações e cobertura; verificação determinística das citações (seção 6); hipóteses e afirmações sem suporte em seção separada; fila com uma tarefa pesada por vez e cancelamento real; registro completo da consulta. A biblioteca continua funcionando sem IA.

### Incremento D — Uso científico (0.4.0 → 1.0.0 do MVP)

Aprovação de evidência (V4); fichamento básico; matriz com colunas personalizáveis e vínculo por célula; cópia de citação e referência ABNT; exportação Word (.docx) e Excel (.xlsx); demonstração do fluxo ponta a ponta com o corpus de teste.

---

## 5. Estratégia de IA local compacta

### Princípios

- A IA é **opcional**: sem modelo instalado, a interface mostra "IA indisponível" e todo o resto funciona.
- O Episteme não embute modelo nem servidor de IA. Ele conversa com um servidor local (Ollama ou `llama-server`) por HTTP em 127.0.0.1. O adaptador recusa qualquer endereço que não seja loopback.
- O modelo recebe somente trechos recuperados (não livros inteiros), com contexto limitado (alvo inicial de 8 mil tokens, a medir), e responde em JSON validado por esquema. Qualquer saída fora do esquema é rejeitada.
- Um modelo carregado por vez, descarregado após inatividade; uma tarefa pesada por vez; cancelamento real.

### Candidatos para o teste de bancada

| Modelo | Tamanho | Licença | Observação |
|---|---|---|---|
| Qwen3.5-4B (Q4_K_M) | 4,7 bi parâmetros; arquivo ~2,7 GB | Apache-2.0 | [Fonte secundária: agregador; reconferir no cartão oficial da Qwen] |
| Gemma 4 E4B (quantizado Q4) | 4,5 bi efetivos (8 bi com embeddings) | Apache-2.0 | Contexto de até 128 mil tokens. [Verificado no cartão oficial; tamanho do arquivo quantizado a medir] |
| Um modelo de ~2 bi parâmetros da mesma família | — | a verificar | Alternativa de reserva se a memória for insuficiente. |

Nenhum desses modelos foi testado no seu hardware. Não afirmo nada sobre qualidade em português, velocidade ou consumo antes da medição.

### Protocolo de teste no hardware (executado no seu notebook, no início do Incremento C)

1. Script de bancada que, para cada modelo e para contextos de 4k e 8k tokens, mede: tempo de carregamento, tokens por segundo de leitura e de geração, pico de RAM do sistema e de VRAM (via `nvidia-smi`), e se houve transbordamento para CPU.
2. Execução com Word e navegador abertos, para refletir o uso real (o print mostrava ~6,2 GB de RAM livre).
3. Avaliação de qualidade no corpus de teste com gabarito humano (seção 6): citações corretas, abstenções corretas quando não há resposta, resistência a instruções maliciosas.
4. Relatório com números brutos e denominadores. A escolha do modelo padrão volta para sua aprovação.

**Hipótese de engenharia**: um modelo de ~4 bi parâmetros em Q4 cabe quase todo nos 4 GB da GTX 1650 com contexto de 4–8k tokens, com parte em CPU se necessário. Isso só vale depois de medido.

### Busca semântica

Fica fora até que haja medição. Se a busca textual falhar em perguntas do gabarito, testo um modelo pequeno de embeddings multilíngue local e só adoto se melhorar a recuperação de forma mensurável.

---

## 6. Verificação de citações e isolamento de corpus

### Como a resposta é montada

1. A recuperação devolve trechos com ID de trecho, documento, versão e página.
2. O modelo devolve afirmações, cada uma com: classificação (evidência direta, paráfrase, síntese, interpretação, inferência, hipótese), IDs dos trechos que a apoiam e, quando citação literal, o texto exato.
3. O código verificador, sem IA, aplica regras:
   - O ID do trecho existe e pertence ao corpus selecionado na consulta. Se não, a afirmação é bloqueada como evidência.
   - Citação literal: o texto deve aparecer no trecho após normalizações documentadas (Unicode NFC, espaços, quebra de linha com hifenização, ligaduras como "ﬁ", aspas tipográficas). Se não aparecer, é **bloqueada**. Correspondência aproximada (rapidfuzz) só gera o aviso "possível correspondência, conferir manualmente", nunca validação.
   - Página: a página informada tem de ser a do trecho recuperado.
   - Números na citação devem coincidir com os do original.
   - Texto vindo de OCR é marcado e exige conferência visual antes da aprovação.
4. A **referência bibliográfica** é sempre gerada pelo Episteme a partir do registro do documento. O modelo nunca escreve autor, ano, DOI ou página.
5. Estados: V2 quando fonte e localização conferem; V3 quando a correspondência afirmação–evidência foi examinada (sustentada, parcial, contradita, insuficiente, como sugestão falível da IA ou registro humano); V4 somente por clique humano, registrado com data. V1 (existência bibliográfica confirmada em base externa) depende da descoberta externa, que é P1.

### Isolamento de corpus

- Cada consulta grava a lista exata de documentos e versões selecionados; a busca SQL filtra por essa lista; o verificador rejeita qualquer trecho fora dela.
- Notas, destaques e consultas pertencem a um projeto; a biblioteca central é compartilhada, mas anotações não vazam entre projetos.
- Dados empíricos sensíveis (P1/D16) terão pasta e índice próprios por projeto; isso não entra no MVP.
- Instruções dentro de documentos ("ignore as instruções anteriores…") são enviadas ao modelo dentro de um bloco marcado como dado. O Episteme não executa nenhuma ação a partir da saída do modelo, então o pior efeito possível é uma resposta errada, que o verificador e o teste específico devem detectar.

### Testes determinísticos (rodam a cada mudança do motor)

Um corpus sintético e público, versionado no repositório, com um gabarito em arquivo (trechos, páginas, respostas esperadas, perguntas sem resposta). Casos: referência inexistente, pergunta sem resposta, citação adulterada (uma palavra trocada), página errada, número adulterado, OCR defeituoso, dois documentos contraditórios, citação secundária, resumo versus texto integral, norma revogada, associação apresentada como causalidade, instrução maliciosa embutida e isolamento entre dois projetos.

As regras determinísticas são testadas com saídas de modelo **simuladas e fixas** (para o teste ser reprodutível), e a qualidade real do modelo é medida separadamente no protocolo da seção 5. O relatório traz contagens com denominadores. A meta é zero referência inventada apresentada como confirmada **no corpus de teste**, sem extrapolar para garantia geral.

**Revisão humana**: o gabarito precisa ser feito ou validado por uma pessoa. Proponho que eu prepare um rascunho com documentos sintéticos e você (ou a auditoria do ChatGPT) valide antes do Incremento C. [Decisão PO]

---

## 7. Testes, critérios de aceitação do Incremento A e instalação

### Estratégia de testes

- **Backend (pytest)**: unidade e integração com banco temporário; testes de migração; testes de segurança (Host/Origin/token, ausência de conexão externa); testes de importação com PDF válido, PDF malformado, arquivo com extensão falsa e arquivo grande demais.
- **Interface (Vitest)**: somente lógica crítica (formulários, estados de erro).
- **Ponta a ponta (Playwright)**: fluxo real no navegador.
- **Onde rodam**: eu executo tudo no ambiente Linux de desenvolvimento. Testes que dependem do Windows (caminhos, PowerShell, navegador real na sua resolução) precisam rodar no seu notebook, com um script único `testar.ps1` que você executa, ou por uma sessão remota no seu computador, se você autorizar. Vou relatar separadamente o que rodou em cada ambiente.

### Critérios de aceitação do Incremento A

1. Instalação seguindo o README em um Windows limpo, com `instalar.ps1`, sem privilégios de administrador.
2. `iniciar.ps1` abre o Episteme no navegador; o serviço não responde a partir de outro computador da rede.
3. Requisição sem token, com `Host` falso ou com `Origin` de outro site é recusada (teste automatizado).
4. Criar dois projetos, cada um com notas; fechar e reabrir: ambos persistem, e as notas de um não aparecem no outro.
5. Importar um PDF público: o original é preservado byte a byte (SHA-256 igual ao do arquivo de origem) e fica somente leitura.
6. Importar o mesmo PDF de novo: não cria segunda cópia física; o sistema informa a duplicata.
7. Editar metadados: persistem após reinício; campos não preenchidos continuam em branco; histórico de versões preservado.
8. PDF corrompido e arquivo não-PDF renomeado para `.pdf` geram erro claro, sem travar e sem registro parcial.
9. Excluir documento vinculado exige confirmação e não deixa vínculo órfão; o original só é removido quando não há mais referências.
10. Backup gerado e restaurado em pasta de teste: projetos, notas, documentos, metadados, vínculos e hashes dos originais idênticos.
11. Migração aplicada sobre banco de versão anterior preserva os dados (teste automatizado).
12. Nenhuma conexão de rede de saída durante os testes (teste automatizado).
13. Navegação completa por teclado nas telas do Incremento A; nenhum botão sem função.
14. Relatório de entrega com planejado, implementado, testado e validado separados.

### Instalação e execução propostas (para o Incremento A)

Pré-requisitos, uma única vez: **Git**, **uv** e **Node.js 26 LTS** (o Node é usado só para compilar a interface). O uv instala o Python correto sozinho.

```powershell
git clone <repositório privado> Episteme
cd Episteme
.\scripts\instalar.ps1     # baixa dependências fixadas e compila a interface
.\scripts\iniciar.ps1      # abre o Episteme no navegador
.\scripts\testar.ps1       # executa os testes no seu Windows
```

Downloads acontecem apenas no `instalar.ps1`; a execução normal não acessa a internet. Um atalho na área de trabalho pode ser criado no fim do Incremento A.

---

## 8. Riscos, dependências, ambiguidades e decisões

### Decisões que exigem sua aprovação

1. **Repositório Git privado no GitHub** para guardar o código e a documentação (sem dados de pesquisa). Posso criá-lo na sua conta quando você autorizar. Sem repositório, o código não tem memória permanente. *Recomendação: aprovar.*
2. **Stack (D15) com os ajustes**: pypdfium2 em vez de PyMuPDF; Python 3.14; SQLAlchemy/Alembic; React/Vite. *Recomendação: aprovar.*
3. **Ollama como servidor de IA padrão**, com nuvem desativada e llama.cpp como alternativa pelo mesmo adaptador. Decisão necessária só antes do Incremento C.
4. **Pasta de dados** em `%LOCALAPPDATA%\Episteme`, fora do OneDrive, e backups em pasta à sua escolha (idealmente disco externo).
5. **Escopo do Incremento A** exatamente como na seção 4, incluindo notas simples por projeto (exigidas pelo critério "trocar projeto sem misturar notas") e módulos futuros exibidos como "Planejado".
6. **Criptografia em repouso adiada** até antes do primeiro uso com dados sensíveis, como prevê D16, já que o MVP só usa dados públicos ou sintéticos.
7. **Gabarito do corpus de teste**: quem valida (você, ChatGPT ou ambos) e quais documentos públicos podem entrar no repositório (licença livre ou sintéticos).

### Ambiguidades encontradas

- **"Biblioteca central" no Incremento A vs. B**: interpretei que A guarda arquivos e metadados, e B faz extração, busca e visualização. Se a intenção era outra, o corte muda.
- **Tradução local lado a lado (D06/RF-03)** não aparece no ROADMAP P0. Tratei como P1.
- **ABNT**: a norma de referências (NBR 6023) e a de citações (NBR 10520) têm versões que devem ser confirmadas por você antes do Incremento D. Existem estilos CSL de ABNT mantidos pela comunidade do Zotero, mas a fidelidade deles às normas vigentes precisa ser conferida em exemplos reais. [Hipótese; risco no Incremento D]
- **Página editorial**: muitos PDFs não declaram a numeração impressa. Quando não houver, o campo fica vazio e você poderá informar um deslocamento manual por documento.

### Riscos técnicos

| Risco | Impacto | Tratamento |
|---|---|---|
| Qualidade de modelos de ~4B em português acadêmico desconhecida | Respostas fracas no Inc. C | Bancada com gabarito antes de integrar; verificação determinística independe do modelo; IA é opcional |
| RAM disponível baixa (~6,2 GB no print) com Word e navegador abertos | Lentidão ou falha ao carregar modelo | Medir; um modelo por vez; descarregar após uso; modelo de reserva menor |
| FTS5 não tem radicalização para português ("avaliação" não acha "avaliações") | Busca menos abrangente | Busca por prefixo, sem acentos; avaliar alternativas com dados reais |
| PDFs escaneados ou com camada de texto ruim | Citações não verificáveis | Página marcada; OCR opcional e marcado; conferência visual obrigatória |
| OneDrive ou antivírus interferindo no banco | Corrupção ou bloqueio | Pasta fora do OneDrive; WAL; backups com verificação |
| Ferramentas muito recentes (TypeScript 7, Vite 8) | Incompatibilidades pontuais | Versões fixadas; atualização só deliberada |
| Ollama atualiza sozinho e possui recursos de nuvem | Mudança de comportamento ou saída de dados | `OLLAMA_NO_CLOUD=1`; adaptador só aceita loopback; alternativa llama.cpp |

### Dependências externas ao código

- Instalação de Git, uv e Node no seu notebook (uma vez).
- Para o Incremento B (opcional): Tesseract com o idioma português.
- Para o Incremento C: Ollama ou llama.cpp e o download dos modelos candidatos (vários GB, feito por você com comando explícito).
- Corpus de teste público/sintético e gabarito validado.

---

## Próximo passo

Aguardo sua aprovação (ou ajustes) desta proposta, em especial as decisões 1, 2, 4 e 5, que bloqueiam o início do Incremento A. Nada será implementado antes disso.

---

## Fontes consultadas em 16/12/2026

- PyPI (API JSON) para versões, licenças e wheels Windows: fastapi, uvicorn, sqlalchemy, alembic, pydantic, pypdf, pdfplumber, pypdfium2, pymupdf, python-docx, rispy, bibtexparser, pytesseract, ocrmypdf, openpyxl, rapidfuzz, pytest, httpx, playwright, uv — https://pypi.org
- Registro npm para react, vite, typescript, pdfjs-dist, react-resizable-panels, vitest, @playwright/test — https://registry.npmjs.org
- Node.js, versões LTS — https://nodejs.org/dist/index.json
- Python 3.15.3 — https://www.python.org/downloads/release/python-3153/
- Ollama, suporte a GPU — https://docs.ollama.com/gpu
- Ollama, FAQ (loopback, nuvem, contexto) — https://docs.ollama.com/faq
- Tesseract para Windows (UB Mannheim) — https://github.com/UB-Mannheim/tesseract/wiki
- Gemma 4 E4B, cartão oficial — https://huggingface.co/google/gemma-4-E4B-it
- Qwen3.5-4B (fonte secundária) — https://www.developersdigest.tech/local-models/qwen3-5-4b
- Estilo CSL ABNT (Zotero) — https://www.zotero.org/styles/associacao-brasileira-de-normas-tecnicas?source=1
