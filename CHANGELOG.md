# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Versões seguem SemVer.

## [0.4.3] — 29/12/2026 — Candidata corretiva: registro das execuções, interface e recuperação (PROMPT 008)

Construída sobre a 0.4.2. **Sem migração** (revisão `0008`), mesmo Python oficial assinado e mesmo caminho de instalação. Testado no Linux; **nada foi executado no Windows nem no Microsoft Office** (roteiro em `docs/HOMOLOGACAO_WINDOWS_v0.4.3.md`). Relatório: `docs/RELATORIO_008.md`.

### Corrigido (P0)
- **Exportação do histórico de execuções** (DOCX e Markdown) vinha resumida e com dados da estratégia atual. Agora sai do registro gravado em cada execução, pela mesma representação usada no comparador e na interface: tabela-resumo seguida do registro completo de cada execução (identificação, data com fuso, versões, expressão original, consulta lexical efetiva, FTS5, consulta semântica, escopo, corpus e assinatura, coberturas textual e semântica, mecanismo, k, fusão RRF distinta do k, modelo, revisão, quantização, segmentação, limite operacional, todas as opções inclusive desligadas, páginas antes/depois e ocultadas por motivo, composição, similaridade, termos). Campos que a versão antiga não gravava aparecem como "não registrado nesta execução"; nada é recalculado (E98, E99).
- **Matriz XLSX/MD**: papel da célula (identificadora do documento × documental que exige fonte), várias fontes numeradas, estado de verificação legível (automática por localização literal × conferida pelo pesquisador × pendente), origem do texto legível ("Camada de texto do PDF") e proteção contra fórmulas (E100).

### Corrigido (P1)
- Similaridade mínima: aceita digitar "0", "0.", "0,85", colar e apagar, sem perder o valor; diz quando nenhum limiar está aplicado; "Remover limiar" (E101).
- "Mostrar trecho inteiro" só quando o trecho transborda; "Copiado" só quando a cópia ocorreu (E102).
- Ordenação "por documento e página" também na semântica e na híbrida; sem seletor desabilitado quando agrupado (E102).
- Palavras funcionais em frases entre aspas: o diagnóstico diz "preservadas pela sintaxe" em vez de "nenhuma palavra funcional" (E103).
- Comparador: rótulos em português, valores de A e B, diferenças separadas em configuração, corpus/cobertura e diagnóstico (E98).
- Resumo das opções no histórico remete a uma nova execução (o registro não muda) (E103).
- Tabela do comparador sem rolagem horizontal em janelas estreitas.

### Adicionado
- Heurística de tipo de página v2: páginas mistas (não ocultadas pelo filtro de referências), continuação de listas, estilos autor-data e numérico, cabeçalhos/rodapés repetidos; versão gravada na execução (E104).
- Opção explícita "termos discriminativos" e diagnóstico de frequência dos termos na biblioteca (E105).
- Avaliação reprodutível 0.4.2 × 0.4.3 (P@5, P@10, R@10, MRR, nDCG@10) com casos de página mista, booleana com NOT e consulta ambígua: `tests/qualidade/`, resultados em `docs/carga/008/`.
- Medições 25 mil páginas 0.4.2 × 0.4.3 (`tests/carga/medir_008.py`) e teste cruzado real 0.4.2 ↔ 0.4.3 (`tests/carga/cruzado_v042_v043.py`).

### Testes
- Novos: `tests/test_008.py`, `tests/e2e/test_fluxo_008.py`, dois testes de scripts (caminhos com espaços e acentos; nenhum script exige administrador).
- Linux: 367 de backend + 11 de navegador; ambiente limpo sem o extra semântico e sem rede: 344 + 23 pulados; sem Tesseract: 364 + 3 pulados.

### Desempenho
- Classificação de tipo de página lê as páginas vizinhas só para páginas candidatas e guarda o resultado em memória (E107): com 25 mil páginas, busca com filtro de tipos 510 → 479 ms (mediana), mesmo resultado.
- O diagnóstico de frequência dos termos acrescenta cerca de 30 ms à busca semântica com 25 mil páginas (106 → 134 ms, mediana).

## [0.4.2] — 29/12/2026 — Compatibilidade com o Controle Inteligente de Aplicativos do Windows 11 (PROMPT 007-A)

