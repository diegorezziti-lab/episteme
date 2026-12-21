# Relatório da entrega — PROMPT 007 — Episteme v0.4.1

Data: 21/12/2026. Versão única a partir da 0.4.0 homologada. Esquema do banco **inalterado** (revisão `0008`, sem migração). Tudo o que está abaixo foi executado **no Linux** (contêiner de desenvolvimento); **nada foi executado no Windows nem no Microsoft Office**.

Legenda: **Implementado** = código entregue; **Testado** = teste automatizado executado e aprovado; **Medido** = número obtido em execução real; **Validado** = conferido manualmente; **Pendente** = depende da homologação no Windows.

## 1. Escopo

| Item do PROMPT 007 | Implementado | Testado (Linux) | Observação |
|---|---|---|---|
| §3 P0 ativação com um único modelo | Sim | Sim (unidade com 0, 1, vários modelos, instalação incompleta, ativação inicial, reinício; navegador com o modelo real, sem a variável) | Pendente no Windows, sem `EPISTEME_MODELO_SEMANTICO` |
| §3 tela "Sobre esta versão" | Sim | Sim | — |
| §4 barras de busca (campo largo, Enter, sem busca ao trocar modalidade, consulta/escopo preservados) | Sim | Sim (navegador) | — |
| §4 Configurações responsivas | Sim | Sim (navegador, 1366/1100/910/683/480 px) | Zoom real no Windows pendente |
| §4 resultados (títulos longos, prévia expansível, destaque, copiar trecho) | Sim | Parcial (navegador cobre títulos e prévia; a cópia para a área de transferência não é verificável no navegador sem interface) | Colar no Word: homologação |
| §4 Investigação (seletor, estratégia × expressão, registro técnico, avisos, alternância) | Sim | Sim (navegador) | — |
| §5 comparador | Sim | Sim (unidade: vazio, parcial, 45 documentos paginados; navegador) | — |
| §6 palavras funcionais opcionais | Sim | Sim | Efeito nulo no corpus sintético de avaliação (§3 abaixo) |
| §6 operadores minúsculos | Aviso (mantida a E54) | Sim | — |
| §6 referências/pré-textuais/cabeçalhos | Referências e pré-textuais sim; **cabeçalhos/rodapés não** | Sim (sintético) | Heurística não validada em acervo real |
| §6 controle negativo sem limiar universal | Sim (diagnóstico + opções explícitas) | Sim (unidade, navegador, avaliação) | — |
| §6 transparência da híbrida, k × RRF | Sim | Sim | — |
| §6 avaliação P@5/R@k/MRR antes/depois com negativas | Sim | Medido | Corpus sintético escrito pela engenharia |
| §7 XLSX estilos efetivos, Rastreabilidade, identificação completa | Sim | Sim (estrutura OOXML; renderizado no LibreOffice) | **Excel pendente** |
| §7 DOCX/MD sem alteração | Sem alteração | Testes da 006-A/B/C/D aprovados | — |
| §8 escalabilidade 25 mil páginas | Medido; 1 gargalo otimizado | Medido | ~100 mil: não medido (§5) |
| §9 local, offline, compatível com 0.4.0 | Sim | Sim (sem rede; teste cruzado real ida e volta) | `atualizar.cmd` no Windows pendente |

## 2. Testes efetivamente executados (Linux)

| Conjunto | Resultado |
|---|---|
| Backend completo, com o extra semântico | 340 aprovados (mais 10 de navegador, rodados à parte) |
| Navegador (Chrome), todos os fluxos, com o modelo real multilingual-e5-small-qint8 | 10 aprovados de 10 (inclui o novo `test_fluxo_007`) |
| Ambiente limpo, sem o extra semântico e **sem rede** | 319 aprovados, 21 pulados (os que exigem numpy/onnxruntime e os de OCR real); a parte sem IA funciona sem rede |
| Teste cruzado real 0.4.0 → 0.4.1 → 0.4.0 (`tests/carga/cruzado_v040_v041.py`) | Nenhuma diferença nos dados nas duas direções; execução gravada pela 0.4.1 legível na 0.4.0; backup da 0.4.1 listado na 0.4.0 |
| Dados de escala da 0.4.0 (25 mil páginas, índice semântico de 109.525 trechos) abertos pela 0.4.1 | Sem migração nem reindexação; todas as operações medidas funcionaram |
| Pacote extraído (`Episteme-v0.4.1.zip`) | 665 arquivos, sem modelos; extraído, dependências instaladas e 340 testes aprovados; aceito pelo verificador de atualização da v0.4.0 (`atualizacao verificar`: versão 0.4.1, revisão 0008, SHA-256 conferido) |

