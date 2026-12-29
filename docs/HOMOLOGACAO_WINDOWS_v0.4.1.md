# Roteiro de homologação no Windows — Episteme v0.4.1

Para o pesquisador executar no próprio computador (Windows 11, Ryzen 7 5800H, 16 GB), a partir da v0.4.0 homologada. Anote em cada item **OK**, **Falhou** (com o que apareceu, de preferência com uma captura) ou **Não executado**. O que passou no Linux **não** substitui a conferência no Windows, e o que foi aberto no LibreOffice **não** substitui a abertura no Excel.

**Nota da v0.4.2:** as funcionalidades a homologar são as mesmas; instale a v0.4.2 seguindo [ATUALIZACAO_v0.4.2.md](ATUALIZACAO_v0.4.2.md) em vez dos itens 1.3 e 1.4 abaixo, espere `0.4.2` no item 1.5 e 349 testes de backend coletados no item 1.6.

Tempo estimado: 60 a 90 minutos. A v0.4.1 **não** altera o banco (continua na revisão `0008`) e **não** baixa nada.

## 1. Backup e atualização

| # | Passo | Resultado esperado |
|---|---|---|
| 1.1 | Na v0.4.0: Configurações → Backup e restauração → **Criar backup agora**; copie o arquivo para fora de `%LOCALAPPDATA%` | Backup criado e copiado |
| 1.2 | Anote: documentos, páginas indexadas, projetos, fichamentos, matrizes, investigações e execuções; em Configurações → Desempenho, o nº de trechos semânticos | Números de referência para o passo 2 |
| 1.3 | Conferir o SHA-256 do ZIP com o `.sha256`; desbloquear o ZIP (Propriedades → Desbloquear) | Valores iguais |
| 1.4 | Seguir [ATUALIZACAO_v0.4.1.md](ATUALIZACAO_v0.4.1.md) — de preferência o caminho B (`scripts\atualizar.cmd`), ainda não validado no Windows | Atalho abre a v0.4.1 |
| 1.5 | Configurações → **Sobre esta versão** | `0.4.1`, revisão `0008`; o item "Inteligência artificial" diz que IA generativa não está incluída e que a busca semântica local opcional existe desde a v0.4.0 |
| 1.6 | `scripts\testar.cmd` | Backend: 340 testes coletados (aprovados + pulados; pulados só os de OCR real, sem o Tesseract, e — se o extra semântico não estiver instalado nesta pasta — os que exigem numpy). Navegador: 10 aprovados. Enviar o `relatorio-testes-windows.txt` |

## 2. Dados preservados

| # | Passo | Resultado esperado |
|---|---|---|
| 2.1 | Conferir os números de 1.2 | Iguais |
| 2.2 | Abrir uma investigação com execuções antigas | Execuções e resultados intactos; campos novos (opções de recuperação, diagnóstico) simplesmente não aparecem nelas |

## 3. P0 — ativação semântica com um único modelo

Faça este passo **sem** a variável `EPISTEME_MODELO_SEMANTICO` (ver a seção "Variável de ambiente" do guia de atualização; remova-a e reinicie o Episteme).

| # | Passo | Resultado esperado |
|---|---|---|
| 3.1 | Configurações → **Desempenho e busca semântica** | "Modelos instalados: multilingual-e5-small-qint8"; "Modelo em uso: … (será usado ao ativar)" se ainda não houver escolha gravada, ou o modelo, se já houver; **nunca** "nenhum instalado" |
| 3.2 | Se a busca estiver ativada, desmarque e marque **Busca semântica ativada** de novo | A caixa fica habilitada; ativa sem pedir escolha; nada começa a indexar sozinho |
| 3.3 | Fechar e reabrir o Episteme | Busca continua ativada com o mesmo modelo; os 1.301 trechos (ou o número de 1.2) continuam no índice |
| 3.4 | Janela estreita e zoom 150% e 200% (Ctrl + / Ctrl −) nessa tela | Sem rolagem horizontal; propriedades em uma coluna |

## 4. Barras de busca e resultados

