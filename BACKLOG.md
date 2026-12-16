# Backlog

Atualizado em 16/12/2026, após a versão 0.2.0. A ordem e o escopo seguem o ROADMAP aprovado; nada aqui está autorizado sem aprovação do Product Owner.

## Pendências da v0.2.0

- [ ] Executar `scripts\testar.cmd` no Windows do pesquisador com a v0.2.0.
- [ ] Atualizar a instalação real da v0.1.0 seguindo `docs/ATUALIZACAO_v0.2.0.md` e conferir projetos, notas, metadados e a busca.
- [ ] Avaliar a qualidade da extração do pypdfium2 com PDFs públicos reais do pesquisador (condição da aprovação D15): hifenização, colunas, cabeçalhos e notas de rodapé.
- [ ] Conferir manualmente no Windows: seleção de texto e destaques em PDFs reais, tempo de indexação de um livro grande e uso de memória.

## Incremento B — itens P1 não implementados na v0.2.0

- Importação de DOCX e TXT (localização por parágrafo).
- Importação de RIS e BibTeX como registros bibliográficos sem texto integral.
- OCR opcional local (Tesseract por+eng), com texto marcado como OCR (a coluna `origem` = `ocr` já existe no esquema) e conferência visual.
- Miniaturas das páginas.
- Rolagem contínua no visualizador (hoje: uma página por vez).
- Deslocamento manual entre página física e numeração impressa quando o PDF não declara rótulos.
- Extração de informações editoriais (editora, local): não há heurística confiável sem consulta externa; ficam para preenchimento manual.

## Concluído no Incremento B (0.2.0)

- Extração por página, indexação em lotes com progresso, cancelamento e retomada; busca FTS5; sugestões de metadados com origem; coleções e etiquetas; filtros e ordenação; destaques e anotações; sumário do PDF; última página e zoom; possíveis duplicatas por DOI/ISBN; estabilização TEC-001 a TEC-004; migração 0001 → 0002 testada.

## Incremento C — Investigação (0.3.0), aguardando autorização

- Corpus de teste sintético/público e gabarito, para revisão científica antes da validação (D19).
- Teste de bancada dos modelos compactos no hardware alvo (RAM, VRAM, latência), via Ollama, sem nuvem.
- Adaptador de IA local (somente loopback), corpus selecionado, recuperação de trechos, verificação determinística de citações e separação de hipóteses e afirmações sem suporte.
- Fila de tarefas pesadas com cancelamento real.

## Incremento D — Uso científico (0.4.0 → 1.0.0)

- Aprovação de evidência por versão; fichamento básico; matriz com vínculo por célula.
- Citação e referência ABNT (confirmar as versões vigentes da NBR 6023 e da NBR 10520 com o pesquisador).
- Exportação para Word e Excel; demonstração do fluxo ponta a ponta.

## Melhorias técnicas registradas

- Backup agendado e rotação de backups antigos.
- Restaurar um backup escolhido em qualquer pasta pela interface (hoje: copiar para a pasta de backups ou usar a linha de comando).
- Avaliar a substituição do `httpx` no cliente de testes, que o Starlette já marca como obsoleto (aviso nos testes; sem efeito na execução).
- Usabilidade (observada no Windows em 16/12/2026): ao selecionar um documento com o painel direito recolhido, nada aparece. Avaliar abrir o painel automaticamente. O PO decidiu manter como está por ora (D24).
- Busca: avaliar radicalização (stemming) em português; hoje a busca é por palavra exata ou prefixo (`psicol*`).
- Realce das ocorrências no visualizador: termos divididos entre duas linhas do PDF não são realçados na página (a página aparece corretamente na lista de resultados).
- Tamanho do pacote JavaScript da interface (735 kB): avaliar divisão em partes se o carregamento ficar lento.
- Tela de diagnóstico com os logs recentes (sem conteúdo sensível).
