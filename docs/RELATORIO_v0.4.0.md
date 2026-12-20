# Relatório de entrega — Episteme v0.4.0

Data: 20/12/2026. Etapa final: PROMPT 006-D (consolidação, estabilidade e distribuição). A v0.4.0 reúne as etapas 006-A (integridade das citações, edição de conceitos e argumentos, formulários, rotação), 006-B (módulo de Investigação), 006-C (escala e busca semântica local opcional) e 006-D.

- **Versão:** 0.4.0. **Esquema do banco:** revisão `0008`. **Atualização direta da 0.3.0** (0005 → 0008 em sequência, com backup automático antes).
- **Pacote:** `Episteme-v0.4.0.zip` (651 arquivos, ~10 MB) + `Episteme-v0.4.0.zip.sha256`; manifesto com SHA-256 de cada arquivo dentro do ZIP (`MANIFESTO.json`). **Sem modelos de IA.** O SHA-256 do ZIP está no arquivo `.sha256` entregue junto (não pode constar do próprio pacote).
- **Ambiente de teste:** Linux (contêiner, Python 3.14, Chrome). **Nada foi executado no Windows.** Nenhum item está "validado" pelo PO.
- **Situação crítica:** nenhuma falha crítica conhecida em dados, inicialização ou busca lexical. O pacote é apresentado como candidato estável, sujeito à homologação no Windows.

Legenda: **P** planejado · **I** implementado · **T** testado automaticamente no Linux · **M** medido · **V** validado pelo PO no Windows (nenhum).

## 1. O que a 006-D fez