Correção emergencial da 0.4.1. **Sem funcionalidades novas e sem migração** (revisão `0008`). Testado no Linux; a compatibilidade com o Smart App Control só será declarada após homologação no Windows com a proteção ativa. Causa e alternativas: `docs/RELATORIO_007A.md`.

### Corrigido
- O Episteme não iniciava com o Smart App Control ativo: `backend\.venv\Scripts\episteme.exe`, lançador gerado pelo uv na instalação, não tem assinatura e era bloqueado (evento 3077). Os scripts passam a executar `python -m episteme`; `[project.scripts]` foi removido e o lançador não é mais gerado (E95).
- O Python baixado pelo uv também não tem assinatura: a instalação passa a exigir e conferir o **Python 3.14 oficial** (python.org, assinado), nunca baixa um Python sem assinatura e só se declara concluída se o Python do ambiente estiver assinado e executar (E96).
- `iniciar.ps1` terminava com erro de variável indefinida (`$LASTEXITCODE`) quando o processo não iniciava, e a janela do atalho fechava sem explicação. Todos os scripts usam uma execução segura que trata processo ausente ou bloqueado, explicam o bloqueio sem sugerir desativar proteções, mantêm a janela aberta (e o `iniciar` mostra uma caixa de mensagem) e registram erros em `registro-scripts.txt` sem nome de usuário (E97).

### Adicionado
- `scripts\diagnosticar.cmd`: diagnóstico somente leitura (estado do Smart App Control, Pythons e assinaturas, comparação das pastas de versões instaladas, eventos 3076/3077/3033).
- Backup automático dos dados existentes no `instalar.cmd`, antes do primeiro início da versão.

### Testes
- Novo `tests/test_scripts_windows.py` (9 testes com PowerShell: sintaxe, ausência de lançadores, mensagens, falhas de inicialização simuladas, registro sem dados pessoais, instalação sem Python).

## [0.4.1] — 21/12/2026 — Estabilização, interface, recuperação e desempenho (PROMPT 007)

Versão única a partir da 0.4.0. **Sem migração**: o esquema continua na revisão `0008`, e os dados, modelos, configurações e índices da 0.4.0 são usados como estão. Pacote `Episteme-v0.4.1.zip` sem modelos de IA. Testado no Linux; **nada foi executado no Windows nem no Microsoft Office** (homologação em `docs/HOMOLOGACAO_WINDOWS_v0.4.1.md`).

### Corrigido
- **P0 — ativação semântica com um único modelo** (E84): a tela dizia "nenhum instalado" e desabilitava a ativação quando havia exatamente um modelo e nenhuma escolha gravada. Agora instalado, escolhido, carregado na memória e ativado são estados distintos; com um único modelo completo ele é usado ao ativar (e a escolha é gravada); com vários, a escolha é explícita; instalação incompleta, modelo escolhido ausente e dependências ausentes têm mensagens próprias. A verificação da instalação confere existência e tamanho dos arquivos (o SHA-256 continua conferido na instalação e a fidelidade pela autoverificação ao carregar). Nada é ativado nem indexado sozinho. A variável `EPISTEME_MODELO_SEMANTICO` deixa de ser necessária (continua aceita).
- Tela **Sobre esta versão** e rodapé: a busca semântica local opcional existe desde a v0.4.0; o que não está incluído é IA generativa.
- **XLSX** (E91): texto aparecia cortado no Excel/LibreOffice porque as células não tinham estilo efetivo (quebra de linha e alinhamento no topo não chegavam a todas as células) e as alturas de linha não acompanhavam o conteúdo. Agora todas as células de todas as abas, inclusive a **Rastreabilidade**, têm estilo explícito com quebra e topo, larguras calculadas pelo conteúdo (até 100 caracteres para textos longos), alturas calculadas até o limite do formato (409 pt), cabeçalho, filtro e painel congelado. O que não cabe nunca é cortado em silêncio: células acima do limite de 32.767 caracteres recebem a marca "[TEXTO CORTADO NA PLANILHA: …]" e, com as células mais altas que 409 pt, são listadas na aba "Notas da exportação".
- Rolagem horizontal nas Configurações em janelas estreitas (480 px, equivalente a zoom de 200% numa tela de 1366 px): rótulos e botões longos quebram linha.

