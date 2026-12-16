# Relatório de entrega — Episteme v0.2.0 (Incremento B: Biblioteca científica)

Data: 16/12/2026 · Engenharia: Claude · Autorização: PROMPT 003 (Product Owner)
Repositório: `main` em `github.com/diegorezziti-lab/episteme` (privado) · Pacote: `Episteme-v0.2.0.zip`

Legenda usada em todo o relatório:
- **Implementado**: o código existe no repositório.
- **Testado (Linux)**: um teste automatizado executado pela engenharia passou no contêiner Linux.
- **Testado (Windows)**: ainda **não**. Nenhum teste desta versão foi executado no Windows. Isso depende de `scripts\testar.cmd` no computador do pesquisador.
- **Validado**: só o pesquisador valida. Nada nesta versão está validado ainda.

## 1. Resumo

| Item do PROMPT 003 | Situação |
|---|---|
| Registrar aprovação da v0.1.0 | Feito (DECISIONS D22–D24; relatório v0.1.0, seção 0) |
| Estabilização TEC-001 a TEC-004 | Implementado e testado (Linux). Três das quatro hipóteses se confirmaram como defeitos reais (ver §3) |
| P0 4.1 Extração por página | Implementado e testado (Linux) |
| P0 4.2 Busca FTS5 | Implementado e testado (Linux) |
| P0 4.3 Metadados sugeridos | Implementado e testado (Linux) |
| P0 4.4 Organização | Implementado e testado (Linux) |
| P0 4.5 Visualizador | Implementado e testado (Linux, navegador real) |
| P1 | Parcial: duplicatas por DOI/ISBN, sumário, última página e zoom. Os demais itens foram para o BACKLOG (§6) |
| Ajustes de interface | Implementado |
| Atualização sem perda | Implementado e testado (Linux), inclusive com dados criados pelo código real da v0.1.0 |
| Incremento C | Não iniciado: nenhuma IA, investigação ou auditoria |

## 2. Funcionalidades implementadas

### 2.1 Extração e indexação (P0 4.1)
- O texto é extraído por **página física** com pypdfium2. Cada página guarda:
  - o documento e o SHA-256 do arquivo (a versão exata de onde o texto saiu);
  - o número físico da página;
  - o **rótulo editorial**, apenas quando o próprio PDF o declara;
  - a origem `camada_texto`, o extrator com sua versão e a data.
- Páginas **sem camada de texto** (nenhum caractere visível) ficam vazias e marcadas como `sem_texto`. Páginas com mais de 10% de caracteres corrompidos ficam marcadas como `problema`, mas o texto é mantido para conferência. Nenhum texto é inventado.
- A indexação roda em segundo plano, em uma única thread, uma página por vez. As gravações saem em **lotes de 20 páginas**, e o progresso real aparece no rodapé, na biblioteca e no painel.
- O processamento pode ser **interrompido** e **retomado** sem perder o que já foi extraído. Se o programa fechar no meio, a indexação continua da página seguinte na próxima inicialização.
- **Reindexar** apaga só o texto extraído, nunca o PDF.

### 2.2 Busca (P0 4.2)
- Escopos: biblioteca inteira, projeto ativo ou documentos selecionados na biblioteca.
- Sintaxe: frase exata entre aspas, E (implícito), OU, NÃO ou `-termo`, e prefixo `termo*`.
- Acentos e maiúsculas são ignorados.
- A consulta passa por um tradutor próprio que coloca todo termo entre aspas. Caracteres especiais nunca viram sintaxe do SQLite.
- Os resultados mostram trechos com os termos realçados. O link abre o documento na **página física** do resultado e mostra a numeração impressa quando ela é diferente.
- A busca informa quantos documentos do escopo **ainda não estão pesquisáveis** e quantas páginas não têm texto, para que "nenhum resultado" não seja lido como "o termo não existe".
- Não há busca semântica.

### 2.3 Metadados sugeridos (P0 4.3)
- Fontes, todas internas ao próprio arquivo:
  - propriedades do PDF: título (descartando valores como "Microsoft Word - …") e autor, sem reformatação;
  - texto das três primeiras páginas: DOI, ISBN (só se o dígito verificador conferir) e ano junto a ©/copyright;
  - estimativa de idioma, apenas com amostra suficiente e margem clara.