| § | Item | Estado | Como |
|---|---|---|---|
| 2 | Funcionalidades tradicionais sem modelo, sem extra opcional, sem internet, durante a indexação semântica e após falha ou desativação | I, T | Processo com numpy, onnxruntime, tokenizers e huggingface_hub **bloqueados** (`sys.modules[...] = None`): cria o app, migra, importa, indexa e busca; suíte completa num ambiente novo **sem o extra e sem rede** (`unshare -n`); nenhuma importação obrigatória das bibliotecas opcionais |
| 3 | INT8 × AVX2 | I, T (emulado), **não V** | Ryzen 5800H = Zen 3, AVX2, sem AVX-512. Emulação Zen 3 (`qemu-x86_64 -cpu EPYC-Milan`): int8 × fp32 com cosseno 0,995–0,997; qualidade no corpus quase igual (tabela 3). **Autoverificação** ao carregar recusa a variante se não for fiel e recomenda a fp32 (E77). Nunca baixa dois modelos |
| 3 | Falha da semântica com mensagem compreensível | I, T | Processo do modelo morto → erro 409 com texto claro; estado "falha do modelo" com "Tentar novamente"; documentos voltam a pendente (não erro); o resto funciona |
| 4 | Memória residual (626 MB após liberar, na 006-C) | I, T, M | Causa: retenção do alocador no processo principal. Solução: **processo auxiliar** do modelo (E76). Medido: processo principal 60,7 MB antes, 60,8 MB durante e depois; filho ~624 MB, devolvidos ao sistema ao liberar (tabela 4). Fila, pausa, retomada, perfis e índice reconstruível preservados |
| 5 | Histórico além das 2.000 páginas | I, T | Lista compacta v2 com mecanismos, trecho semântico e impressão de 8 bytes por página; trecho **preservado na execução**, **preservado depois** (ao classificar/vincular) e **recuperado agora** diferenciados; aviso quando o texto da página mudou; nada substituído em silêncio; texto não duplicado; híbrida mantém os mecanismos além das 2.000 (E78) |
| 6 | Semântica e híbrida na tela Busca | I, T (API e navegador com o modelo real) | Lexical padrão; k ajustável; escopos, filtros, agrupamento, paginação e acesso à página mantidos; mecanismo e similaridade por resultado; aviso de que similaridade não é confiabilidade; sem limiar (E79) |
| 7 | Matrizes: histórico da célula na tela; posição e dimensões entre navegações; fontes vindas de investigação | I, T | `Evidencias.tsx` (painel de versões com motivo e "Copiar para o editor"); posição de rolagem, célula aberta e modo expandido preservados (E82; testado no navegador); teste de resultado → fonte de célula com rastreabilidade e bloqueio de citação adulterada |
| 7 | Conceitos: definições vindas de resultados; natureza documental × autoral | I, T | Teste com citação direta (válida), paráfrase (sem teste literal, fonte preservada) e autoral (sem fonte); natureza preservada nos vínculos e após edição |
| 7 | Investigação: histórico de estratégias e restauração | I, T | "Histórico de versões" no cartão; "Restaurar como nova versão" com confirmação; histórico e execuções antigas intactos (E81) |
| 7 | Citação curta/longa (heurística de 240) e ABNT | I, T | NBR 10520:2023 conferida: até 3 linhas no texto, entre aspas; mais de 3 com recuo de 4 cm, letra menor, espaço simples, sem aspas. Automático só fora da faixa 201–319 caracteres; dentro dela "a confirmar" e decisão do pesquisador, versionada sem invalidar a conferência (E80). Bloqueios da exportação definitiva mantidos |
| 7 | Exportações DOCX/XLSX/MD | T | Pacotes OOXML validados (XML bem-formado, relações, tipos de conteúdo, estilos definidos) para fichamento(s), investigação, conceitos, argumentos e matriz (rascunho e final); Markdown com título e caracteres especiais escapados; DOCX e XLSX **abertos no LibreOffice** sem erro. **Não abertos no Word/Excel** |
| 7 | Responsividade | I, T | Teste em 400 px achou rolagem horizontal na barra da Busca (2 seletores + campo) e nas abas da Investigação; corrigido (quebra de linha). Correções da 006-A mantidas (e2e da 006-A aprovado) |
| 7 | OCR em página girada | T (Linux, Tesseract 5.3.4) | Página digitalizada invertida: sem rotação, texto ilegível; com a rotação de visualização (180°), OCR correto; PDF original intacto (SHA-256). Achado: a 90° o Tesseract ainda lê; a 180° e 270° só com a rotação. **OCR não homologado no Windows** |
| 7 | Ruff | I | Revisados os grupos de risco real (nomes indefinidos, variáveis de laço em closures, SQL montado com texto, URLs, hashes, subprocessos): nenhum risco real (SQL só com constantes e parâmetros; URL só do catálogo https; SHA-1 só como resumo não criptográfico). Removidas 3 importações e 1 variável sem uso |
| 9 | Atualização 0.3.0 → 0.4.0 e restauração | T | Teste cruzado com o **código real da v0.3.0** (seção 5) |
| 11 | Versão, pacote, documentos | I | Versão 0.4.0; ZIP, SHA-256 e manifesto; README, CHANGELOG, ARCHITECTURE, DECISIONS (E76–E83), BACKLOG, PROGRESSO, ATUALIZACAO e HOMOLOGACAO |

## 2. Arquivos

**Novos:** `backend/episteme/semantica_processo.py`, `backend/episteme/servicos/busca_mecanismos.py`, `backend/episteme/servicos/referencia_semantica.json`, `backend/episteme/migracoes/versions/0008_historico_resultados.py`, `backend/tests/test_006d.py`, `backend/tests/e2e/test_fluxo_006d.py`, `backend/tests/carga/cruzado_v030_v040.py`, `docs/carga/006D/*`, `docs/ATUALIZACAO_v0.4.0.md`, `docs/HOMOLOGACAO_WINDOWS_v0.4.0.md`, `docs/RELATORIO_v0.4.0.md`.

**Alterados (servidor):** `servicos/semantica.py` (processo auxiliar, autoverificação, falha do modelo, processador), `servicos/recuperacao.py` (lista v2), `servicos/investigacao.py` (comparação por página, preservação), `servicos/abnt.py`, `servicos/exportacao.py`, `servicos/fontes.py` (formato da citação), `modelos.py` (impressão da página, colunas novas), `api/rotas_b.py`, `api/esquemas.py`, `api/rotas_investigacao.py` (restaurar estratégia, preservação), `api/rotas_fichamentos.py`, `api/rotas_evidencias.py`, `api/rotas_semantica.py`, `api/listagem.py`, `__init__.py`, `pyproject.toml`, `uv.lock`.

