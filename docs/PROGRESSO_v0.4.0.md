# Progresso da v0.4.0 (em desenvolvimento)

Documento persistente para retomar o trabalho em outra sessão. Atualize ao fim de cada etapa.

- **Estado:** etapas **006-A** (18/12/2026), **006-B**, **006-C** (19/12/2026) e **006-D** (20/12/2026) **concluídas no Linux**. A v0.4.0 está fechada no código e empacotada; aguarda a homologação do PO no Windows. A v0.5.0 **não** foi iniciada; IA generativa **não** existe.
- **Pacote:** `Episteme-v0.4.0.zip` (+ `.sha256` + manifesto), sem modelos. Número de versão no código: `0.4.0` (E83).
- **Esquema do banco:** revisão `0008` (`backend/episteme/migracoes/versions/0008_historico_resultados.py`). Atualização real 0.3.0 → 0.4.0 (0004 → 0005 → 0006 → 0007 → 0008) testada com o código da v0.3.0 (commit `6d71098`).
- **Commits:** 006-A: `1894cef`, `b33b2c6`; 006-B, 006-C e 006-D: ver `git log` (mensagens com o nome da etapa), todos em `main`.
- **Windows:** nada da v0.4.0 foi executado no Windows. Nenhum item abaixo está "validado".

Legenda: **I** = implementado; **T** = coberto por teste automatizado executado no Linux; **V** = validado pelo PO (nenhum ainda).

## O que a etapa 006-A entregou

| § | Item | Estado | Onde |
|---|---|---|---|
| 2 | Tipos explícitos e regra de integridade (localização literal válida; demais exigem conferência; justificativa quando diverge) — decisão do PO | I, T | `servicos/fontes.py` (`integridade`, `registrar_conferencia`), E45 |
| 2 | Cópia e exportação definitivas bloqueadas no servidor (409 + pendências); rascunho marcado | I, T | `api/rotas_fichamentos.py`, `api/rotas_evidencias.py`, `componentes/Integridade.tsx` |
| 2 | Conferência manual sem camada de texto; invalidação ao mudar trecho/documento/página; versões da fonte | I, T | `fontes.alterar_fonte`, E46 |
| 2 | Paráfrase sem teste literal; páginas física e editorial distintas | I, T | `FonteInfo.tsx` (`tipo="indireta"`), `test_006a` |
| 3 | Seletor de fonte comum (nova / registrada / destaque ou anotação); reuso por cópia vinculada; correção com histórico | I, T | `SeletorFonte.tsx`, `GET/PUT /api/fontes`, E47 |
| 4 | Revisão estrutural de formulários e modais (4 causas) | I, T (e2e em 1280×650) | `estilos/global.css`, `FormularioProjeto.tsx` (Modal), E49 |
| 5 | Importação: destino explícito mantido, resumo do destino, nomes longos, progresso por contagens reais | I, T (e2e) | `ImportarDestino.tsx`, `FilaTrabalho.tsx` |
| 6 | Metadados: preenchimento direto dos ausentes, aprovação múltipla, origem, organizadores/editores, equivalência só quando comparável, histórico (já existia) | I; T parcial (servidor) | `RevisaoMetadados.tsx`, `PainelDocumento.tsx`, `abnt._responsaveis` |
| 7 | Fichamento: trecho largo, redação do pesquisador separada, documental × autoral visível, temas, versões consultáveis | I; T (e2e v0.3.0) | `NovoFichamento.tsx`, `Fichamentos.tsx` |
| 8 | Matriz: prévia do mapeamento, autor/ano dos metadados, sem classificação automática, estados de célula, largura ajustável, expandir, cabeçalho/1ª coluna fixos, editor grande | I, T | `Evidencias.tsx`, `GET …/de-fichamento/previa`, E50 |
| 9 | Conceitos: edição completa com histórico, sem excluir para corrigir natureza | I, T (API + e2e) | `PUT /api/definicoes/{id}`, `EditarDefinicao` |
| 10 | Argumentos: enunciado, reclassificação com justificativa, notas, histórico, "Favorável" | I, T (API + e2e) | `PUT /api/argumentos/evidencias/{id}` etc. |
| 11 | Rotação de visualização (90° nos dois sentidos, restaurar, documento ou página), destaques preservados, PDF intocado; OCR pode considerar a rotação | I, T (API + e2e) | `VisualizadorPdf.tsx`, `estado_leitura.rotacao/rotacoes`, E51 |
| 12 | Exportações: NBR 10520:2023, curta/longa, documental × autoral, pendências, XLSX formatado, rastreabilidade e referências | I, T (estrutura do arquivo) | `servicos/exportacao.py`, `servicos/abnt.py`, E48, E52 |
| 13 | Preservação de dados, migração 0005, backup isolado com os campos novos | I, T | `test_006a::test_migracao_da_v030…`, `test_backup_restaurado…` |

