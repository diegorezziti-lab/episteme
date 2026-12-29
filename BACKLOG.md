# Backlog

Atualizado em 29/12/2026, com a candidata v0.4.3 (PROMPT 008) empacotada no Linux. A ordem e o escopo seguem o ROADMAP aprovado; nada aqui está autorizado sem aprovação do Product Owner.

## v0.4.3 — candidata corretiva (PROMPT 008); aguarda homologação no Windows

### Homologação (PO, no Windows)
- [ ] Seguir `docs/HOMOLOGACAO_WINDOWS_v0.4.3.md` (atualização 0.4.2 → 0.4.3 pelo `atualizar.cmd`, cenários de reprodução do RELATORIO_008, exportações abertas no Word e no Excel).
- [ ] Conferir no acervo real a heurística de tipo de página v2 (pág. 17/18 do artigo de metanálise) e a opção de termos discriminativos (controle negativo com 25 documentos).

### Pendências e limites conhecidos (PROMPT 008)
| Item | Prioridade | Condição para fazer | Impacto |
|---|---|---|---|
| Opção "termos discriminativos" reduz muito a revocação no corpus sintético (limite fixo de 5% das páginas) | Média | Medir no acervo real; decidir se o limite deve ser escolhido pelo pesquisador | Opção não é padrão; o diagnóstico mostra a frequência de cada termo |
| Heurística v2 validada só em casos sintéticos | Média | Homologação com o acervo real | Pode errar em layouts atípicos (o índice nunca muda) |
| Classificação de tipo de página lê as vizinhas (3× mais texto lido na primeira consulta com "ocultar tipos") | Baixa | Se a medição no Windows incomodar; alternativa: gravar o tipo na indexação (exige migração) | Ver medições em `docs/carga/008/` |
| Reordenação (reranking) | — | Só estudo (RELATORIO_008, §6); nada implementado | — |

## Incremento C — preparação (somente documentação; nada autorizado)

- OCR das 373 páginas sem texto do acervo real (Tesseract local, sob demanda, já existente desde a 0.3.0; falta instalar no Windows e decidir o lote).
- Classificação de seções (introdução, método, resultados, discussão, referências) como evolução da heurística de tipo de página, gravada na indexação (migração) e versionada.
- Avaliação de recuperação com gabarito do acervo real definido pelo pesquisador (mesmas métricas de `tests/qualidade/`).
- Reranking local (modelo cruzado pequeno) só após a avaliação, como opção explícita, sem substituir a ordem registrada.
- Carga de 100 mil páginas reais e estratégia de crescimento (índice semântico por partes, ANN só se a busca exata passar da meta).

## v0.4.2 — correção para o Smart App Control; aguarda homologação no Windows

- [ ] Instalar o Python 3.14 oficial e seguir `docs/ATUALIZACAO_v0.4.2.md` com o Smart App Control **ativado**; enviar `relatorio-testes-windows.txt` e `diagnostico-windows.txt`.
- [ ] Confirmar que o `python.exe` do ambiente está assinado e que nenhuma biblioteca nativa das dependências é bloqueada; se for, decidir sobre assinatura (RELATORIO_007A, seção 4).
- [ ] Explicar com evidência por que a v0.4.0 funcionava (eventos 3076 × 3077, estado do SAC).
- [ ] Homologação funcional da 0.4.1 (`docs/HOMOLOGACAO_WINDOWS_v0.4.1.md`), que ficou bloqueada.

## v0.4.1 — concluída no Linux; homologação bloqueada pelo Smart App Control (ver v0.4.2)

### Homologação (PO, no Windows)
- [ ] Seguir `docs/HOMOLOGACAO_WINDOWS_v0.4.1.md`: atualização por `atualizar.cmd`, ativação semântica sem a variável `EPISTEME_MODELO_SEMANTICO`, barras de busca, zoom 100–200%, controle negativo, comparador, XLSX aberto no **Excel** (no Linux só LibreOffice), desempenho no acervo real.
- [ ] `scripts\testar.cmd`: esperado 340 de backend com o extra semântico (sem ele, os que exigem numpy são pulados) + 10 de navegador.