**Alterados (interface):** `paginas/Busca.tsx`, `paginas/Investigacao.tsx`, `paginas/Evidencias.tsx`, `componentes/DesempenhoSemantica.tsx`, `componentes/FonteInfo.tsx`, `estilos/global.css`, `rotas.ts`, `tipos.ts`, `App.tsx`, `package.json`.

**Testes antigos alterados por mudança de requisito:** revisão esperada `0007` → `0008` (7 arquivos); `test_006c`: a página fora do instantâneo selecionada passa a ser preservada (`preservado_apos_execucao`) e a alteração de texto é feita pelo ORM, para atualizar a impressão da página.

## 3. Decisões técnicas (detalhes em DECISIONS.md)

- **E76** processo auxiliar do modelo · **E77** autoverificação e processador registrado · **E78** histórico além do instantâneo (lista v2, impressão por página, preservação) · **E79** semântica e híbrida na tela Busca (revê a E73) · **E80** faixa limítrofe curta/longa e decisão do pesquisador (revê a heurística da E48) · **E81** restaurar estratégia como nova versão · **E82** posição da matriz na sessão do navegador · **E83** versão 0.4.0, revisão 0008.

Qualidade da variante int8 (corpus sintético PT/EN da 006-C, 24 consultas com gabarito):

| Execução | P@5 | R@10 | MRR |
|---|---|---|---|
| int8 no processador do contêiner (AVX-512) | 0,356 | 0,793 | 0,833 |
| int8 emulando Zen 3 (AVX2, sem AVX-512) | 0,344 | 0,793 | 0,831 |

Rankings com empates próximos podem mudar entre processadores; por isso o processador fica registrado em cada execução. Corpus pequeno e sintético: não prova validade científica geral.

## 4. Medições (Linux)

Memória, 800 trechos codificados (MB, RSS):

| Modo | Antes | Durante (principal) | Durante (modelo) | Após liberar |
|---|---|---|---|---|
| Modelo no processo principal (006-C) | 60,7 | 625,4 | — | 419,8 (97,6 só com `malloc_trim`, inexistente no Windows) |
| Processo auxiliar (006-D) | 60,7 | 60,8 | 623,9 | 60,8 |

- Impressão por página: calcular o hash ao abrir custaria 2,7 s por 18 mil páginas; com a coluna gravada, a leitura de 25 mil páginas leva 0,13 s. A migração 0008 calcula as impressões uma vez (em lotes).
- Medições de escala da 006-C (25 mil páginas: semântica 0,23–0,32 s, híbrida até 3,6 s, estratégia lexical 2,3–3,0 s) foram reaproveitadas, como permite o §10; não houve mudança no caminho da busca lexical. A meta de 2 s para estratégia lexical com milhares de páginas continua **não atendida** em todos os casos (decisão de produto pendente: reduzir o instantâneo de 2.000).

## 5. Atualização e restauração (teste cruzado com a v0.3.0 real)

`tests/carga/cruzado_v030_v040.py`, com o código da v0.3.0 (commit `6d71098`) e o atual:

1. A v0.3.0 criou (revisão 0004): 2 PDFs, metadados aprovados, projeto, coleção e subcoleção, etiqueta, destaque com anotação, fichamento com citações (uma conferida), matriz vinda do fichamento com célula editada duas vezes, conceito com definição documental e autoral, argumento com evidência e um backup.
2. Backup pelo executável da v0.3.0 (como faz o `atualizar.cmd`) e abertura pelo código atual: mensagem e **backup automático antes da migração**; revisão **0008**; comparação campo a campo pela API: **nenhuma diferença** (documentos com SHA-256, títulos, projetos, coleções e etiquetas; destaques; anotações; fichamento com páginas e conferência; matriz com colunas, valores, naturezas e fontes; conceito; argumento; versões da célula; busca). PDFs originais com o mesmo SHA-256. Os 3 backups (inclusive o da v0.3.0) preservados. Impressões calculadas em todas as páginas. Investigação lexical funcionando sobre os dados antigos; formato da citação calculado para a fonte antiga, conferência mantida.
3. O backup **da v0.3.0** foi restaurado pelo código atual numa pasta isolada, **sem índice semântico**: migração até 0008, **nenhuma diferença**, semântica indisponível com o motivo, busca lexical e booleana funcionando.

Nenhuma etapa exige apagar a biblioteca ou reimportar.