- Cada sugestão mostra a **origem** e o **local**, por exemplo "Texto extraído da página 1".
- Aceitar cria uma **nova versão** dos metadados com `origem = sugestao_aceita`. Um valor já aprovado só é substituído com confirmação explícita, e o valor anterior fica no histórico.
- Rejeitar fica registrado, e uma sugestão rejeitada não é sugerida de novo.
- Nenhuma consulta externa. Campos não identificados ficam vazios. Editora e local não são sugeridos, porque não há heurística confiável para eles.

### 2.4 Organização (P0 4.4 e P1)
- Coleções e etiquetas coloridas. Um documento pode estar em várias, sem cópia de arquivo. Excluir uma coleção não exclui documentos.
- Filtros: coleção, etiqueta, autor (sem distinção de acentos), ano, tipo e **metadados incompletos**. Ordenação por data, título, primeiro autor e ano.
- **Possíveis duplicatas** por DOI ou ISBN aprovados são apenas sinalizadas: nada é unido nem apagado.

### 2.5 Visualizador (P0 4.5 e P1)
- Navegação e zoom:
  - ajustar à largura, à página inteira, zoom (botões e Ctrl+/−) e 100%;
  - ir para uma página digitada;
  - **última página e zoom lembrados** por documento.
- Texto da página:
  - **seleção e cópia de texto** pela camada de texto do PDF.js;
  - **busca no documento** (Ctrl+F) com contagem e navegação entre ocorrências (F3 e Shift+F3, inclusive entre páginas);
  - **sumário** declarado no PDF. Quando o PDF não declara sumário, o visualizador informa isso e não infere nada.
- Destaques e anotações:
  - **destaques** em quatro cores, guardados como retângulos normalizados da página mais o trecho selecionado e o SHA-256;
  - **anotações** ligadas a um destaque ou à página, rotuladas como texto autoral;
  - ambos pertencem ao **projeto ativo**, ou à biblioteca central quando não há projeto ativo, e os escopos não se misturam.
- Painel lateral de leitura recolhível, além dos três painéis existentes.
- O PDF nunca é escrito.

### 2.6 Interface (item 6)
- Nome curto do projeto no seletor (até 40 caracteres). Sem nome curto, o título aparece abreviado, com o título completo na dica.
- Tabela da biblioteca mais densa, com selos de estado, como "Pesquisável", "Metadados incompletos" e "Possível duplicata".
- Excluir aparece em vermelho, com ícone próprio. Confirmações destrutivas continuam com botão de perigo.
- O SHA-256 e o extrator ficam em **Detalhes técnicos**, recolhido mas acessível.
- **Configurações → Manutenção**: verificação de originais, que aponta arquivos ausentes, tamanho divergente ou SHA-256 divergente (conferência completa).
- Busca global na barra superior.
- Os tokens visuais continuam como única fonte de cores. As novas cores das marcações estão em `tokens.css`.

## 3. Estabilização (TEC-001 a TEC-004)

Detalhes em [ESTABILIZACAO_TEC.md](ESTABILIZACAO_TEC.md). Os testes foram escritos **antes** das correções e executados contra o código da v0.1.0:

| Hipótese | Resultado na v0.1.0 | Correção | Teste |
|---|---|---|---|
| TEC-001 | **Confirmada e grave.** Importar o mesmo arquivo duas vezes ao mesmo tempo **apagou o original já registrado** (3 de 3 execuções) | Registro serializado; conflito tratado como duplicata; o arquivo só é removido se foi criado pela própria operação e continua sem registro | 5 repetições com barreira entre duas threads |
| TEC-002 | **Confirmada.** Erro 500 quando o arquivo não pode ser apagado (aberto, antivírus) | A exclusão no banco é mantida; a remoção física é adiada e repetida na inicialização (apenas `originais/xx/<sha>.pdf` sem registro) | Simulação de `PermissionError`; limpeza seletiva |
| TEC-003 | Na restauração, a v0.1.0 já recusava caminhos inválidos. **Mas o servidor seguia um `caminho_relativo` adulterado no banco** | Caminho derivado só do SHA-256; validação completa do manifesto e do banco na restauração | 4 testes |
| TEC-004 | **Confirmada.** Backups simultâneos falhavam (`FileNotFoundError`) | Nome final reservado atomicamente; temporários com identificador único; trava | 4 backups simultâneos |

## 4. Atualização da v0.1.0 (item 7)

Procedimento para o Windows, incluindo como voltar à v0.1.0: [ATUALIZACAO_v0.2.0.md](ATUALIZACAO_v0.2.0.md).

