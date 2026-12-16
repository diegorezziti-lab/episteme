# Backlog

Atualizado em 16/12/2026, após a versão 0.1.0. A ordem e o escopo seguem o ROADMAP aprovado; nada aqui está autorizado sem aprovação do Product Owner.

## Pendências do Incremento A (0.1.x)

- [x] Executar `scripts\testar.cmd` no Windows do pesquisador (16/12/2026: 54 + 2 aprovados).
- [ ] Conferir manualmente no Windows: atalho, abertura do navegador, "Abrir externamente", encerramento pelos três caminhos e aparência na resolução habitual.
- [ ] Testar a migração entre versões de esquema quando existir a revisão `0002` (o teste atual cobre banco novo e reaplicação da `0001`).

## Incremento B — Biblioteca (0.2.0), aguardando autorização

- Extração de texto por página (pypdfium2), com página sem camada de texto marcada explicitamente.
- Busca textual FTS5 com resultado em documento e página corretos; avaliar a ausência de radicalização em português.
- Destaques e anotações persistentes sobre páginas.
- Coleções e etiquetas.
- DOCX/TXT (localização por parágrafo); RIS/BibTeX como registros bibliográficos sem texto integral.
- OCR opcional (Tesseract), com texto marcado como OCR e conferência visual.
- Página editorial (rótulos do PDF e deslocamento manual).
- Avaliar a qualidade da extração do pypdfium2 com PDFs públicos reais (condição da aprovação D15).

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
- Usabilidade (observada no Windows em 16/12/2026): ao selecionar um documento com o painel direito recolhido, nada aparece. Avaliar abrir o painel automaticamente. O PO decidiu manter como está por ora.
- Tela de diagnóstico com os logs recentes (sem conteúdo sensível).