### Pendências e limites conhecidos (PROMPT 007)
| Item | Prioridade | Condição para fazer | Impacto |
|---|---|---|---|
| Estratégia lexical com ~18 mil páginas encontradas: 1,4–1,8 s no Linux após a otimização E94 (antes 1,6–2,3 s) | Baixa | Medição no Windows acima de 2 s; então avaliar o instantâneo de 2.000 páginas (decisão de produto) | Espera ao executar estratégias muito amplas |
| Estratégia híbrida ampla: 1,8 s (p95 1,9 s; meta 5 s atendida) | Baixa | Se o Windows passar de 5 s | — |
| Primeira consulta com "ocultar tipos" classifica as páginas sem cache (+~1,7 s em 18 mil páginas) | Baixa | Se incomodar no uso real; alternativa: gravar o tipo na indexação (exige migração) | Só a primeira consulta após abrir o programa |
| Cabeçalhos e rodapés repetidos e metadados de publicação não são identificados | Média | Validação da heurística atual com o acervo real | Páginas com cabeçalho repetido continuam no corpo |
| Heurística de tipo de página não validada em acervo real (corpus sintético) | Média | Homologação | Pode deixar passar listas de referências atípicas (preferimos não esconder corpo) |
| Medição a ~100 mil páginas | Média | Rodar `tests/carga/medir_escala.py --paginas 100000` + `medir_007.py`; indexação semântica estimada em ~4,7 h | Hoje só extrapolação |
| Busca semântica rápida ficou 93 → 145 ms pelo diagnóstico (meta 5 s) | Baixa | — | — |

## v0.4.0 — homologada no Windows em 21/12/2026 (302 + 17 pulados, 9 de navegador)

Progresso detalhado e como retomar: `docs/PROGRESSO_v0.4.0.md`. Não iniciar a v0.5.0 sem autorização.

### Homologação (PO, no Windows)
- [ ] Seguir `docs/HOMOLOGACAO_WINDOWS_v0.4.0.md` (13 passos): backup, `atualizar.cmd`, dados, busca sem IA, correções visuais, citações e exportações, Investigação, ativação semântica, indexação de poucos documentos, comparação lexical × semântica × híbrida, CPU e memória, interrupção e retomada, reinício.
- [ ] `scripts\testar.cmd`: esperado 319 de backend (os que exigem numpy e os de OCR real são pulados sem o extra e sem o Tesseract) + 9 de navegador.
- [ ] Confirmar a autoverificação da variante int8 no Ryzen 5800H (AVX2); se reprovar, instalar a fp32.
- [ ] Abrir no Word e no Excel os arquivos exportados (no Linux: estrutura OOXML validada e abertos no LibreOffice).
- [ ] OCR no Windows só se o pesquisador instalar o Tesseract.

### Concluído na 006-D (antes reservado)
- [x] Histórico de versões da célula na interface; posição de rolagem e célula aberta da matriz preservadas entre telas (E82).
- [x] Consulta e restauração de versões da estratégia pela interface (E81).
- [x] Citação curta/longa: faixa limítrofe com decisão do pesquisador (E80).
- [x] Testes dos vínculos de resultados com células e definições (natureza documental × autoral preservada).
- [x] OCR real com Tesseract (Linux) em página invertida, usando a rotação de visualização.
- [x] Busca semântica e híbrida na tela Busca (E79); híbrida além das 2.000 primeiras com mecanismos e trecho semântico (E78).
- [x] Ruff: riscos reais revisados (nenhum).