### Adicionado
- **Barras de busca** (E85): campo de consulta largo e botão Buscar na mesma linha, opções numa segunda linha; Enter executa; trocar a modalidade ou as opções não busca sozinho (aviso "clique em Buscar para aplicar"); consulta e escopo preservados.
- **Configurações de desempenho** responsivas: grade de propriedades (situação, dependências, modelos instalados, modelo em uso, modelo na memória), perfis em cartões e opções avançadas recolhíveis.
- **Resultados** (E92): títulos longos sem estourar a largura (duas linhas, título completo ao passar o mouse); prévia do trecho expansível ("Mostrar trecho inteiro"); destaque mais legível nos dois temas; "Copiar trecho" copia o texto literal; contagem rotulada "ocorrência(s) dos termos".
- **Investigação**: seletor de execuções largo com estratégia, versão, mecanismo, data e total; nome da estratégia separado da expressão; registro técnico da execução recolhível (modelo, fusão, limite, expressão FTS5, corpus, versão); avisos sempre visíveis; alternância "Agrupar por documento" × "Relevância global".
- **Comparador de execuções** (E86): identificação das execuções A e B, resumo de páginas e documentos (só em A, só em B, nas duas, totais), abas por grupo com documentos agrupados e paginados (20 por vez, sem limite de 500), mensagem para grupo vazio e tabela das diferenças de corpus, cobertura, mecanismo e parâmetros. Contagens não indicam qualidade; o histórico não é alterado.
- **Opções de recuperação** explícitas e registradas (E87–E89): ignorar palavras funcionais em consultas naturais (mostrando quais foram ignoradas); ocultar prováveis listas de referências e páginas pré-textuais (classificação conservadora, nada sai do índice); na semântica, exigir algum termo da consulta e similaridade mínima escolhida pelo pesquisador. Nenhuma vem ligada; cada uma informa quantas páginas ocultou; a execução grava as opções e a reexecução as preserva.
- **Diagnóstico semântico** (E89): similaridade máxima, mediana e mínima das páginas e presença dos termos da consulta nelas; aviso quando nenhuma página semântica contém os termos (controle negativo), distinguindo "nenhuma coincidência lexical" de "nenhum resultado relevante". Sem limiar universal.
- **Transparência da híbrida** (E90): páginas encontradas pelos dois mecanismos, só pela lexical e só pela semântica; o k (trechos semânticos candidatos) fica separado da constante de fusão RRF (60).
- Aviso de **operadores em minúsculas**: "ou"/"e"/"não" minúsculos continuam palavras comuns (E54), mas a validação e a busca avisam como escrever o operador.
- Exportação da **matriz** em XLSX: para cada coluna de documento, coluna de referência ABNT montada só com metadados aprovados ("[REFERÊNCIA INCOMPLETA: …]" quando faltam dados).

### Alterado
- Versão 0.4.1 em `pyproject.toml`, `episteme/__init__.py` e `package.json` (E93).
- `GET /api/investigacoes/{id}/comparar` devolve também `totais`, `documentos_com_paginas` e `diferencas`, e as listas só com `listas=true` (o formato anterior continua igual); nova rota paginada `…/comparar/grupo`.

### Desempenho (25 mil páginas, mesmo acervo, Linux; detalhes no RELATORIO_007)
- Executar estratégia ampla (E94): o realce passou a ler o texto só até a primeira ocorrência (trecho sugerido) e até o fim do primeiro bloco (contexto), com resultado idêntico. Palavra comum com 18.074 páginas: 1.914 → 1.382 ms; booleana: 2.345 → 1.763 ms; híbrida: 2.231 → 1.755 ms (medianas). Meta de 2 s para estratégia atendida no Linux.
- Comparação de execuções (contagens): 1.120 ms → 16 ms.
- Busca semântica rápida: 93 → 145 ms (diagnóstico e classificação das páginas; meta 5 s). Primeira busca com ocultação de tipos: classifica as páginas sem cache (p95 2,1 s); depois ~0,5 s.