O que foi verificado no Linux:
1. **Testes automatizados** (`test_migracao.py`, 6 testes):
   - o backup automático é feito antes de migrar e contém o banco na revisão 0001;
   - projetos, notas, metadados com histórico, vínculos, originais e hashes ficam idênticos byte a byte depois da migração;
   - os documentos existentes entram na fila e ficam pesquisáveis;
   - um backup antigo é restaurado e migrado;
   - backup e restauração funcionam depois da migração, com o índice FTS5 respondendo;
   - uma falha simulada na migração preserva o backup e mantém a revisão 0001;
   - downgrade e upgrade da revisão 0002 funcionam.
2. **Verificação cruzada com o código real da v0.1.0** (commit `480f0b9`, executado separadamente):
   - a v0.1.0 criou um projeto, uma nota, importou um PDF com duas versões de metadados e fez um backup;
   - a v0.2.0 iniciou sobre esses dados: fez o backup automático, migrou para 0002, preservou título, versões, vínculo e nota, e indexou e encontrou o texto;
   - em seguida, o **procedimento de volta** foi executado com a própria v0.1.0: a restauração do backup automático passou na verificação, com contagens conferidas e integridade ok;
   - a v0.1.0 abriu os dados restaurados e serviu o PDF.

## 5. Testes efetivamente executados

Ambiente: contêiner Linux, Python 3.14, SQLite do Python com FTS5, Google Chrome (Playwright). Data: 16/12/2026.

| Comando | Resultado |
|---|---|
| `cd backend && uv run pytest` | **112 aprovados**, 0 falhas |
| `cd backend && uv run pytest -m e2e` (navegador real) | **3 aprovados**, 0 falhas |
| `test_estabilizacao.py` + `test_indexacao.py`, 5 execuções seguidas (para detectar instabilidade) | 19 aprovados em cada uma das 5 |
| `cd frontend && npx tsc --noEmit` e `npm run build` | sem erros |
| `python scripts/verificar_contraste.py` | todos os pares aprovados (tokens de texto inalterados) |
| Instalação limpa a partir do ZIP (`uv sync --frozen`, iniciar, `/api/sistema/estado`, encerrar) | versão 0.2.0, revisão 0002, FTS5 disponível |

Os 112 testes de backend se dividem em:
- **54** testes da v0.1.0, todos mantidos. Apenas a versão e a revisão esperadas foram atualizadas em `test_sistema.py`;
- **8** testes de estabilização;
- **50** testes do Incremento B:
  - indexação: 11;
  - busca: 20, dos quais 10 são variações da mesma verificação de consultas malformadas;
  - organização, sugestões, destaques e anotações: 13;
  - migração: 6.

Os 3 testes de ponta a ponta:
- os 2 da v0.1.0. O fluxo A precisou de dois ajustes de seletor, porque a página agora tem uma camada de texto e um campo de busca;
- o fluxo novo do Incremento B: nome curto, importação e indexação, sugestões (aceitar e rejeitar), coleções e etiquetas, filtros, busca sem acentos, frase com NÃO, resultado aberto na página certa, ocorrências e F3, sumário, página inteira, seleção de texto, destaque, anotações, persistência ao reabrir (página e destaques), isolamento sem projeto ativo, tema escuro e verificação de originais.

Cobertura dos itens exigidos no PROMPT 003, item 9:

| Exigência | Teste(s) |
|---|---|
| Correções TEC | `test_estabilizacao.py` (8) |
| Migração entre versões | `test_migracao.py` (6) + verificação cruzada com o código da v0.1.0 |
| Extração por página | `test_extracao_por_pagina_com_rotulos_e_pagina_sem_texto`, `test_texto_vinculado_a_versao_do_arquivo_e_original_intacto` |
| Acentos e expressões | `test_busca_ignora_acentos_e_maiusculas`, `test_frase_exata`, `test_operadores_booleanos`, `test_consultas_malformadas_nao_quebram` |
| Isolamento de projeto | `test_escopo_projeto_isola_resultados`, `test_destaques_e_anotacoes_persistem_por_projeto`, e2e (troca de projeto) |
| Correspondência com a página original | `test_resultado_aponta_para_pagina_original_com_trecho_realcado`, `test_documento_grande_processado_em_lotes`, e2e |
| Documentos extensos | 400 páginas sintéticas: indexadas em 0,11 s no contêiner, com progresso gravado a cada 20 páginas |
| Indexação interrompida e retomada | queda simulada na página 33 de 50 (retomada da 21, sem duplicar); cancelamento e retomada pela API |
| Revisão de metadados | 5 testes de sugestões |
| Destaques e anotações | persistência após reinício, isolamento, validação, exclusão em cascata |
| Integridade dos originais | SHA-256 conferido após extração, reindexação, destaques e migração |
| Backup e restauração após migração | `test_backup_e_restauracao_depois_da_migracao`, `test_backup_antigo_restaurado_e_migrado` |
| Fluxo em navegador real | `test_fluxo_incremento_b` |