## O que a etapa 006-B entregou (módulo de Investigação)

| § | Item | Estado | Onde |
|---|---|---|---|
| 3 | Investigações por projeto (todos os campos pedidos), edição versionada, arquivamento, reutilização explícita em outro projeto | I, T | `api/rotas_investigacao.py`, tabela `investigacao` |
| 4 | Estratégias com listas de termos; AND/OR/NOT, aspas, parênteses, prefixo; erros com posição; busca simples preservada (parênteses agora aceitos) | I, T | `servicos/consulta_booleana.py`, E54 |
| 5 | Escopo: biblioteca, projeto, coleções (subcoleções), etiquetas, documentos, tipos, período; registrado em cada execução; indexação pendente e páginas sem texto relatadas | I, T | `servicos/investigacao.resolver_escopo`, E55 |
| 6 | Resultados com documento, trecho, páginas física/editorial, contexto, origem do texto, acesso ao PDF; classificação manual (6 classes, exclusão com justificativa); agrupamento por documento; comparação entre execuções | I, T | `GET /api/execucoes/{id}/resultados`, `…/comparar`, E58 |
| 7 | Do resultado: anotação, novo fichamento, item em fichamento, definição, evidência, fonte de célula de matriz, vínculo de destaque; fonte comum da 006-A; rastreabilidade investigação → estratégia → execução → registro | I, T (API e e2e para fichamento) | `ModalDerivar` em `Investigacao.tsx`, `investigacao_vinculo`, E59 |
| 8 | Área de trabalho: questão, estratégias, selecionados, excluídos, vínculos, notas por tipo (inclusive contrapontos, contradições, lacunas, interpretações alternativas); contagens com aviso | I, T | `GET /api/investigacoes/{id}/area` |
| 9 | Modelos de revisão (7) como protocolos editáveis; nada preenchido automaticamente | I, T | `servicos/investigacao.MODELOS`, E61 |
| 10 | Execuções imutáveis com expressão, data, projeto, escopo, filtros, mecanismo, totais, cobertura, assinatura do corpus, versão e revisão do esquema; reexecução como registro novo; "corpus mudou" | I, T | E56, E57 |
| 11 | Exportação DOCX/Markdown com as regras de integridade da 006-A | I, T | `GET /api/investigacoes/{id}/exportar`, E62 |
| 12 | Preparação arquitetural para busca semântica/híbrida, sem dependências nem controles | I | `MecanismoBusca`, E60 |
| 13 | Índice existente reutilizado; só os trechos guardados são copiados; textos lidos em lotes só das páginas guardadas | I, medido | ver "Medição de carga" |

### Testes da 006-B (Linux)

- `backend/tests/test_006b.py`: **45 testes** com corpus sintético de 5 documentos e **gabarito definido antes** (conjuntos esperados de páginas para 12 expressões e 9 escopos), cobrindo os 15 itens do §14: criação/edição (1), separação entre projetos (2), AND/OR/NOT (3), frases (4), parênteses (5), sintaxe inválida (6, 10 casos), escopo (7), classificação (8), reutilização de fontes nos módulos (9), registro e recuperação de estratégias (10), preservação do histórico (11), modelos (12), exportação (13), persistência após reinício (14) e compatibilidade com a base 006-A, incluindo migração 0006 ida e volta (15).
- `backend/tests/e2e/test_fluxo_006b.py`: navegador real (criação, erro de sintaxe, expressão de homologação com gabarito, classificação com justificativa, fichamento a partir do resultado, área de trabalho, exportação, reexecução, ausência de controles semânticos).
- Medição de carga: `backend/tests/carga/medir_investigacao.py`.