### Testes
- Novos: `tests/test_007.py` (21 testes, inclusive equivalência das otimizações) e `tests/e2e/test_fluxo_007.py` (navegador, com o modelo real quando disponível: ativação com um modelo sem a variável de ambiente, barras, opções, diagnóstico, comparador e cinco larguras de janela).
- Alterados por mudança de requisito: `test_006c`/`test_fluxo_006c` (textos da situação do modelo e da alternância de agrupamento), `test_sistema` (texto da IA).
- Avaliação de qualidade com consultas negativas e página de referências/pré-textuais (`tests/qualidade/`), e medição comparativa (`tests/carga/medir_007.py`).

## [0.4.0] — 20/12/2026 — Consolidação, estabilidade e distribuição (etapa 006-D)

Fecha a v0.4.0 (etapas 006-A, 006-B, 006-C e 006-D). Revisão de esquema `0008`. Atualização direta da 0.3.0 (revisões 0005 a 0008 em sequência, com backup automático antes). Pacote `Episteme-v0.4.0.zip` sem modelos de IA. Testado no Linux; **nada foi executado no Windows** (homologação em `docs/HOMOLOGACAO_WINDOWS_v0.4.0.md`).

### Adicionado
- Busca **semântica** e **híbrida** opcionais também na tela **Busca no conteúdo** (E79): lexical continua o padrão; k ajustável; mesmos escopos, agrupamento e paginação; mecanismo que encontrou cada página e similaridade; aviso de que similaridade não é confiabilidade científica; sem limiar.
- Modelo de embeddings em **processo auxiliar** (E76): ao liberar o modelo, a memória volta ao sistema (o processo principal fica em ~61 MB); falha do modelo vira mensagem e estado "falha do modelo" com "Tentar novamente", sem derrubar o programa nem marcar documentos como erro.
- **Autoverificação** do modelo ao carregar (E77), com vetores de referência de precisão completa; se a variante int8 não for fiel neste processador, a semântica é recusada com a recomendação da variante fp32. O processador fica registrado em cada execução semântica. "Modelo em uso" pode ser escolhido quando há mais de um instalado.
- Histórico de resultados além das 2.000 páginas (E78): mecanismos da híbrida e trecho semântico preservados para todas as páginas; trecho **preservado na execução**, **preservado depois** (ao classificar ou vincular) e **recuperado agora** diferenciados na tela e na exportação; comparação do texto por página com aviso quando mudou.
- Histórico de versões da **estratégia** com "Restaurar como nova versão" (E81).
- Histórico detalhado da **célula** (valor, natureza, observação, motivo, "Copiar para o editor").
- Formato da citação direta com **faixa limítrofe** (201–319 caracteres) marcada "a confirmar" e decisão do pesquisador curta/longa, versionada sem invalidar a conferência (E80).

### Corrigido
- A grade da matriz voltava ao início ao navegar: posição de rolagem, célula aberta e modo expandido agora são preservados (E82).
- Rolagem horizontal em janela estreita (400 px) na barra da tela Busca e nas abas da Investigação.
- Rodapé dizia "IA local: não incluída nesta versão", ambíguo agora que existe a busca semântica local opcional; passa a dizer "IA generativa: não incluída nesta versão" (teste de navegador ajustado).

### Alterado
- Versão 0.4.0 em `pyproject.toml`, `episteme/__init__.py` e `package.json` (fecha a E53).
- Ruff: só riscos reais revisados; nenhum encontrado. Removidas 3 importações e 1 variável sem uso.

### Testes
- Novos: `tests/test_006d.py` (18 testes: independência da IA em processo com as bibliotecas opcionais bloqueadas, processo auxiliar, falhas do modelo, autoverificação, histórico além do instantâneo, lista compacta v1/v2, migração 0008, busca rápida semântica/híbrida, vínculos de resultado → célula e → definição com natureza preservada, restauração de estratégia, formato limítrofe, estrutura das exportações DOCX/XLSX/MD, OCR de página invertida com Tesseract real) e `tests/e2e/test_fluxo_006d.py` (navegador; usa o modelo real quando configurado).
- Teste cruzado real com o código da v0.3.0 (`tests/carga/cruzado_v030_v040.py`).
- Alterados por mudança de requisito: revisão esperada `0007` → `0008`; em `test_006c`, a página fora do instantâneo selecionada passa a ser preservada e a alteração de texto é feita pelo ORM (para atualizar a impressão da página).

## [0.4.0 — em desenvolvimento] — etapa 006-C — 19/12/2026 — Escala, longevidade e busca semântica local opcional