Testes antigos alterados por mudança de requisito (não por conveniência): textos da situação do modelo (`test_006d`, `test_fluxo_006c`), rótulo da alternância de agrupamento (`test_fluxo_006c`), texto sobre IA (`test_sistema`).

Durante os testes de navegador foram encontrados e corrigidos três casos de rolagem horizontal em janela estreita (Configurações a 480 px, opções da Busca e editor de fichamento a 400 px).

## 3. Avaliação de recuperação (antes × depois)

Corpus sintético de 23 documentos / 41 páginas (inclui uma dissertação com ficha catalográfica, sumário e duas páginas de referências), 18 consultas positivas e 3 negativas, modelo `multilingual-e5-small-qint8`, k = 20. Arquivo: `docs/carga/007/qualidade-e5-small-qint8.json`.

| Configuração | P@5 | R@10 | MRR | Referências/pré-textuais no top 10 (soma) |
|---|---|---|---|---|
| Lexical (antes) | 0,167 | 0,321 | 0,556 | 23 |
| Lexical + ocultar referências/pré-textuais | 0,167 | 0,321 | 0,667 | 0 |
| Lexical, consulta natural | 0,100 | 0,206 | 0,380 | 14 |
| Lexical natural + ignorar palavras funcionais | 0,100 | 0,206 | 0,380 | 14 |
| Semântica (antes) | 0,300 | 0,740 | 0,707 | 59 |
| Semântica + ocultar | **0,344** | **0,793** | 0,831 | 0 |
| Semântica + ocultar + exigir termo | 0,300 | 0,589 | 0,764 | 0 |
| Híbrida (antes) | 0,289 | 0,740 | 0,640 | 59 |
| Híbrida + ocultar | **0,344** | **0,793** | **0,856** | 0 |

Consultas negativas (ex.: "Fotossíntese e desenvolvimento radicular de plantas tropicais"): a lexical devolve 0; a semântica devolve sempre os k mais próximos (18 páginas), com similaridade máxima de 0,825 a 0,841 e **nenhuma** página contendo os termos (uma consulta teve 3). Nas positivas, a similaridade máxima ficou entre 0,871 e 0,932. As faixas são próximas e dependem do corpus: por isso **não há limiar padrão** (E89). "Exigir termo" zerou duas das três negativas, mas reduziu R@10 de 0,793 para 0,589 e eliminaria o acerto multilíngue (consulta em português, documento relevante em inglês sem nenhuma palavra da consulta). As duas opções ficam à escolha do pesquisador, registradas.

Ignorar palavras funcionais não mudou nada neste corpus porque as páginas sintéticas contêm essas palavras; o caso relatado na homologação (página sem "dos") é coberto por teste de unidade e precisa ser conferido no acervo real.

## 4. Desempenho — 25 mil páginas, mesmo acervo, mesmo computador (Linux, 4 núcleos)

528 documentos, 25.000 páginas, 109.525 trechos semânticos; 10 repetições (5 nas estratégias). Mediana / p95 em milissegundos. Arquivos: `docs/carga/007/`.

| Operação | v0.4.0 | v0.4.1 | Meta |
|---|---|---|---|
| Listar biblioteca | 188 / 324 | 175 / 257 | — |
| Busca lexical, palavra comum (18.074 pág.) | 343 / 467 | 325 / 330 | ~1 s |
| Busca lexical, frase | 271 / 278 | 268 / 355 | — |
| Busca lexical, booleana | 523 / 572 | 526 / 543 | — |
| Busca lexical + ocultar tipos (1ª consulta classifica sem cache) | 325 / 336 | 565 / 2.059 | — |
| Busca lexical agrupada | 697 / 861 | 737 / 831 | — |
| **Estratégia lexical, palavra comum** | 1.914 / 2.094 | 1.382 / 1.447 | ≤ 2 s |
| **Estratégia lexical, booleana** | 2.345 / 2.504 | 1.763 / 1.913 | ≤ 2 s |
| Estratégia lexical, frase | 1.647 / 1.724 | 1.358 / 1.437 | ≤ 2 s |
| Resultados agrupados, pág. 1 | 767 / 903 | 563 / 652 | — |
| Resultados globais, pág. 50 | 230 / 368 | 160 / 255 | — |
| **Comparar execuções (contagens)** | 1.120 / 1.195 | 16 / 20 | — |
| Comparar: 1ª página de um grupo | não existe | 32 / 32 | — |
| Comparar com listas completas | 1.139 / 1.142 | 842 / 1.162 | — |
| Busca semântica | 93 / 102 | 145 / 160 | ≤ 5 s |
| Busca semântica com opções | 100 / 106 | 171 / 186 | — |
| Busca híbrida | 172 / 293 | 173 / 278 | ≤ 5 s |
| Controle negativo (semântica) | 98 / 108 | 117 / 125 | — |
| Estratégia semântica | 266 / 286 | 286 / 558 | ≤ 5 s |
| **Estratégia híbrida** | 2.231 / 2.377 | 1.755 / 1.888 | ≤ 5 s |