### Medição de carga (Linux, contêiner; corpus sintético)

Comando: `cd backend && uv run python tests/carga/medir_investigacao.py`. Corpus: 18 PDFs sintéticos, **5.325 páginas** (3 livros de 900 páginas, 4 de 450, 7 relatórios de 90, 3 artigos em inglês em duas colunas, 1 livro de 141 páginas sem camada de texto). Processo único, banco de 64 MB, memória máxima do processo **297 MB** (inclui importação e indexação).

| Estratégia | Páginas encontradas | Guardadas | Execução | Pico Python | Leitura agrupada (50 doc.) |
|---|---|---|---|---|---|
| `("saúde mental" OR "mental health") AND (policial OR police)` | 580 em 17 doc. | 580 | **1,9 s** | 13 MB | 0,36 s |
| `policial AND (estresse OR trauma) NOT militar` | 3 | 3 | 0,04 s | 0,3 MB | 0,01 s |
| `"estresse ocupacional"` | 556 | 556 | 1,4 s | 11 MB | 0,26 s |
| `psicol* AND resili*` | 5.120 | 2.000 (truncada, sinalizada) | 6,1 s | 53 MB | 2,0 s |

Comparação entre duas execuções 0,5 s; reexecução 1,9 s; exportação Markdown 0,07 s e DOCX 0,05 s. Antes da otimização do realce (mesma máquina), a expressão de homologação levava 7,2 s e a de prefixo 20,5 s. O tempo de execução cresce com o número de páginas **guardadas** (montagem de trecho, contexto e trecho sugerido), não com o tamanho do corpus. Medição no contêiner Linux, não no Ryzen 7 5800H do pesquisador.

## O que a etapa 006-C entregou (escala, longevidade e busca semântica local opcional)

Relatório completo: `/mnt/project-files/entregas/v0.4.0-006C/RELATORIO_006C.md` (fora do repositório) e medições em `docs/carga/006C/`.

| Item | Estado |
|---|---|
| Auditoria de escalabilidade com 5 mil e 25 mil páginas (linha de base da 006-B e medição com o código novo) | I, medido no Linux |
| Fim do limite de 2.000 páginas: todas as páginas acessíveis, paginação, montagem sob demanda marcada, classificação/vínculo fora do instantâneo, comparação com conjuntos completos (E63, E64) | I, T |
| Corte silencioso de 200 documentos selecionados na busca simples removido (E75) | I, T |
| Camadas permanente / recuperação / IA; índice semântico separado e reconstruível, fora do backup (E65, E74) | I, T |
| Avaliação de 2 modelos (4 variantes) e escolha de `multilingual-e5-small` int8 (E66) | medido no Linux |
| Instalação explícita com revisão fixa e SHA-256, por download ou pasta local (E67) | I, T (download real testado no Linux) |
| Segmentação literal com pontes entre páginas e conferência do texto (E68) | I, T |
| Índice vetorial int8 + busca exata com escopo; recuperação após interrupção; modelo incompatível recusado (E69) | I, T |
| Mecanismos `semantico` e `hibrido` (RRF) com registro de modelo, revisão e parâmetros (E70) | I, T |
| Indexação semântica incremental, pausar/cancelar/retomar, espera OCR e texto, cede à interface, descarrega o modelo (E71) | I, T |
| Perfis com parâmetros reais e seção de Configurações (E72) | I, T (API); interface compilada, sem teste de navegador próprio |
| Corpus PT/EN sintético com gabarito; comparação P@k/R@k/MRR | medido no Linux; sem revisão científica |
| `scripts/ativar-semantica.cmd` e scripts existentes preservando o extra | sintaxe conferida com PowerShell 7 no Linux; não executado no Windows |

### Testes da 006-C (Linux)
- `tests/test_006c.py`: 15 testes (segmentação, RRF, fim do limite de 2.000 páginas, texto alterado, escopo com mais de 200 documentos, indisponibilidade sem simulação, indexação incremental por escopo, trecho alterado omitido, pausa/cancelamento/retomada/recuperação de interrupção, modelo incompatível, perfis, desativação, migração 0007, concorrência entre thread e requisições, instalador com SHA-256). Os testes semânticos usam um codificador determinístico de teste (não é modelo de linguagem) e são ignorados se o extra `semantica` não estiver instalado.