Etapa sem pacote de distribuição, sem instalador novo, sem IA generativa. Revisão de esquema `0007` (migração testada ida e volta a partir da 0006). Testado só no Linux; nada foi executado no Windows.

### Adicionado
- Busca semântica local **opcional** (E65–E73): modelo de embeddings `intfloat/multilingual-e5-small` (ONNX, CPU), instalado só por ação explícita do pesquisador (`scripts/ativar-semantica.cmd` ou `python -m episteme.instalar_modelo`), com revisão fixa e SHA-256 conferido; dependências opcionais (extra `semantica`: onnxruntime, tokenizers, numpy).
- Indexação semântica incremental por escopo (documentos, projeto, coleções, biblioteca), em segundo plano, com pausa, cancelamento, retomada após fechar o programa, erros por documento e progresso real; não começa sozinha e, por padrão, espera o OCR e a indexação de texto.
- Índice vetorial separado e reconstruível (`indices/semantico/<modelo>/`), int8, lido sob demanda; detecção de modelo/dimensão incompatível e de texto alterado desde a indexação.
- Mecanismos `semantico` e `hibrido` (fusão RRF) nas estratégias de investigação, com trechos literais, página física/editorial, acesso ao PDF, mecanismos que encontraram a página e similaridade explicada (sem percentual de confiança); a execução registra modelo, revisão, segmentação, parâmetros, cobertura do índice e limite operacional.
- Configurações → **Desempenho e busca semântica**: ativar/desativar, perfis Econômico/Equilibrado/Alto desempenho (núcleos, tamanho de lote, pausa), liberar a memória do modelo (automático após inatividade ou por botão), escopo e controle da indexação, estado do índice e erros.
- Ferramentas de medição: `tests/carga/medir_escala.py` (5 mil a 25 mil páginas, com indexação semântica, interrupção e retomada), `tests/qualidade/` (corpus PT/EN sintético com gabarito, comparação P@k/R@k/MRR, velocidade e memória dos modelos).

### Corrigido
- **Limite de 2.000 páginas por execução** (E63, E64): todas as páginas encontradas ficam acessíveis, com paginação; as que estão além do instantâneo detalhado são montadas ao abrir e marcadas, com aviso se o documento mudou. Classificar e vincular funcionam também para elas. A comparação entre execuções usa os conjuntos completos.
- Busca simples com documentos selecionados: só os 200 primeiros eram considerados internamente (corte silencioso); agora todos (E75).
- Encontrado durante a medição: consulta ao estado da busca semântica enquanto a thread de indexação gravava podia falhar (conexão SQLite compartilhada sem trava); corrigido e coberto por teste.

### Alterado
- `scripts/instalar.ps1`, `atualizar.ps1` e `testar.ps1` mantêm as dependências opcionais quando já há modelo instalado (sem modelo, nada muda).
- Leitura de resultados da investigação: até 2.000 por pedido (antes também), padrão 100; agrupado pagina por documento com até 50 páginas por documento e indicação das omitidas.

### Testes alterados (mudança de requisito, não para "passar")
- Revisão de esquema esperada `0006` → `0007` em `test_atualizacao`, `test_sistema`, `test_migracao`, `test_migracao_0003`, `test_006a` e `test_006b`.
- `test_006b::test_modelos_de_revisao_sao_estruturas_editaveis_sem_julgamentos_automaticos`: a lista de mecanismos agora inclui `semantico` e `hibrido` marcados como indisponíveis; o teste confere que só o lexical está disponível sem modelo.

## [0.4.0 — em desenvolvimento] — etapa 006-B — 19/12/2026 — Módulo de Investigação

Etapa sem pacote de distribuição, sem instalador, sem IA e sem busca semântica. Revisão de esquema `0006` (migração testada ida e volta a partir de bancos 0005 da etapa 006-A). Testado só no Linux.