Memória (soma dos processos, com o modelo carregado): pico 977 MB na v0.4.0 e 939 MB na v0.4.1 (meta: até ~2 GB a mais). Primeira consulta semântica com carga do modelo: 1670 → 1774 ms. Backup: 11.4 → 12.3 s (201 MB). Banco 490 MB; índice semântico 56 MB.

Notas honestas sobre a comparação: (1) a abertura não é comparável — nas medições da v0.4.0 e na primeira da v0.4.1 o acervo de teste ainda estava na revisão 0007 e a abertura incluiu a migração para 0008 (~11 s); na medição final ele já estava na 0008 (1,0 s), porque a sessão de perfil migrou a cópia de origem e acrescentou uma investigação de teste com duas execuções (sem efeito mensurável nas estratégias, que buscam na biblioteca inteira). (2) A busca semântica rápida ficou mais lenta (93 → 145 ms) pelo diagnóstico e pela classificação das páginas; continua muito abaixo da meta. (3) A primeira busca com "ocultar tipos" após abrir o programa classifica todas as páginas encontradas (p95 2,1 s com 18 mil); as seguintes usam o cache.

Perfil (cProfile) da estratégia lexical ampla antes da otimização: 3,4 s sob o perfilador, dos quais 1,8 s em `_realces` (chamado duas vezes por página detalhada: contexto e trecho sugerido), 0,38 s em leitura do SQLite e 0,35 s na contagem de ocorrências. Depois: 2,5 s sob o perfilador; `_realces` deixou de ser chamado para o trecho sugerido (0,2 s) e o contexto lê só até o primeiro bloco (0,7 s).

## 5. O que não foi feito ou não atingiu a meta

- **Windows e Excel**: nada executado (roteiro em `HOMOLOGACAO_WINDOWS_v0.4.1.md`).
- **~100 mil páginas**: não medido; a indexação semântica desse volume levaria ~4,7 h neste contêiner. A lexical e a semântica são lineares no número de páginas/trechos nas medições anteriores (006-C); a estimativa por extrapolação não substitui a medição (BACKLOG).
- **Cabeçalhos e rodapés repetidos** e metadados de publicação não são identificados; a heurística de referências/pré-textuais foi validada só em texto sintético.
- **Meta de 2 s para estratégia**: atendida no Linux depois da otimização E94 (antes não era, também na v0.4.0); falta conferir no Windows, cujo processador e disco são outros.
- **Cópia para o Word** do trecho copiado e **abertura no Excel**: dependem do Windows.

## 6. Decisões

E84 (situações do modelo e verificação proporcional), E85 (barras de busca), E86 (comparador), E87 (palavras funcionais, operadores minúsculos), E88 (tipo de página), E89 (controle negativo sem limiar), E90 (transparência da híbrida), E91 (XLSX), E92 (apresentação de resultados), E93 (sem migração), E94 (escalabilidade). Ver `DECISIONS.md`.

## 7. Arquivos

Novos: `servicos/filtros_recuperacao.py`, `servicos/palavras_funcionais.py`, `servicos/tipo_pagina.py`, `componentes/Recuperacao.tsx`, `tests/test_007.py`, `tests/e2e/test_fluxo_007.py`, `tests/carga/medir_007.py`, `tests/carga/cruzado_v040_v041.py`, `docs/ATUALIZACAO_v0.4.1.md`, `docs/HOMOLOGACAO_WINDOWS_v0.4.1.md`, este relatório, `docs/carga/007/`.
Alterados: `servicos/semantica.py`, `busca.py`, `busca_mecanismos.py`, `investigacao.py`, `consulta_booleana.py`, `exportacao.py`; `api/rotas_semantica.py`, `rotas_investigacao.py`, `rotas_evidencias.py`, `rotas_b.py`, `esquemas.py`, `aplicacao.py`; interface `Busca.tsx`, `Investigacao.tsx`, `Configuracoes.tsx`, `DesempenhoSemantica.tsx`, `Layout.tsx`, `tipos.ts`, `global.css`; corpus e script de avaliação; versão; README, CHANGELOG, DECISIONS, BACKLOG, ARCHITECTURE.
