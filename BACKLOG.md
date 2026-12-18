# Backlog

Atualizado em 18/12/2026, após a versão 0.2.1. A ordem e o escopo seguem o ROADMAP aprovado; nada aqui está autorizado sem aprovação do Product Owner.

## Pendências da v0.2.1

- [ ] Executar `scripts\testar.cmd` no Windows do pesquisador com a v0.2.1 (esperado: 188 + 4).
- [ ] Atualizar a instalação real da v0.2.0 seguindo `docs/ATUALIZACAO_v0.2.1.md`; conferir dados, reprocessamento do texto e busca.
- [ ] Executar no Windows o fluxo completo de `scripts\atualizar.cmd` (só a sintaxe do PowerShell e as etapas em Python foram testadas no Linux).
- [ ] Avaliar a normalização com PDFs reais do pesquisador (português, duas colunas, notas de rodapé). Na avaliação com um PDF público em inglês e duas colunas, 124 hífens de fim de linha foram unidos com evidência e 25 por presunção, dos quais cerca de 5 eram compostos que deveriam manter o hífen (ex.: "mixed-mode", "non-negligible").
- [ ] Conferir manualmente no Windows: seleção de texto, realce de frase em PDFs reais, tempo de reprocessamento de uma biblioteca grande.

## Adiados da v0.2.1 (com justificativa)

- Variantes de busca para hifenização presumida (indexar também a forma com hífen quando a união foi presumida): evita perder "mixed-mode" quando a união presumida erra; exige coluna auxiliar no índice e testes próprios.
- Reordenação de colunas por geometria: o texto segue a ordem do fluxo de conteúdo do PDF; reordenar por posição seria inferência e precisa de teste comparativo com PDFs reais.
- Cor de etiqueta livre (seletor hex): substituída por paleta curada de 10 cores com contraste verificado (E28).
- Subcoleções com o mesmo nome em lugares diferentes: nomes continuam únicos na biblioteca (E27).
- Atualizador por ZIP para a passagem 0.2.0 → 0.2.1: a 0.2.0 não tem o atualizador; esta passagem é manual (E31).

## Backlog P2 (PROMPT 004)

- Arrastar documentos para coleções; coleções inteligentes; favoritos.
- Importação de DOCX, TXT, RIS e BibTeX.
- OCR local opcional (Tesseract), com texto marcado como OCR.
- Miniaturas das páginas e rolagem contínua no visualizador.
- Sugestão de etiquetas por IA local (depende do Incremento C).
- Conversão de destaques em evidências; exportação ABNT; integração com o Word.

## Concluído na v0.2.1

- TEC-005; INT-001 a INT-004; BIB-001 a BIB-008; UX-009 a UX-012; SIS-001; migração 0002 → 0003 com backup e reprocessamento; teste cruzado real com o código da v0.2.0 (ida e volta pelo backup).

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
- Tamanho do pacote JavaScript da interface (735 kB): avaliar divisão em partes se o carregamento ficar lento.
- Tela de diagnóstico com os logs recentes (sem conteúdo sensível).