### Adicionado
- Investigações por projeto: título, questão, objetivo, problema, hipóteses (texto do pesquisador, não verificado), conceitos centrais, referenciais, observações metodológicas, estado, datas; edição versionada, arquivamento e reutilização em outro projeto por ação explícita (cópia sem execuções, classificações ou vínculos).
- Estratégias de busca com listas de termos planejados (descritores, palavras-chave, sinônimos, termos relacionados, traduções, inclusão, exclusão, expressões exatas, combinações) e expressão booleana com AND/OR/NOT (também E/OU/NÃO e `-termo`), aspas, parênteses e prefixo `*`; validação em tempo real com mensagem e posição do erro (E54). Edição versionada.
- Escopo documental: projeto ou biblioteca inteira, coleções (com subcoleções), etiquetas, documentos selecionados, tipos e período, com prévia, contagem de documentos sem ano/tipo e aviso de corpus não pesquisável (E55).
- Execuções registradas e imutáveis com instantâneo dos resultados, cobertura, assinatura do corpus, mecanismo, versão e revisão de esquema; reexecução da mesma expressão e escopo como registro novo; aviso quando o corpus mudou (E56, E57).
- Resultados agrupados por documento com trecho, contexto, páginas física e editorial, origem do texto, acesso ao PDF na página; classificação manual (pendente, relevante, não relevante, contextual, excluído com justificativa, aprofundamento) com histórico (E58); comparação de conjuntos entre execuções.
- Registros derivados de um resultado: anotação, novo fichamento, item em fichamento existente, definição de conceito, evidência de argumento, fonte de célula de matriz e vínculo de destaque, todos pela fonte comum da 006-A e com rastreabilidade (E59).
- Área de trabalho: questão, estratégias, resultados selecionados, excluídos com justificativas, registros vinculados, notas por tipo (dúvida, pendência, nota metodológica, contraponto, contradição, lacuna, interpretação alternativa).
- Modelos de revisão como protocolos editáveis (E61); exportação DOCX/Markdown da investigação com as regras de integridade da 006-A (E62).
- Busca simples: consultas com parênteses passam a ser aceitas (mesmo analisador da Investigação); sem parênteses, nada muda.
- Interface de serviço de busca (`MecanismoBusca`) com só o mecanismo lexical registrado, como preparação para busca semântica/híbrida futura, sem controles na interface (E60).
- Menu: "Investigação" deixou de ser "Planejado".
- Medição de desempenho: `tests/carga/medir_investigacao.py`.

### Alterado
- Realce de termos (`busca._realces`): mesma regra de comparação, com memória da forma dobrada das palavras e descarte rápido; a execução de estratégias ficou cerca de 3 vezes mais rápida em corpus de milhares de páginas. Os testes da busca simples continuam passando sem alteração.

### Testes alterados (mudança de requisito, não para "passar")
- Revisão de esquema esperada `0005` → `0006` em `test_atualizacao`, `test_sistema`, `test_migracao`, `test_migracao_0003` e `test_006a::test_backup_restaurado_em_pasta_isolada_preserva_campos_da_006a`.

## [0.4.0 — em desenvolvimento] — etapa 006-A — 18/12/2026 — Integridade das citações e estabilização

Etapa sem pacote de distribuição, sem instalador e sem IA generativa. Revisão de esquema `0005` (migração testada a partir de bancos 0004 da v0.3.0). Testado só no Linux.

### Corrigido
- Citação direta "Não localizada" podia ser copiada como citação ABNT válida. Agora a cópia e a exportação definitivas são recusadas pelo servidor (409, com as pendências); só o rascunho marcado é permitido (E45).
- Fichamento teórico importado na matriz caía em "Resultados" e Autor/ano ficava vazio. Agora há prévia com mapeamento escolhido pelo pesquisador; autor/ano vem dos metadados aprovados (E50).
- "Favorávei" → "Favorável" (rótulos no singular e no plural passaram a ser mapas próprios).
- Formulários e modais desalinhados (importação, fichamentos, matrizes, linha, célula, conceitos, argumentos): corrigidas as quatro causas estruturais nos componentes comuns (E49).
- Em fichamentos de paráfrase/síntese/interpretação, o texto do documento era gravado como texto do pesquisador; agora a redação do pesquisador é campo próprio e o trecho fica como apoio.
- Camada de texto do PDF.js desalinhada em páginas com rotação (agora há as regras de rotação do PDF.js).

