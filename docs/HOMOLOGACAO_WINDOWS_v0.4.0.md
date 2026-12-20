# Roteiro de homologação no Windows — Episteme v0.4.0

Para o pesquisador executar no próprio computador (Windows 11, Ryzen 7 5800H, 16 GB). Anote em cada item **OK**, **Falhou** (com o que apareceu, de preferência com uma captura) ou **Não executado**. O que passou no Linux **não** substitui a conferência no Windows.

Ordem importante: os passos 1 a 7 são feitos **sem** a busca semântica. A semântica só é ativada no passo 8 e testada primeiro com **poucos documentos** (passo 9). **Não** comece indexando a biblioteca inteira.

Tempo estimado: 90 a 120 minutos.

## 1. Backup

| # | Passo | Resultado esperado |
|---|---|---|
| 1.1 | Na v0.3.0: Configurações → Backup e restauração → **Criar backup agora** | Arquivo `.zip` criado; anote o nome |
| 1.2 | Anote: nº de documentos, projetos, coleções, etiquetas, destaques e anotações do projeto da dissertação, fichamentos, matrizes, conceitos e argumentos | Números de referência para o passo 3 |
| 1.3 | Copie esse backup para fora de `%LOCALAPPDATA%` (pendrive ou outra pasta) | Cópia de segurança independente |

## 2. Atualização

| # | Passo | Resultado esperado |
|---|---|---|
| 2.1 | Conferir o SHA-256 do ZIP com o `.sha256` e desbloquear o ZIP | Valores iguais |
| 2.2 | Seguir a seção A de [ATUALIZACAO_v0.4.0.md](ATUALIZACAO_v0.4.0.md) (ou a B, `atualizar.cmd`, se quiser testá-lo) | Atalho abre a v0.4.0 |
| 2.3 | Primeira abertura | Mensagem "Atualizando o banco de dados; criando backup de segurança antes…" |
| 2.4 | Configurações → Sobre esta versão | `0.4.0`, revisão `0008` |
| 2.5 | `scripts\testar.cmd` | 319 de backend (aprovados + pulados; pulados só os que exigem numpy e os de OCR real) e 9 de ponta a ponta aprovados; enviar o `relatorio-testes-windows.txt` |

## 3. Conferência dos dados

| # | Passo | Resultado esperado |
|---|---|---|
| 3.1 | Conferir os números anotados em 1.2 | Iguais |
| 3.2 | Abrir 3 PDFs, inclusive um digitalizado, e ir a uma página com destaque | Destaques e anotações no lugar; rotação salva continua |
| 3.3 | Abrir um fichamento com citação conferida | Conferência e páginas física/editorial preservadas |
| 3.4 | Abrir uma matriz | Linhas, células, fontes e naturezas iguais |
| 3.5 | Pasta `dados\backups` | Backups anteriores presentes + 1 novo da primeira abertura |

## 4. Busca de texto sem IA

| # | Passo | Resultado esperado |
|---|---|---|
| 4.1 | Busca no conteúdo: `estresse`, depois `"saúde mental"`, depois `policial AND (estresse OR burnout)` | Resultados com página física e editorial; tempo de resposta baixo (anote se passar de 2 s) |
| 4.2 | Campo **Modalidade** da busca | **Lexical** selecionada por padrão; Semântica e Híbrida com "(indisponível)" |
| 4.3 | Escolher **Semântica** sem ter ativado | Aviso "Busca semântica indisponível (…). A busca lexical continua disponível." e nada quebra |
| 4.4 | Escopo "Projeto ativo", agrupar por documento, paginação, abrir o PDF na página | Igual à v0.3.0 |

## 5. Correções visuais

| # | Passo | Resultado esperado |
|---|---|---|
| 5.1 | Janela estreita (metade da tela): Busca, Investigação, Fichamentos, Evidências | Sem barra de rolagem horizontal na página; campos e botões quebram de linha |
| 5.2 | Matriz larga: rolar para a direita, abrir uma célula, ir à Biblioteca e voltar | A grade volta na mesma posição, com a célula aberta |
| 5.3 | Célula editada mais de uma vez → **Versões da célula** | Histórico com valor, natureza, observação e motivo; "Copiar para o editor" |
| 5.4 | Modais de importação, fichamento, matriz, conceito e argumento (correções da 006-A) | Continuam alinhados, com ações visíveis |

## 6. Citações e exportações

