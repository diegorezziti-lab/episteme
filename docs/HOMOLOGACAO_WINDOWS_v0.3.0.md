# Roteiro de homologação manual no Windows — Episteme v0.3.0

Para o pesquisador executar na própria máquina, depois de [ATUALIZACAO_v0.3.0.md](ATUALIZACAO_v0.3.0.md). Anote em cada item **OK**, **Falhou** (com o que apareceu) ou **Não executado**. Os itens marcados (Linux) já passaram no ambiente de desenvolvimento; isso **não** substitui a conferência no Windows.

Tempo estimado: 60 a 90 minutos (sem OCR).

## 0. Antes de começar

| # | Passo | Resultado esperado |
|---|---|---|
| 0.1 | Criar backup na v0.2.1 (Configurações → Backup e restauração) | Arquivo `.zip` criado |
| 0.2 | Anotar: nº de documentos, coleções, etiquetas, destaques do projeto da dissertação | Números de referência para o item 1.3 |

## 1. Atualização e preservação de dados

| # | Passo | Resultado esperado |
|---|---|---|
| 1.1 | Seguir a seção A de `ATUALIZACAO_v0.3.0.md` | Atalho abre a v0.3.0 |
| 1.2 | Configurações → Sobre esta versão | `0.3.0`, revisão `0004` |
| 1.3 | Conferir os números anotados em 0.2 | Iguais |
| 1.4 | Pasta `dados\backups` | Há um backup novo, criado na primeira abertura |
| 1.5 | `scripts\testar.cmd` | 220 de backend (218 + 2 pulados sem Tesseract) e 5 de ponta a ponta aprovados; enviar o relatório |

## 2. Indexação sem travar (SIS-002) e estados de pesquisa (INT-007)

| # | Passo | Resultado esperado |
|---|---|---|
| 2.1 | Biblioteca: Bardin e Bowlby (livros sem texto) | Selo vermelho "Não pesquisável — requer OCR"; nenhum selo verde para eles |
| 2.2 | Documento com algumas páginas sem texto | "Parcialmente pesquisável · x/y pág." |
| 2.3 | Escolher 3 documentos grandes → aba Detalhes técnicos → Reindexar texto em cada um | Fila começa (rodapé "Indexando…") |
| 2.4 | **Durante** a reindexação: navegar, abrir um PDF, destacar, buscar, editar metadados | A interface responde. Anotar se alguma ação demorou mais de 2 s |
| 2.5 | Clicar no estado da indexação no rodapé | Abre "Trabalho em segundo plano" com documento atual, páginas e fila, sem percentual estimado |
| 2.6 | Pausar indexação; encerrar e reabrir o Episteme | Continua pausada após reabrir |
| 2.7 | Continuar indexação | Retoma e termina |

## 3. Busca (INT-005, INT-006, UX-016 a UX-018)

| # | Passo | Resultado esperado |
|---|---|---|
| 3.1 | Buscar um termo em documento com paginação editorial cadastrada | Resultado mostra "pág. física N" e "p. X (editorial)" |
| 3.2 | Mesmo termo em documento sem paginação cadastrada | "editorial não identificada" ou "rótulo do PDF … (não conferido)" |
| 3.3 | Agrupar por documento; recolher todos; expandir um; ordenar por título, ano e ocorrências | Funciona; ao abrir um resultado e voltar, o estado é mantido |
| 3.4 | "Mais contexto" → alternar "Formato de leitura" | Texto com menos quebras; desmarcado mostra o texto bruto |
| 3.5 | Biblioteca: digitar no "Filtrar documentos" | Só filtra a lista; o botão "Buscar … no conteúdo" leva à busca |

## 4. Biblioteca (BIB-010 a BIB-016, UX-013, UX-015)