### Adicionado
- Conferência humana com resultado (confere / não confere), justificativa obrigatória quando a conferência automática diverge, invalidação e versão ao alterar trecho, documento ou página (E46).
- Seletor de fonte comum: nova fonte, fonte já registrada (reuso por cópia vinculada, E47) ou destaque/anotação; correção de fonte com histórico.
- Conceitos: renomear, editar definição (texto, natureza com "síntese", autor, ano, referencial, observações, fonte), editar relações, histórico. Corrigir uma citação direta digitada errado não exige excluir.
- Argumentos: editar enunciado, reclassificar evidência com justificativa, editar notas, histórico; contagens com aviso de que não indicam veracidade.
- Matrizes: estados vazia / não informado / não se aplica; largura de coluna ajustável e salva; cabeçalho e primeira coluna fixos; expandir células; editor lateral grande; natureza "metadado".
- Metadados: preenchimento direto dos campos ausentes na revisão, aprovação de várias sugestões de uma vez, origem da sugestão em destaque, organizadores e editores separados dos autores, alerta de divergência só quando os elementos são comparáveis.
- Importação: resumo do destino antes de confirmar, nomes longos de projeto sem quebrar o layout; fila de trabalho com barras de progresso por contagens reais.
- Visualizador: girar 90° nos dois sentidos, restaurar, por documento ou só a página; persistido; destaques preservados; PDF intocado (E51). OCR pode considerar a rotação.
- Exportação: chamada ABNT NBR 10520:2023 (caixa mista, até 3 autores), citação curta/longa (E48), modo rascunho com pendências, XLSX com larguras, quebra, alturas, filtros e coluna de integridade (E52).

### Testes alterados (mudança de requisito, não para "passar")
- Revisão de esquema esperada `0004` → `0005` em `test_atualizacao`, `test_sistema`, `test_migracao` e `test_migracao_0003`.
- `test_v030::test_14`: conferir uma citação não localizada sem justificativa agora é recusado (400); com justificativa, aceito.
- `test_v030::test_18`: chamada em caixa mista conforme NBR 10520:2023.
- `test_v030::test_evi007`: sem mapeamento, nada vai para "Resultados"; com mapeamento explícito, a célula é documental com fonte.
- `test_organizacao::test_estado_de_leitura`: a resposta inclui `rotacao` e `rotacoes`.
- `e2e/test_fluxo_v030`: novos rótulos do resumo de importação, conferência por botões, exportação por botão e prévia do mapeamento.

## [0.3.0] — 18/12/2026 — Biblioteca consolidada, OCR local, fichamentos e matriz de evidências (PROMPT 005)

Revisão de esquema `0004` (migração automática com backup prévio; o índice de busca é reconstruído sem reextrair texto). Nenhum modelo de linguagem, embedding, banco vetorial ou agente de IA. Atualização direta apenas a partir da v0.2.1.

### Corrigido
- SIS-002: a interface travava durante a indexação de muitos PDFs. Causa reproduzida e medida no Linux: extração e normalização dentro de uma transação de escrita longa (gravar estado de leitura chegava a 5 s) e contagem de ocorrências da busca em Python (busca de 3,2 s de mediana durante a indexação). Agora a indexação grava em lotes curtos, cede a vez às ações da interface e a contagem usa expressões regulares: com 5.571 páginas, as ações interativas ficaram entre 3 e 25 ms de mediana e a busca em 0,6 s durante a indexação.
- INT-007: livros sem nenhum texto apareciam como "Pesquisável". Agora há sete estados (Aguardando indexação, Indexando, Pesquisável, Parcialmente pesquisável, Não pesquisável — requer OCR, Indexação interrompida, Falha de indexação), com páginas totais, pesquisáveis e sem texto; estados sem texto não usam a cor de sucesso.
- BIB-013: o Crossref acusava divergência em "John M. Violanti" × "Violanti, John M."; a comparação de autoria agora é por classes e só acusa divergência real.
- BIB-012: importar com um projeto ativo vinculava tudo ao projeto sem aviso; o destino agora é escolhido e mostrado antes de confirmar (padrão: só a biblioteca central).
- BIB-011: unificação de etiquetas com falha intermitente (não reproduzida). Corrigidas as causas possíveis encontradas: filtro apontando para etiqueta incorporada (agora avisa e limpa o filtro), prévia que continuava valendo depois de mudar a seleção (agora é descartada) e bloqueios de escrita durante a indexação (eliminados pelo SIS-002).
- O backup feito pela v0.3.0 antes da migração agora é restaurável pela v0.2.1 sem acusar divergência falsa de contagem (achado do teste cruzado).