| # | Passo | Resultado esperado |
|---|---|---|
| 6.1 | Fichar uma citação direta alterada de propósito (uma palavra trocada) | Estado "Não localizada"; "Copiar citação (ABNT)" bloqueado; só rascunho |
| 6.2 | Fichar uma citação literal de 3 a 4 linhas (entre 200 e 320 caracteres) | Chip "citação curta (a confirmar)" ou "longa (a confirmar)"; botões **Curta**/**Longa**; ao escolher, "(sua decisão)" |
| 6.3 | Exportar o fichamento em DOCX e abrir no **Word** | Abre sem aviso de reparo; citação longa recuada, curta entre aspas; nota "Formato da citação" se ficou limítrofe |
| 6.4 | Exportar a matriz em XLSX e abrir no **Excel** | Abre sem aviso de reparo; cabeçalho fixo, filtro, aba de rastreabilidade |
| 6.5 | Exportação definitiva com citação bloqueada | Recusada com a lista de pendências; o rascunho sai marcado |

## 7. Investigação

| # | Passo | Resultado esperado |
|---|---|---|
| 7.1 | Criar investigação no projeto da dissertação e uma estratégia lexical (ex.: `("saúde mental" OR "mental health") AND (policial OR police)`) → **Executar e registrar** | Execução registrada com total, cobertura e escopo |
| 7.2 | Classificar resultados; excluir um com justificativa; ir além da página 2.000 se houver | Classificação salva; páginas além das 2.000 mostram "trecho preservado em …" depois de classificadas |
| 7.3 | Editar a estratégia e salvar; abrir **Histórico de versões** → **Restaurar como nova versão** | Nova versão com o conteúdo antigo; a anterior continua no histórico; execuções antigas iguais |
| 7.4 | **Usar este resultado…** → fonte de célula de matriz e definição de conceito | Registros criados sem redigitar, com vínculo na Área de trabalho |
| 7.5 | Exportar a investigação em DOCX | Abre no Word com estratégias, execuções e seleção |

## 8. Ativação opcional da busca semântica

| # | Passo | Resultado esperado |
|---|---|---|
| 8.1 | Encerrar o Episteme e executar `scripts\ativar-semantica.cmd` | Mostra procedência, licença, revisão e 135 MB; pede `SIM` |
| 8.2 | Digitar `SIM` | Baixa **um** modelo, confere o SHA-256 e instala em `%LOCALAPPDATA%\Episteme\modelos` |
| 8.3 | Abrir o Episteme → Configurações → **Desempenho e busca semântica** → marcar **Busca semântica ativada**; perfil **Equilibrado** | Modelo listado; nada é indexado sozinho |

## 9. Indexar poucos documentos

| # | Passo | Resultado esperado |
|---|---|---|
| 9.1 | Escopo da indexação: **2 ou 3 documentos** com texto → **Indexar escopo escolhido** | Progresso por documento; a interface continua respondendo |
| 9.2 | Ver "Autoverificação" no quadro | **Aprovada** (cosseno mínimo anotado). Se **reprovada**: anotar a mensagem e instalar a variante fp32 conforme indicado; não seguir com a int8 |
| 9.3 | Enquanto indexa: abrir um PDF, buscar texto, editar um fichamento | Tudo responde |

## 10. Comparar lexical, semântica e híbrida

| # | Passo | Resultado esperado |
|---|---|---|
| 10.1 | Busca no conteúdo (de preferência com os documentos indexados selecionados na Biblioteca; em outro escopo, a semântica só considera os indexados e mostra a cobertura): mesma consulta em Lexical, depois **Semântica** (ex.: `coping` ou uma frase) e **Híbrida** | Semântica traz trechos próximos com "similaridade" e o aviso de que similaridade não é confiabilidade; híbrida mostra "encontrada por" (lexical, semântica) |
| 10.2 | Alterar k (ex.: 20) | Menos trechos semânticos; parâmetros mostrados |
| 10.3 | Na Investigação, estratégia **Híbrida** → executar | Execução registra modelo, revisão, parâmetros e processador |
| 10.4 | Avaliar 5 resultados semânticos de cada consulta | Anotar quantos são pertinentes (sem expectativa de todos) |

## 11. CPU e memória

| # | Passo | Resultado esperado |
|---|---|---|
| 11.1 | Gerenciador de Tarefas durante a indexação de 1 documento grande, com Word e navegador abertos | Anotar CPU (%) e memória de **dois** processos Python: o principal e o do modelo |
| 11.2 | Configurações → **Liberar memória agora** | O processo Python do modelo some; o principal volta a algo próximo do que era antes |
| 11.3 | Perfil **Econômico** e repetir 11.1 | Menos CPU, indexação mais lenta |

## 12. Interrupção e retomada

| # | Passo | Resultado esperado |
|---|---|---|
| 12.1 | Indexar um projeto pequeno → **Pausar** → **Retomar** | Continua de onde parou |
| 12.2 | Durante a indexação, encerrar o Episteme pelo botão **Encerrar** | Encerra sem erro |
| 12.3 | Abrir de novo | A fila continua pausada ou retoma conforme o estado; documentos já indexados não são refeitos |
| 12.4 | **Cancelar fila** | Fila vazia; o que foi indexado continua |
| 12.5 | (opcional) Encerrar à força o processo Python do modelo pelo Gerenciador de Tarefas durante a indexação | Mensagem "falha do modelo" com **Tentar novamente**; o restante do programa continua; nenhum documento marcado como erro |

## 13. Reinício e persistência

| # | Passo | Resultado esperado |
|---|---|---|
| 13.1 | Encerrar e reabrir o Episteme | Investigações, classificações, versões de estratégia, formato de citação escolhido e índice semântico presentes |
| 13.2 | Desmarcar **Busca semântica ativada** | Busca lexical e todo o resto continuam iguais |
| 13.3 | Criar um backup e conferir o tamanho | O índice semântico e o modelo **não** entram no backup |

## O que enviar

O `relatorio-testes-windows.txt`, este roteiro preenchido e as anotações de tempo, CPU e memória dos passos 4.1, 9.1, 10.1 e 11. Se a autoverificação reprovar (9.2), a mensagem exata.
