# Backlog

Atualizado em 19/12/2026, após a etapa 006-C da v0.4.0 (em desenvolvimento). A ordem e o escopo seguem o ROADMAP aprovado; nada aqui está autorizado sem aprovação do Product Owner.

## v0.4.0 — etapas 006-A, 006-B e 006-C concluídas no Linux; próximas etapas

Progresso detalhado e como retomar: `docs/PROGRESSO_v0.4.0.md`.

- [ ] Aguardar a próxima autorização do PO (não iniciar a 006-D nem IA local sem ela; não gerar pacote).

### Reservado para a 006-D (PROMPT 006-C §18; não iniciado)
- [ ] Interface do histórico de versões da célula da matriz.
- [ ] Consulta e restauração de versões anteriores da estratégia pela interface.
- [ ] Heurística da citação longa (hoje 240 caracteres, E48).
- [ ] Testes adicionais dos vínculos com conceitos e matrizes.
- [ ] Validação real do OCR com Tesseract.
- [ ] Homologação visual no Windows.
- [ ] Conferência das exportações no Word e no Excel.
- [ ] Posição de rolagem da matriz.
- [ ] Avisos de qualidade de código (ruff, cerca de 230 anteriores).

### Pendências da 006-C (busca semântica e escala)
- [ ] Validar no Windows (Ryzen 5800H, AVX2): instalação pelo `ativar-semantica.cmd`, execução da variante int8 (publicada para AVX-512 VNNI), velocidade e memória reais, responsividade com navegador/Word/Excel abertos; metas de 2 s (textual), 5 s (semântica) e +2 GB.
- [ ] Revisão científica do corpus de validação e das consultas com gabarito (sintéticos, escritos pela engenharia).
- [ ] Busca semântica na tela Busca da biblioteca (hoje só na Investigação, E73).
- [ ] Híbrida: páginas além das 2.000 primeiras são montadas com o trecho lexical (o segmento semântico só fica gravado no instantâneo).
- [ ] Compactação do arquivo de vetores (trechos desativados ocupam espaço até "Apagar e reconstruir").
- [ ] Listagem da biblioteca carrega todos os documentos e conta páginas de OCR por agrupamento a cada pedido; medir e paginar se passar de ~10 mil documentos.
- [ ] Backup compacta todos os originais a cada execução (tempo cresce com a biblioteca); avaliar backup incremental.
- [ ] Investigação: destaque criado no visualizador e vinculado depois (não há criação direta do destaque a partir do resultado, porque os retângulos dependem do visualizador).
- [ ] Investigação: restaurar uma versão anterior da delimitação ou da estratégia pela interface (o histórico da delimitação aparece na aba Histórico; o da estratégia só pela API `GET /api/estrategias/{id}/versoes`; restaurar é manual).
- [ ] Investigação: filtro de período usa só o ano aprovado; documentos sem ano ficam fora e são contados à parte (sem opção de incluí-los).
- [ ] Investigação: ordem dos resultados por bm25 apenas; ordenar por documento/página dentro da execução.
- [ ] Investigação: comparação lista até 500 páginas por grupo.
- [ ] Validar no Windows, quando houver entrega: formulários em telas reais, rotação do Bardin digitalizado, exportações abertas no Word/Excel com os novos estilos (alerta, citação longa, larguras do XLSX).
- [ ] Editor de células: histórico de versões da célula na interface (a API `GET /api/matrizes/celulas/{id}/versoes` existe; a tela mostra só o estado atual).
- [ ] Reordenar colunas da matriz por arrastar (hoje pelo editor de colunas).
- [ ] Posição de rolagem da matriz preservada ao trocar de tela (preservada só enquanto a tela está aberta).
- [ ] Equivalência de metadados além de autores (títulos com subtítulo, editoras abreviadas): hoje a comparação é textual sem distinção de maiúsculas.
- [ ] Limite curta/longa da citação por linhas reais (hoje 240 caracteres, E48).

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