### Adicionado
- INT-005: página física e página editorial nos resultados de busca, com a origem (confirmada pelo pesquisador, página dupla não confirmada, sem numeração, rótulo do PDF não conferido, não identificada); confirmação da página editorial por trecho.
- INT-006: formas alternativas de hifenização indexadas só para recuperação (o texto exibido não muda); a busca avisa quando a página foi encontrada só pela forma alternativa.
- BIB-009: OCR local opcional com o Tesseract instalado pelo pesquisador (português e inglês), sob demanda: só páginas sem texto, páginas escolhidas ou documento inteiro; pausa, retomada, cancelamento e falha por página; texto de OCR guardado à parte com ferramenta, versão, idioma, parâmetros e confiança média; PDF e SHA-256 preservados. Nada é baixado.
- SIS-002: fila de trabalho no rodapé (documento atual, páginas, pendentes, erros, tarefas de OCR), pausa da indexação persistente entre reinícios.
- BIB-010: coleção inclui subcoleções por padrão, contando documentos distintos; opção "somente vinculados diretamente".
- BIB-012: vínculo e desvínculo de documentos a projetos em lote, com prévia; desvincular não exclui nada.
- BIB-014: tela de revisão de metadados (incompletos, sugestões lado a lado com a origem, alertas, duplicatas, navegação entre documentos, abrir o original).
- BIB-015: nome do arquivo como nome provisório de exibição, nunca como título.
- BIB-016: campo "Total de páginas (livro)" separado do intervalo de páginas; valores existentes preservados e sinalizados para revisão.
- UX-013 a UX-018: menu recolhível em modo ícones; lateral da biblioteca redimensionável, com pesquisa de coleções e alvos maiores; paginação editorial acessível pela barra do visualizador; marcadores técnicos do PDF sinalizados, com renomear, ocultar e marcadores manuais (PDF intocado); grupos de resultados recolhíveis e ordenáveis (relevância, título, ano, ocorrências); contexto em formato de leitura com o texto bruto disponível; distinção entre filtrar a lista e buscar no conteúdo.
- Fichamentos (FIC-001 a FIC-006): seis modalidades (bibliográfico, de conteúdo, de citações, crítico, metodológico, temático) e modelos próprios pela API; itens tipados (citação direta, paráfrase, síntese, interpretação, comentário crítico, hipótese, questão); criação a partir de trecho selecionado, destaque ou anotação; fonte rastreável com conferência automática em níveis e conferência humana; versões; reutilização em outro projeto com origem; filtros por projeto, modalidade, estado, tema, autor e texto.
- Evidências (EVI-001 a EVI-007): matrizes com modelos (caracterização de estudos, revisão de literatura, conceitual, argumentos, documental, livre), colunas tipadas, natureza de cada célula, várias fontes por célula, sinalização de célula sem fonte, versões, linha criada a partir de fichamento; banco de conceitos (definições lado a lado, relações declaradas, sem consolidação); banco de argumentos (evidências favoráveis, contrárias, contextuais e limitadoras, notas separadas, contagens com aviso).
- Exportação: fichamentos e bancos em DOCX e Markdown; matrizes em XLSX (com abas de rastreabilidade e referências) e Markdown; cópia de citação com referência ABNT. Referências e chamadas ABNT usam só metadados aprovados; o que falta é listado como pendência.
- Testes: 32 testes de backend novos (`test_v030.py`, testes 1 a 22 do PROMPT 005 e complementos), um fluxo de ponta a ponta novo, corpus sintético (livros, duas colunas, páginas só com imagem, PDFs sem texto) e teste de carga com 24 PDFs e 5.571 páginas.

### Alterado
- Os testes que conferem a revisão do banco passaram de `0003` para `0004` (7 asserções); o teste da biblioteca grande da v0.2.1 passou a pedir `somente_diretos=true` na contagem direta e ganhou a verificação hierárquica (BIB-010 mudou o comportamento padrão); os testes de navegador anteriores confirmam o destino no diálogo de importação e usam os rótulos novos ("pág. física", "Parcialmente pesquisável"). Nenhum teste foi removido ou desativado.
- Menu "Evidências" deixou de ser "Planejado".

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