## Testes executados (Linux, contêiner de desenvolvimento)

| Conjunto | Comando | Resultado |
|---|---|---|
| Servidor (unidade e integração) | `cd backend && uv run pytest -q -p no:cacheprovider` | 006-A: 241 aprovados. **006-B: 286 aprovados** (241 anteriores + 45 de `test_006b.py`). **006-C: 301 aprovados** (286 + 15 de `test_006c.py`, com o extra `semantica` instalado) |
| Navegador real (Chrome) | `cd backend && uv run pytest -q -p no:cacheprovider -m e2e` | 006-A: 6 aprovados. **006-B: 7 aprovados** (inclui `e2e/test_fluxo_006b.py`). **006-C: 8 aprovados** (inclui `e2e/test_fluxo_006c.py`) |
| Tipos da interface | `cd frontend && npx tsc --noEmit -p .` | sem erros |
| Compilação da interface | `cd frontend && npm run build` | concluída |

Testes direcionados exigidos pelo §13 da 006-A e onde estão (os da 006-B estão listados na seção da 006-B):

- citação adulterada: `test_006a::test_citacao_adulterada…` e e2e (botão "Copiar como rascunho", diálogo de pendências);
- edição de citação conferida: `test_006a::test_alterar_citacao_conferida…`;
- exportação com pendências: `test_006a::test_exportacoes_dos_bancos…` e e2e;
- reutilização de fontes: `test_006a::test_reutilizar_fonte_registrada…`;
- edição de conceitos e argumentos: `test_006a::test_editar_conceito…`, `test_editar_argumento…` e e2e;
- fichamento → matriz: `test_006a::test_previa_do_mapeamento…`, `test_v030::test_evi007` e e2e;
- páginas física × editorial: `test_006a::test_pagina_fisica_e_editorial…`;
- rotação sem alterar o PDF: `test_006a::test_rotacao…` (SHA-256 antes/depois) e e2e (orientação do desenho, persistência após recarregar, restaurar);
- navegação durante a indexação: `test_v030::test_07_acoes_interativas_respondem_durante_a_indexacao` (sem mudança nesta etapa);
- compatibilidade com dados da v0.3.0: `test_006a::test_migracao_da_v030…`, `test_conferencia_da_v030_sem_justificativa…`;
- restauração isolada de backup: `test_006a::test_backup_restaurado_em_pasta_isolada…`;
- responsividade dos formulários: e2e em 1280×650 (sem rolagem horizontal no modal e ações visíveis).

Testes antigos alterados por mudança de requisito: ver CHANGELOG, seção "Testes alterados".

## O que a etapa 006-D entregou (consolidação e distribuição)

| § | Item | Estado | Onde |
|---|---|---|---|
| 2 | Tudo o que é tradicional funciona sem o extra `semantica`, sem modelo e sem internet; nenhum import obrigatório de biblioteca opcional | I, T (processo com numpy/onnxruntime/tokenizers bloqueados; suíte em ambiente novo sem o extra e sem rede) | `test_006d::test_programa_inicia_sem_nenhuma_biblioteca_opcional` |
| 3 | int8 × AVX2: emulação Zen 3 (qemu `EPYC-Milan`); autoverificação ao carregar com recomendação da fp32; nunca baixa dois modelos | I, T (emulado; Windows pendente) | `semantica.autoverificar`, `referencia_semantica.json`, E77, `docs/carga/006D/` |
| 3 | Falha do modelo: mensagem, estado "falha do modelo", "Tentar novamente", documentos não marcados como erro | I, T | `ErroModelo`, `DesempenhoSemantica.tsx`, E76 |
| 4 | Memória residual: processo auxiliar (principal ~61 MB do início ao fim; filho ~624 MB e devolvido ao sistema) | I, T, medido | `semantica.CodificadorProcesso`, `semantica_processo.py`, E76 |
| 5 | Histórico além das 2.000: lista compacta v2, impressão por página, trecho preservado/recuperado, aviso de texto alterado, mecanismos da híbrida | I, T | `recuperacao.py`, `investigacao.montar_fora_do_instantaneo`, `preservar_resultado`, migração 0008, E78 |
| 6 | Semântica e híbrida na tela Busca, lexical padrão, k ajustável, aviso, sem limiar | I, T (API e navegador com o modelo real) | `busca_mecanismos.py`, `Busca.tsx`, E79 |
| 7 | Histórico da célula (tela), posição da matriz, vínculos resultado → célula e → definição, histórico e restauração de estratégia, faixa limítrofe curta/longa, exportações abertas no LibreOffice, responsividade, OCR girado, Ruff | I, T | `Evidencias.tsx`, `Investigacao.tsx`, `FonteInfo.tsx`, `abnt.formato_citacao`, E80–E82 |
| 9 | Atualização 0.3.0 → 0.4.0 com backup antes; restauração isolada sem índice semântico | T (teste cruzado com o código real da v0.3.0) | `tests/carga/cruzado_v030_v040.py` |
| 11 | Versão 0.4.0, pacote, manifesto e SHA-256, documentos de entrega | I | `scripts/empacotar.sh`, `docs/ATUALIZACAO_v0.4.0.md`, `docs/HOMOLOGACAO_WINDOWS_v0.4.0.md`, `docs/RELATORIO_v0.4.0.md` |