| # | Passo | Resultado esperado |
|---|---|---|
| 4.1 | Busca no conteúdo: digitar uma consulta e teclar **Enter** | Busca executada |
| 4.2 | Trocar a **Modalidade** (Lexical → Semântica) sem clicar em Buscar | Nada é buscado; aparece "Modalidade alterada: clique em Buscar para aplicar."; consulta e escopo continuam |
| 4.3 | Zoom 100%, 150% e 200% | Campo largo e botão Buscar na mesma linha (em 200% as opções podem ir para baixo); sem rolagem horizontal |
| 4.4 | Resultado com título longo; trecho longo → **Mostrar trecho inteiro**; **Copiar trecho** e colar no Word | Título em até 2 linhas (completo ao passar o mouse); trecho completo; texto colado idêntico ao do documento |
| 4.5 | Com documentos indexados semanticamente: consulta `Fotossíntese e desenvolvimento radicular de plantas tropicais`, modalidade **Semântica** | Resultados aparecem (a semântica sempre devolve os mais próximos), com o resumo "Similaridade nas N página(s)…" e o aviso de que nenhuma página contém os termos da consulta. Anote a similaridade máxima |
| 4.6 | Abrir **Opções de recuperação** e marcar "Nas páginas trazidas só pela parte semântica, exigir ao menos uma palavra da consulta"; clicar em Buscar | "Opções aplicadas: … ocultada(s)"; poucas ou nenhuma página |
| 4.7 | Uma consulta real da dissertação em **Híbrida** | Linha "Composição da híbrida: X pelos dois, Y só pela lexical, Z só pela semântica"; o quadro explica k (trechos) × constante de fusão RRF (60) |
| 4.8 | Consulta lexical natural como `saúde mental dos policiais` com e sem "Ignorar palavras funcionais" | Com a opção, aparecem as palavras ignoradas e, se a página não tinha "dos", mais resultados |
| 4.9 | `estresse ou burnout` (minúsculas) | Aviso de que "ou" em minúsculas é palavra comum e como escrever o operador |
| 4.10 | "Ocultar prováveis listas de referências" numa busca que hoje traz páginas de referências | Páginas de referências ocultadas e contadas; desmarcando, voltam com o chip "provável lista de referências". Anote páginas que foram ocultadas sem ser referências (falso positivo) ou referências não identificadas |

## 5. Investigação e comparador

| # | Passo | Resultado esperado |
|---|---|---|
| 5.1 | Abrir uma investigação com várias execuções | Seletor de execução largo (estratégia, versão, mecanismo, data, total); expressão separada do nome; **Registro técnico da execução** recolhível; avisos visíveis |
| 5.2 | Alternar **Agrupar por documento** × **Relevância global** | Lista muda sem nova execução |
| 5.3 | **Comparar com** outra execução | Identificação A/B, resumo (só A, só B, nas duas, totais), diferenças de parâmetros; abas por grupo com documentos paginados; grupo vazio com mensagem |
| 5.4 | Criar uma estratégia com opções de recuperação, executar e **Reexecutar** | A execução registra as opções; a reexecução as mantém |

## 6. XLSX no Excel

| # | Passo | Resultado esperado |
|---|---|---|
| 6.1 | Exportar uma matriz com textos longos em XLSX e abrir no **Excel** (Modo de Exibição Protegido: clique em "Habilitar edição" se quiser; não é preciso desativá-lo) | Texto com quebra de linha, alinhado no topo, linhas com altura suficiente, cabeçalho congelado e com filtro, inclusive na aba **Rastreabilidade** |
| 6.2 | Colunas de documento | Coluna "…: referência (ABNT, metadados aprovados)" com referência completa ou a marca "[REFERÊNCIA INCOMPLETA: …]" |
| 6.3 | Se existir célula muito longa | Aba "Notas da exportação" lista a célula; nada some sem aviso |
| 6.4 | Exportar a mesma matriz em DOCX e Markdown | Iguais à v0.4.0 |

## 7. Desempenho no acervo real

| # | Passo | Resultado esperado (metas do PROMPT 007) |
|---|---|---|
| 7.1 | Busca lexical de palavra comum na biblioteca | ~1 s |
| 7.2 | Executar estratégia lexical ampla | ≤ 2 s (no Linux, com 18 mil páginas encontradas, 1,6–2,3 s) |
| 7.3 | Busca e estratégia semântica e híbrida | ≤ 5 s |
| 7.4 | Gerenciador de Tarefas durante a semântica | Até ~2 GB a mais; "Liberar memória agora" devolve a memória |

Envie as anotações, as capturas das falhas e o `relatorio-testes-windows.txt`.