### Decisões de produto pendentes
- [x] Meta de 2 s para estratégia lexical com milhares de páginas: atendida no Linux na 0.4.1 sem reduzir o instantâneo (E94); conferir no Windows.
- [ ] Operadores booleanos só em MAIÚSCULAS (E54; na 0.4.1 a busca avisa quando "ou"/"e"/"não" aparecem em minúsculas, E87) e destaque criado no visualizador e vinculado depois: escolhas de engenharia a confirmar.

### Longo prazo (PROMPT 006-D §8; não antecipar)
- [ ] Backup incremental (hoje compacta todos os originais a cada backup).
- [ ] Paginação da biblioteca (a listagem carrega todos os documentos; medir e paginar acima de ~10 mil).
- [ ] Compactação do arquivo de vetores (trechos desativados ocupam espaço até "Apagar e reconstruir").
- [ ] Desempenho acima de 100 mil páginas.
- [ ] Exportação integral do acervo e portabilidade (nenhum projeto pode depender de um único modelo de embeddings: os índices são reconstruíveis e as execuções registram modelo e revisão).

### Outras pendências
- [ ] Revisão científica do corpus de validação semântica (sintético, escrito pela engenharia).
- [ ] Investigação: filtro de período sem opção de incluir documentos sem ano; ordem só por relevância dentro da execução; ~~comparação lista até 500 páginas por grupo~~ (resolvido na 0.4.1, E86).
- [ ] Reordenar colunas da matriz por arrastar.
- [ ] Equivalência de metadados além de autores (hoje textual).
- [ ] Aviso de OCR de baixa confiança (no teste, páginas invertidas sem correção deram confiança ~40–48).

## Pendências da v0.3.0

- [ ] Homologar no Windows do pesquisador: `scripts\testar.cmd` (esperado: 220 de backend, sendo 2 de OCR real pulados se o Tesseract não estiver instalado, + 5 de navegador) e o roteiro `docs/HOMOLOGACAO_WINDOWS_v0.3.0.md`.
- [ ] Atualizar a instalação real da v0.2.1 seguindo `docs/ATUALIZACAO_v0.3.0.md`; conferir dados, contagens e busca.
- [ ] Confirmar no Windows que a interface responde durante a indexação de uma biblioteca grande (SIS-002). No Linux a causa foi medida e corrigida; o efeito do GIL e do antivírus no Windows não foi medido.
- [ ] OCR no Windows: só depois de o pesquisador decidir instalar o Tesseract (com Portuguese e English). Medir tempo por página no Ryzen 7 5800H.
- [ ] Abrir no Word e no Excel do Windows os arquivos exportados (DOCX/XLSX gerados sem biblioteca externa; conferidos no Linux só pela estrutura do arquivo).
- [ ] Unificação de etiquetas (BIB-011): a falha original não foi reproduzida; observar se volta a ocorrer com a v0.3.0.
- [ ] Executar no Windows o fluxo completo de `scripts\atualizar.cmd` (continua sem validação no Windows).

## Pendências herdadas da v0.2.1

- [ ] Avaliar a normalização com PDFs reais do pesquisador (português, duas colunas, notas de rodapé).

## Adiados (com justificativa)

- Reordenação de colunas por geometria: o texto segue a ordem do fluxo de conteúdo do PDF; reordenar por posição seria inferência e precisa de teste comparativo com PDFs reais.
- Cor de etiqueta livre (seletor hex): substituída por paleta curada de 10 cores com contraste verificado (E28).
- Subcoleções com o mesmo nome em lugares diferentes: nomes continuam únicos na biblioteca (E27).
- Editor de modelos próprios de fichamento e de matriz pela interface: a API cria e exclui modelos (`/api/fichamentos/modelos`, `/api/matrizes/modelos`); na interface, as colunas de cada matriz podem ser editadas, mas ainda não há tela para salvar um modelo reutilizável. Adiado por prioridade (P1).
- Copiar para o Word com formatação rica (área de transferência HTML): hoje "Copiar citação (ABNT)" copia texto simples; a exportação DOCX cobre a formatação.
- Restaurar a versão anterior de um fichamento ou célula pela interface: as versões são gravadas e listadas; a restauração ainda é manual.