| # | Passo | Resultado esperado |
|---|---|---|
| 4.1 | Coleção com subcoleções | Contagem inclui as subcoleções (documento contado uma vez); "Somente vinculados diretamente" reduz a lista |
| 4.2 | Gerenciar etiquetas → unificar duas etiquetas, **com a etiqueta incorporada aplicada como filtro** | Prévia lista etiqueta que fica, incorporadas, documentos envolvidos e total; após unificar, aviso de filtro limpo e lista correta. Repetir 3 vezes |
| 4.3 | Importar 2 PDFs públicos | Diálogo de destino com "Somente a biblioteca central" marcado; resumo do destino antes de confirmar |
| 4.4 | Selecionar documentos → Vincular a projeto / Desvincular de projeto | Prévia com números; desvincular informa que destaques, anotações e fichamentos são mantidos |
| 4.5 | Menu "Revisão de metadados" | Lista de pendências; sugestões lado a lado; navegar com as setas; "Abrir o original" |
| 4.6 | Documento sem título aprovado | Aparece com "nome provisório"; o campo Título continua vazio |
| 4.7 | Livro com número em "Páginas (intervalo)" | Alerta "Revisar páginas"; campo "Total de páginas (livro)" disponível |
| 4.8 | Recolher o menu para ícones; arrastar a borda da lateral de coleções; reabrir o programa | Tamanhos lembrados |
| 4.9 | Visualizador → aba Sumário de um PDF com marcadores técnicos | Técnicos em itálico; renomear, ocultar, criar marcador manual; o PDF não muda |
| 4.10 | Visualizador → botão "Pág. editorial" | Abre o cadastro da paginação editorial |

## 5. Fichamentos (FIC-001 a FIC-006)

| # | Passo | Resultado esperado |
|---|---|---|
| 5.1 | Abrir um PDF com texto, selecionar uma frase → **Fichar** → "Fichamento de citações" | Fichamento criado; item "Localizada no texto extraído", pág. física, origem do texto |
| 5.2 | Em um destaque → **Fichar** | Destaque vira citação direta com a página editorial do destaque, se registrada |
| 5.3 | Confirmar página editorial do item; marcar "Conferi no original" | Chips atualizados; "Copiar citação (ABNT)" mostra a página só quando confirmada |
| 5.4 | Editar o texto de uma citação direta | Conferência refeita; "conferido no original" desmarcado |
| 5.5 | Adicionar paráfrase e comentário | Aparecem como "redação do pesquisador" |
| 5.6 | Versões; Reutilizar em outro projeto | Lista de versões; cópia independente com "reutilizado de …" |
| 5.7 | Exportar DOCX e abrir no Word | Abre sem erro de arquivo; citação longa com recuo; referências marcadas como incompletas quando faltar metadado |

## 6. Evidências (EVI-001 a EVI-007)

| # | Passo | Resultado esperado |
|---|---|---|
| 6.1 | Evidências → Nova matriz "Caracterização de estudos" | Grade com as colunas do modelo |
| 6.2 | Linha a partir de um fichamento | Linha criada sem redigitar; fontes copiadas |
| 6.3 | Preencher uma célula sem fonte | Sinalizada "sem fonte" até vincular fonte ou classificar como autoral |
| 6.4 | Vincular duas fontes a uma célula | Ambas listadas com página e conferência |
| 6.5 | Exportar XLSX e abrir no Excel | Abre sem erro; abas da matriz, Rastreabilidade e Referências |
| 6.6 | Banco de conceitos: duas definições de autores diferentes e uma relação | Lado a lado; nada consolidado |
| 6.7 | Banco de argumentos: evidências favorável e contrária, nota "lacuna" | Grupos e contagens com aviso |
| 6.8 | Trocar o projeto ativo | Matrizes, conceitos e argumentos do outro projeto não aparecem |

## 7. OCR (opcional; só se o pesquisador decidir instalar o Tesseract)

| # | Passo | Resultado esperado |
|---|---|---|
| 7.1 | Sem Tesseract: aba Detalhes técnicos → OCR local | Mensagem de como instalar; nenhum download |
| 7.2 | Com Tesseract (Portuguese + English): OCR "só as páginas sem texto" em um livro digitalizado pequeno | Progresso real; pausar e retomar funcionam |
| 7.3 | Anotar o tempo por página | Valor para o relatório (não medido no Windows) |
| 7.4 | Buscar uma palavra vista na página digitalizada | Resultado com o selo "texto de OCR" |
| 7.5 | Fichar um trecho dessa página | Estado "Texto de OCR" pedindo conferência no original |

## 8. Encerramento, backup e volta

| # | Passo | Resultado esperado |
|---|---|---|
| 8.1 | Criar backup; restaurar em pasta nova | "Restauração verificada"; contagens conferem |
| 8.2 | Encerrar e reabrir | Fichamentos, matrizes e fila preservados |
| 8.3 | (Opcional) Volta para a v0.2.1 pela seção "Voltar" de `ATUALIZACAO_v0.3.0.md` | v0.2.1 abre os dados de antes da migração |