**Não executado:** nenhum teste no Windows. O relatório não declara resultado no Windows.

Durante os testes no navegador, o próprio Chrome tentou contatar `redirector.gvt1.com` (seu atualizador de componentes), e a rede do contêiner recusou. Não é uma conexão do Episteme: o teste de loopback e a ausência de chamadas de saída no código continuam valendo.

## 6. Limitações e problemas conhecidos

- **Qualidade da extração com PDFs reais não avaliada.** Os testes usam PDFs sintéticos. Não foram testados hifenização, colunas, cabeçalhos e notas de rodapé de artigos e livros reais. É a primeira coisa a conferir no Windows (BACKLOG).
- **Desempenho real não medido.** 400 páginas sintéticas são muito mais leves que um livro real. O tempo e a memória no hardware alvo precisam ser medidos com um PDF grande do pesquisador.
- **Sem OCR.** Páginas digitalizadas ficam sinalizadas como sem texto e não são pesquisáveis.
- **Sem radicalização.** "psicológica" não encontra "psicologia"; use `psicolog*`. Na precedência do FTS5, NÃO vem antes de E, que vem antes de OU, e não há parênteses.
- **Realce de ocorrências no visualizador é aproximado.** O realce compara as palavras na camada de texto da página. Um termo dividido entre duas linhas do PDF não é realçado na página, embora a página apareça corretamente na lista. A localização da página vem do índice, que é exato.
- **Uma página por vez no visualizador.** Não há rolagem contínua nem miniaturas.
- **Destaques ficam presos ao arquivo exato (SHA-256).** Outro arquivo com o "mesmo" artigo não herda os destaques.
- **Possíveis duplicatas** consideram apenas DOI e ISBN aprovados, não sugeridos.
- O pacote JavaScript da interface tem 735 kB. O carregamento é local, mas fica registrado.
- **P1 não implementados:** DOCX/TXT, RIS/BibTeX, OCR Tesseract, miniaturas e rolagem contínua (BACKLOG; decisão E22).

## 7. Instruções para o Windows

1. Atualização: siga [ATUALIZACAO_v0.2.0.md](ATUALIZACAO_v0.2.0.md). Não é preciso instalar nada novo além do que a v0.1.0 já exigiu.
2. Testes: `scripts\testar.cmd` na pasta da v0.2.0. São esperados 112 aprovados no backend e 3 no navegador (Edge). Envie o `relatorio-testes-windows.txt`.
3. Conferência manual sugerida:
   - importar um PDF real e público, por exemplo um artigo e um livro, e acompanhar a indexação no rodapé;
   - buscar um termo conhecido e abrir o resultado;
   - selecionar e destacar um trecho;
   - conferir as sugestões de metadados contra o documento.

## 8. Checklist de aceitação

| Critério | Implementado | Testado (Linux) | Testado (Windows) | Validado (PO) |
|---|---|---|---|---|
| 56 testes anteriores mantidos e aprovados | sim | sim (54 + 2) | não | não |
| TEC-001 a TEC-004 reproduzidos, corrigidos e documentados | sim | sim | não | não |
| Backup automático antes da migração | sim | sim | não | não |
| Migração 0001 → 0002 sem perda | sim | sim (+ código real da v0.1.0) | não | não |
| PDFs existentes indexados após a atualização | sim | sim | não | não |
| Texto por página com vínculo a documento, versão, página física e rótulo | sim | sim | não | não |
| Páginas sem texto ou problemáticas identificadas | sim | sim | não | não |
| Reindexação, lotes, progresso real, cancelamento seguro | sim | sim | não | não |
| Busca: biblioteca, projeto, selecionados | sim | sim | não | não |
| Busca: frases, booleanos, acentos e maiúsculas | sim | sim | não | não |
| Trechos realçados; abre na página; não indexados informados | sim | sim | não | não |
| Sugestões com origem; revisão manual; sem substituir aprovados; sem consulta externa | sim | sim | não | não |
| Coleções, etiquetas, vários por documento, sem duplicar arquivo | sim | sim | não | não |
| Filtros (autor, ano, tipo, coleção, etiqueta), ordenação, incompletos | sim | sim | não | não |
| Visualizador: largura, página, zoom, ir para página | sim | sim | não | não |
| Seleção e cópia de texto | sim | sim (seleção; cópia pela área de transferência do sistema não automatizada) | não | não |
| Busca no documento com navegação entre ocorrências | sim | sim | não | não |
| Destaques coloridos e anotações por documento, página e projeto | sim | sim | não | não |
| Painéis recolhíveis | sim | sim | não | não |
| PDF original nunca modificado | sim | sim (SHA-256) | não | não |
| Distinção entre texto original, extraído, OCR (previsto), anotação, sugerido e aprovado | sim | sim | não | não |
| P1: duplicatas DOI/ISBN, sumário, última página e zoom | sim | sim | não | não |
| P1: DOCX/TXT, RIS/BibTeX, OCR, miniaturas, rolagem contínua | não (BACKLOG) | — | — | — |
| Ajustes de interface sem redesenho | sim | sim (capturas) | não | não |
| Procedimento de atualização e de recuperação no Windows | sim | sim (Linux, com o código real da v0.1.0) | não | não |
| Nenhum recurso do Incremento C | sim | — | — | — |