## Backlog P2

- Arrastar documentos para coleções; coleções inteligentes; favoritos.
- Importação de DOCX, TXT, RIS e BibTeX.
- Miniaturas das páginas e rolagem contínua no visualizador.
- Sugestão de etiquetas por IA local (depende do Incremento de investigação com IA local).
- Integração direta com o Word (suplemento).

## Concluído na v0.3.0

- SIS-002 (causa medida e corrigida, fila persistente com pausa), INT-005 a INT-007, BIB-009 (OCR local sob demanda), BIB-010 a BIB-016, UX-013 a UX-018; fichamentos (FIC-001 a FIC-006, seis modalidades); matriz de evidências, banco de conceitos e de argumentos (EVI-001 a EVI-007); exportação DOCX, XLSX e Markdown; referência e chamada ABNT só com metadados aprovados; migração 0003 → 0004 com backup; teste cruzado real com o código da v0.2.1 (ida e volta); teste de carga com 5.571 páginas.

## Concluído na v0.2.1

- TEC-005; INT-001 a INT-004; BIB-001 a BIB-008; UX-009 a UX-012; SIS-001; migração 0002 → 0003 com backup e reprocessamento; teste cruzado real com o código da v0.2.0 (ida e volta pelo backup).

## Concluído no Incremento B (0.2.0)

- Extração por página, indexação em lotes com progresso, cancelamento e retomada; busca FTS5; sugestões de metadados com origem; coleções e etiquetas; filtros e ordenação; destaques e anotações; sumário do PDF; última página e zoom; possíveis duplicatas por DOI/ISBN; estabilização TEC-001 a TEC-004; migração 0001 → 0002 testada.

## Busca semântica e IA local (antigo Incremento C)

- Busca semântica local opcional e híbrida: implementadas na 006-C (E65–E73), não validadas no Windows. Bases externas autorizadas, mapas conceituais e IA generativa local continuam futuros e não autorizados.

- Corpus de teste sintético/público e gabarito, para revisão científica antes da validação (D19).
- Teste de bancada dos modelos compactos no hardware alvo (RAM, VRAM, latência), via Ollama, sem nuvem.
- Adaptador de IA local (somente loopback), corpus selecionado, recuperação de trechos, verificação determinística de citações e separação de hipóteses e afirmações sem suporte.
- Fila de tarefas pesadas com cancelamento real.

## Uso científico (antigo Incremento D)

- Fichamento, matriz com vínculo por célula, ABNT e exportação para Word/Excel foram antecipados para a v0.3.0 (PROMPT 005).
- Pendente: confirmar com o pesquisador as versões vigentes da NBR 6023 e da NBR 10520 aplicadas; aprovação de evidência por versão; demonstração do fluxo ponta a ponta com a dissertação.

## Melhorias técnicas registradas

- Backup agendado e rotação de backups antigos.
- Restaurar um backup escolhido em qualquer pasta pela interface (hoje: copiar para a pasta de backups ou usar a linha de comando).
- Avaliar a substituição do `httpx` no cliente de testes, que o Starlette já marca como obsoleto (aviso nos testes; sem efeito na execução).
- Usabilidade (observada no Windows em 16/12/2026): ao selecionar um documento com o painel direito recolhido, nada aparece. Avaliar abrir o painel automaticamente. O PO decidiu manter como está por ora (D24).
- Busca: avaliar radicalização (stemming) em português; hoje a busca é por palavra exata ou prefixo (`psicol*`).
- Tamanho do pacote JavaScript da interface (881 kB na v0.3.0): avaliar divisão em partes se o carregamento ficar lento.
- Tela de diagnóstico com os logs recentes (sem conteúdo sensível).
