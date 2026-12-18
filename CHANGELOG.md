# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Versões seguem SemVer.

## [0.2.1] — 18/12/2026 — Consolidação da Biblioteca Científica (PROMPT 004)

Revisão de esquema `0003` (migração automática com backup prévio; o texto é reprocessado em segundo plano, com o texto anterior pesquisável até ser substituído). Nenhum recurso de IA. Incremento C não iniciado.

### Corrigido
- TEC-005: reinício do serviço nos testes de ponta a ponta falhava no Windows (`ERR_CONNECTION_REFUSED`). Causa no mecanismo de testes, não na aplicação: `terminate()` sem limpeza deixava `instancia.json` velho e a prontidão "arquivo existe + porta aberta" aceitava o estado anterior. Encerramento pela rota real, prontidão só com token novo aceito, porta conferida antes e depois; `episteme iniciar`/`abrir` confirmam o token da instância registrada.
- Texto "corrompido" e palavras partidas: o PDFium troca o hífen de fim de linha por U+FFFE e junta as linhas. Agora "pre-/venção" é indexado como "prevenção"; hífens legítimos ("bem-estar", "Covid-19", "fá-lo") são mantidos.
- Busca entre aspas: só retorna páginas com a sequência exata, inclusive quando ela quebra de uma linha para outra; o visualizador realça a frase inteira (antes, palavras isoladas).

### Adicionado
- INT-002: três representações do texto (PDF original, texto extraído bruto, texto normalizado `n1`), normalização documentada e reproduzível (DECISIONS E24), contagem de ajustes por página e uniões de hífen "presumidas" sinalizadas.
- INT-003: modo de busca exibido (frase exata, palavras, combinada), contagem de documentos, páginas e ocorrências coerente com o realce; palavras com hífen buscadas como sequência.
- INT-001: paginação editorial por página física (regras por intervalo, páginas sem número, até 4 páginas editoriais por física, confirmação de rótulos do arquivo, edição página a página), origem visível (pesquisador, declarada no arquivo, não identificada); página editorial por destaque, com aviso de ambiguidade e sugestão pela posição, sem aplicação automática nem retroativa. A barra do visualizador mostra a página editorial.
- INT-004: detalhes da indexação por documento (páginas no arquivo, processadas, pesquisáveis; páginas sem camada de texto e com extração duvidosa, com link direto; motivos), sem chamar de "digitalizada" a página sem texto.
- BIB-001/002: lateral da biblioteca com árvore de coleções (expandir/recolher, criar subcoleção, renomear, mover sem ciclos, excluir sem excluir documentos; subcoleções sobem um nível).
- BIB-003: seleção múltipla e classificação em lote (adicionar ou remover coleções e etiquetas), com contagem e resumo do resultado; nenhum vínculo existente é substituído.
- BIB-004/005: etiquetas com pesquisa, autocompletar com criação, 10 cores, renomear, unificar com prévia, contagem de documentos.
- BIB-006/007/008: novos campos (versão documental, ISSN, data de disponibilização em repositório, outros identificadores), extração de mais metadados do próprio arquivo (periódico, volume, número, páginas, editora, ISSN, PMID/PMCID/arXiv, versão), aceitação de sugestões selecionadas em conjunto com conflitos mostrados antes; consulta opcional ao Crossref pelo DOI, por ação explícita, com divergências listadas.
- UX-009: painel de propriedades em abas (Metadados, Organização, Anotações, Detalhes técnicos).
- UX-010: busca agrupada por documento (opcional), ordenação por relevância ou por página, "Mais contexto", opções preservadas no endereço.
- UX-011: significado personalizado das cores de destaque e filtro por cor.
- UX-012: reutilizar no projeto ativo um destaque ou anotação da biblioteca central, mantendo vínculo, página, trecho, autoria e origem.
- SIS-001: `scripts/atualizar.cmd` (atualização por ZIP local: verificação, backup, pasta versionada, migração, conferência com o serviço real, restauração em falha, atalho, remoção opcional de versões antigas) e comando `episteme atualizacao verificar|extrair|conferir`. O pacote passa a ter `MANIFESTO.json` e o arquivo `.sha256`.
- Testes: 76 testes de backend a mais que a v0.2.0 (188 no total) e um novo fluxo de ponta a ponta (4 no total).

### Alterado
- Filtros de coleção e etiqueta saíram da barra de filtros e passaram para a lateral.
- `docs/ATUALIZACAO_v0.2.1.md` e `docs/RELATORIO_v0.2.1.md` substituem as versões preliminares de 17/12/2026.

## [0.2.0] — 16/12/2026 — Incremento B (Biblioteca científica)

### Estabilização da fundação
- TEC-001: importações simultâneas do mesmo arquivo não apagam mais o original já registrado (reproduzido em 3 de 3 execuções na v0.1.0; corrigido com serialização do registro e tratamento de conflito).
- TEC-002: falha na remoção física após excluir um documento não gera mais erro; o arquivo órfão é removido na inicialização seguinte (somente arquivos `originais/xx/<sha256>.pdf` sem registro).
- TEC-003: a restauração valida todos os caminhos do manifesto e do banco; o servidor deriva o caminho do original apenas do SHA-256.
- TEC-004: backups simultâneos não colidem em arquivos temporários nem no nome final.
- Detalhes e testes de reprodução em `docs/ESTABILIZACAO_TEC.md`.