## 9. Arquivos criados ou modificados

- **Backend (novos):**
  - `servicos/extracao.py`, `servicos/indexador.py`, `servicos/busca.py`, `servicos/sugestoes.py`;
  - `api/rotas_b.py`, `api/listagem.py`;
  - `migracoes/versions/0002_biblioteca_cientifica.py`.
- **Backend (alterados):**
  - `modelos.py`, `aplicacao.py`, `principal.py` (`preparar()`, exigência de FTS5);
  - `servicos/armazenamento.py` (TEC-001/002, fila de indexação), `servicos/backup.py` (TEC-003/004, contagens);
  - `api/esquemas.py`, `__init__.py`, `pyproject.toml`.
- **Testes:**
  - novos: `test_estabilizacao.py`, `test_indexacao.py`, `test_busca.py`, `test_organizacao.py`, `test_migracao.py`;
  - alterados: `conftest.py`, `pdf_sintetico.py` (rótulos, autor, sumário), `test_sistema.py`, `e2e/test_fluxo_navegador.py`.
- **Interface:**
  - novos: `paginas/Busca.tsx`, `componentes/PainelLeitura.tsx`, `componentes/GerenciarAgrupadores.tsx`;
  - reescrito: `VisualizadorPdf.tsx`;
  - alterados: `Biblioteca.tsx`, `PainelDocumento.tsx`, `Layout.tsx`, `Configuracoes.tsx`, `FormularioProjeto.tsx`, `ProjetoDetalhe.tsx`, `DocumentoVisualizar.tsx`, `App.tsx`, `rotas.ts`, `tipos.ts`, `estilos/global.css`, `estilos/tokens.css`, `package.json`.
- **Documentação:**
  - na raiz: `README.md`, `ARCHITECTURE.md`, `DECISIONS.md` (D22–D24, E13–E22), `CHANGELOG.md`, `BACKLOG.md`;
  - em `docs/`: `ATUALIZACAO_v0.2.0.md`, `ESTABILIZACAO_TEC.md`, `RELATORIO_v0.2.0.md`, `capturas/10–18`, com 01–08 atualizadas, `especificacao/PROMPT_003.md`.
- **Sem alteração nesta versão:** os scripts do Windows (`instalar`, `iniciar`, `encerrar`, `testar`) e nenhuma dependência nova de Python ou de JavaScript.

## 10. Capturas de tela

Estão em `docs/capturas/`, geradas pelo teste de ponta a ponta com dados sintéticos:

| Arquivo | Conteúdo |
|---|---|
| `10-sugestoes-de-metadados.png` | sugestões de metadados |
| `11-colecoes-e-etiquetas.png` | coleções e etiquetas |
| `12-biblioteca-filtros.png` | filtros da biblioteca |
| `13-busca-no-texto.png` | busca no texto |
| `14-visualizador-busca-interna.png` | busca no documento |
| `15-selecao-de-texto.png` | seleção de texto |
| `16-destaque-e-anotacao.png` | destaque e anotações |
| `17-manutencao-tema-escuro.png` | manutenção, tema escuro |
| `18-visualizador-tema-escuro.png` | visualizador, tema escuro |

## 11. Pendências

- O pesquisador executa `testar.cmd` e faz a atualização real no Windows.
- Avaliar a extração com PDFs reais (D15).
- Decidir os P1 restantes para uma versão 0.2.x ou para depois.
- Aguardar aprovação antes de qualquer trabalho do Incremento C.