## 6. Testes executados

| Bateria | Ambiente | Resultado |
|---|---|---|
| Backend completo (`uv run pytest`) com o extra `semantica` | Linux | **319 aprovados**, 0 falhas (9 de navegador fora, por marcador) |
| Backend num ambiente novo (`uv sync --frozen`, sem o extra) e **sem rede** (`unshare -n`) | Linux | **305 aprovados, 14 pulados** (todos por falta de numpy, como esperado), 0 falhas |
| Navegador (`-m e2e`), sem o extra (caminho "sem IA") | Linux, Chrome | **9 aprovados** |
| Navegador 006-D **com o modelo real** (int8, processo auxiliar, autoverificação aprovada): ativação, indexação de 2 documentos, busca semântica e híbrida na tela Busca, histórico de estratégia, histórico da célula, posição da matriz, formato limítrofe, 400 px | Linux, Chrome | **aprovado** |
| Interface: `tsc --noEmit` e `npm run build` | Linux | sem erros |
| Teste cruzado 0.3.0 → 0.4.0 e restauração | Linux | seção 5, sem diferenças |
| Exportações abertas no LibreOffice 7 (DOCX e XLSX) | Linux | abriram e converteram sem erro |
| OCR real em página invertida (Tesseract 5.3.4 por/eng) | Linux | aprovado |
| Compatibilidade AVX2 (emulação Zen 3) | Linux + qemu | cosseno int8 × fp32 ≥ 0,993; qualidade na tabela 3 |
| Pacote: ZIP extraído, `uv sync --frozen` (sem o extra) e suíte de backend | Linux | **305 aprovados, 14 pulados** (numpy) |
| Pacote: `atualizacao verificar` executado pelo código da **v0.3.0** | Linux | aceito (versão 0.4.0, revisão 0008, 651 arquivos conferidos pelo manifesto) |

Tipos de evidência: os itens das linhas acima são **testes automatizados** ou **medições** no Linux. **Validações manuais** pelo PO: nenhuma ainda. **Não homologados:** tudo no Windows, OCR no Windows, Word/Excel, desempenho no Ryzen 5800H.

## 7. Problemas conhecidos e limitações

- Nada testado no Windows; a variante int8 no AVX2 foi verificada por emulação e é conferida pela autoverificação na máquina real.
- A tela Busca não registra a busca semântica/híbrida; o registro reprodutível é feito pela Investigação.
- Faixa limítrofe curta/longa depende da decisão do pesquisador; a estimativa provisória continua 240 caracteres.
- Posição da matriz volta ao início ao fechar o navegador (estado de sessão, E82).
- Estratégia lexical com milhares de páginas: 2,3–3,0 s com 25 mil páginas no Linux.
- Operadores booleanos só em maiúsculas (E54); destaque criado no visualizador e vinculado depois.
- Corpus de validação semântica pequeno e sintético, sem revisão científica.
- Ruff: avisos restantes são de estilo ou falsos positivos.

## 8. Pendências

- Homologação no Windows pelo roteiro de 13 passos (`HOMOLOGACAO_WINDOWS_v0.4.0.md`), inclusive Word/Excel e autoverificação no Ryzen 5800H.
- Decisões de produto: meta de 2 s (reduzir o instantâneo?), operadores em minúsculas.
- Longo prazo, não antecipado (§8): backup incremental, paginação da biblioteca, compactação de vetores, desempenho acima de 100 mil páginas, exportação integral e portabilidade.
- A v0.5.0 **não** foi iniciada.

## 9. Instruções

- Atualizar: [ATUALIZACAO_v0.4.0.md](ATUALIZACAO_v0.4.0.md) (backup, conferência do SHA-256, pasta nova, `instalar.cmd`; ou `atualizar.cmd`).
- Homologar: [HOMOLOGACAO_WINDOWS_v0.4.0.md](HOMOLOGACAO_WINDOWS_v0.4.0.md). A semântica só no passo 8, com poucos documentos primeiro.
- Testes no Windows: `scripts\testar.cmd` (esperado: 319 de backend com pulados e 9 de navegador).
- Busca semântica opcional: `scripts\ativar-semantica.cmd` (pede `SIM`; baixa um modelo; confere SHA-256).