### Adicionado
- Revisão de esquema `0002` (migração automática com backup prévio): páginas extraídas, índice FTS5, fila de indexação, sugestões de metadados, coleções, etiquetas, destaques, anotações, estado de leitura e nome curto de projeto.
- Extração de texto por página (pypdfium2) vinculada a documento, SHA-256 do arquivo, página física e rótulo editorial declarado no PDF; páginas sem camada de texto e com extração duvidosa são marcadas; nada é inventado.
- Indexação em segundo plano, uma página por vez, gravada em lotes de 20 páginas; progresso real no rodapé e na biblioteca; interromper e retomar sem perder o que já foi extraído; retomada automática após fechar o programa no meio; reindexação por documento.
- Busca no texto (SQLite FTS5) na biblioteca inteira, no projeto ativo ou em documentos selecionados; frases exatas, E/OU/NÃO, prefixo; sem distinção de acentos e maiúsculas; trechos com termos realçados; link que abre o documento na página do resultado; aviso dos documentos ainda não pesquisáveis e das páginas sem texto.
- Sugestões de metadados (título e autores das propriedades do PDF; DOI, ISBN com dígito verificador, ano junto a © e idioma estimado a partir do texto), sempre com a origem; aceitar cria nova versão; nunca substitui valor aprovado sem confirmação; nenhuma consulta externa.
- Coleções e etiquetas (um documento em várias, sem cópia de arquivo); filtros por coleção, etiqueta, autor, ano, tipo e metadados incompletos; ordenação por data, título, autor e ano.
- Possíveis duplicatas por DOI ou ISBN aprovados, apenas sinalizadas.
- Visualizador: ajustar à largura e à página inteira, zoom, ir para página, seleção e cópia de texto (camada de texto do PDF.js), busca no documento com navegação entre ocorrências (F3/Shift+F3), sumário do PDF, destaques em quatro cores vinculados à posição e ao trecho, anotações por documento, página e projeto, painel lateral recolhível, última página e zoom lembrados por documento.
- Configurações → Manutenção: verificação de originais ausentes, com tamanho divergente ou com SHA-256 divergente.
- `episteme iniciar` passa a exigir FTS5 e falha sem alterar dados se ele não existir.

### Alterado
- Seletor de projeto mostra o nome curto (ou o título abreviado, com o título completo na dica).
- Biblioteca mais densa; ação Excluir em vermelho e com ícone próprio; detalhes técnicos (SHA-256, extrator) recolhidos no painel do documento.
- A restauração compara apenas as contagens registradas no manifesto, para que backups da 0.1.0 continuem verificáveis após a migração.

### Testes
- 112 testes de backend (54 anteriores + 8 de estabilização + 50 do Incremento B) e 3 de ponta a ponta em navegador real (2 anteriores + 1 do Incremento B).

## [0.1.0] — 16/12/2026 — Incremento A (Fundação)

### Adicionado
- Serviço local (FastAPI/Uvicorn) que escuta somente em 127.0.0.1, com token de sessão por execução, verificação de Host/Origin, cabeçalho anti-CSRF e CSP restritiva.
- Banco SQLite com migrações Alembic (revisão `0001`) e verificação de FTS5 na inicialização.
- Projetos: criar, editar, arquivar, desarquivar, excluir (com confirmação) e definir o projeto ativo.
- Notas simples por projeto: criar, editar, excluir; isoladas entre projetos.
- Biblioteca central de PDFs: importação individual e múltipla; original preservado byte a byte, somente leitura, identificado por SHA-256; deduplicação sem nova cópia física; validação de assinatura e estrutura (PDFium); limite de 200 MB por arquivo; nome do arquivo saneado.
- Metadados bibliográficos manuais e versionados (inclui campos para normas); campos ausentes ficam em branco; histórico de versões.
- Vínculo de documentos a projetos; exclusão com integridade referencial e confirmação.
- Visualizador PDF interno (PDF.js): navegação entre páginas, zoom (botões, Ctrl+/−, ajustar à largura, 100%) e abertura do original no aplicativo padrão do Windows.
- Backup em ZIP com manifesto e SHA-256 de cada arquivo; restauração verificada em pasta nova; ativação da pasta restaurada na próxima inicialização; backup automático antes de migrações.
- Interface em português com três painéis redimensionáveis e recolhíveis, temas claro, escuro e automático a partir de tokens centralizados, rodapé com o estado real do serviço e módulos futuros marcados como "Planejado".
- Scripts Windows: `instalar`, `iniciar`, `encerrar`, `testar` (.cmd/.ps1) e atalho na área de trabalho.
- Linha de comando `episteme` com os comandos iniciar, encerrar, abrir, backup, restaurar e diagnostico.
- Testes: 54 testes de backend e 2 de ponta a ponta com navegador real; verificação de contraste WCAG.
- Documentação: README, ARCHITECTURE, DECISIONS (com decisões de engenharia E01–E12), BACKLOG, relatório de entrega, procedimento de backup, licenças e capturas de tela.
