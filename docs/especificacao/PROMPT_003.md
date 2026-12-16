# EPISTEME — PROMPT 003 (16/12/2026, Product Owner)
Aprovação do Incremento A e implementação do Incremento B.

Resumo fiel do texto enviado pelo Product Owner na conversa do projeto, onde está registrado o texto integral.

1. v0.1.0 aprovada funcionalmente (56 testes no Linux e 56 no Windows; inspeção estática; auditoria visual; instalação e uso no computador do pesquisador). Nenhuma falha impeditiva.
2. Estabilização: investigar TEC-001 (importações simultâneas de arquivos idênticos), TEC-002 (falha na exclusão física após exclusão do registro), TEC-003 (caminhos do manifesto na restauração) e TEC-004 (temporários de backups simultâneos). São hipóteses: reproduzir com testes, corrigir quando necessário e documentar.
3. Objetivo do Inc. B: biblioteca científica funcional (conteúdo integral recuperável, organização).
4. P0:
   - extração por página (documento, versão, página física/editorial, páginas sem texto, reindexação, lotes, progresso real, cancelamento);
   - pesquisa FTS5 (biblioteca, projeto ativo, documentos selecionados, expressões exatas, booleanos, sem distinção de maiúsculas e acentos, trechos, destaque, abrir na página, não indexados);
   - metadados sugeridos com origem e aprovação manual, sem substituir aprovados e sem consultas externas;
   - coleções, etiquetas, filtros (autor, ano, tipo, coleção, etiqueta), ordenação e metadados incompletos;
   - visualizador (largura, página inteira, zoom, ir para página, seleção e cópia de texto, busca no documento e navegação entre ocorrências, destaques coloridos vinculados a posição e trecho, anotações por documento/página e por projeto, recolher painéis), sem modificar o PDF.
5. P1 conforme viabilidade: DOCX/TXT, RIS/BibTeX, OCR Tesseract (por/eng) distinguindo o texto reconhecido, possíveis duplicatas por DOI/ISBN sem mesclar, miniaturas, sumário, última página e zoom por documento, rolagem contínua. Os não feitos vão para o BACKLOG.
6. Ajustes de interface: nome abreviado do projeto no seletor, legibilidade e densidade, ações destrutivas diferenciadas, ocultar dados técnicos, melhor uso dos painéis. Sem redesenho.
7. Atualização sem perda: backup automático, migração 0001 → nova revisão preservando tudo, indexação posterior; procedimento de atualização e de recuperação no Windows.
8. Integridade: vínculo com a fonte; distinguir texto original, extraído, OCR, anotação, metadado sugerido e aprovado. Não antecipar IA, investigação ou auditoria.
9. Testes: os 56 anteriores mais testes específicos (correções, migração, extração, acentos/expressões, isolamento, correspondência de páginas, documentos extensos, indexação interrompida, revisão de metadados, destaques/anotações, integridade, backup após migração, fluxo em navegador real).
10. Hardware atual; processar por página ou em lotes.
11. Entrega: ZIP v0.2.0, repositório, procedimento de atualização, CHANGELOG, BACKLOG, DECISIONS, relatório, testes, capturas, checklist, limitações.
12. Autorizado somente o Inc. B (e a estabilização). Não iniciar o C.