## Limitações e pendências reais

- **Nada validado no Windows.** A compatibilidade int8 × AVX2 foi verificada por emulação (Zen 3) e é conferida pela autoverificação no próprio computador.
- OCR real com rotação testado só no Linux (Tesseract 5.3.4): a 90° o Tesseract ainda lê; a 180° e 270° só com a rotação de visualização. Sem Tesseract no Windows do PO, o OCR continua não homologado.
- Exportações conferidas por estrutura e abertas no LibreOffice; não abertas no Word/Excel.
- Posição da matriz preservada na sessão do navegador (volta ao início ao fechar o navegador).
- Faixa limítrofe curta/longa (201–319 caracteres) depende da decisão do pesquisador; a estimativa provisória continua 240.
- Equivalência de metadados além de autores ainda é textual (sem distinção de maiúsculas).
- Destaque não é criado diretamente a partir do resultado (os retângulos dependem do visualizador): abre-se a página, cria-se o destaque e depois ele é vinculado.
- Filtro de período usa só o ano aprovado; documentos sem ano ficam fora e são contados à parte.
- Operadores booleanos só em MAIÚSCULAS (E54); em minúsculas são palavras.
- Estratégia lexical com milhares de páginas: 1,5–3,0 s no Linux com 25 mil páginas (meta de 2 s não atendida em todos os casos; reduzir o instantâneo é decisão de produto pendente).
- Corpus de validação semântica pequeno e sintético; não prova validade científica geral.
- A busca rápida semântica/híbrida (tela Busca) não é registrada; para registro reprodutível, usar a Investigação.
- Ruff: os avisos restantes são de estilo ou falsos positivos (ex.: `Depends` do FastAPI, SQL montado só com constantes).
- Backlog de longo prazo (não antecipado): backup incremental, paginação da biblioteca, compactação de vetores, desempenho acima de 100 mil páginas, exportação integral e portabilidade.

## Como retomar

1. `git pull` em `main`; ler este documento, `DECISIONS.md` (E45–E83) e o CHANGELOG.
2. Servidor: `cd backend && uv sync --extra semantica && uv run pytest -q -p no:cacheprovider` (esperado: 319 aprovados; sem o extra, os testes que exigem numpy são ignorados).
3. Interface: `cd frontend && npm ci && npm run build`; navegador: `cd backend && uv run pytest -q -p no:cacheprovider -m e2e` (esperado: 9; o da 006-D usa o modelo real se `EPISTEME_MODELO_SEMANTICO` apontar para ele).
4. Nova mudança de esquema → nova revisão `0009` (nunca editar a 0008 depois de publicada).
5. Não iniciar a v0.5.0 nem IA local sem autorização explícita do PO. Mecanismos de busca ficam em `servicos/recuperacao.py` (lexical) e `servicos/semantica.py` (semântico e híbrido).
6. Medições: `tests/carga/medir_escala.py` (com `--semantica PASTA_DO_MODELO`), `tests/carga/medir_vetores.py`, `tests/qualidade/avaliar_qualidade.py` e `medir_modelos.py`.
