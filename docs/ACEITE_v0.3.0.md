# Checklist de aceite — Episteme v0.3.0 (PROMPT 005)

Legenda: **I** implementado · **P** parcial · **A** adiado · **T** testado automaticamente no Linux (nome do teste) · **W** validado no Windows. Nenhum item tem **W** ainda: a validação no Windows e a homologação são do Product Owner.

## Frente A — Biblioteca

| Requisito | Estado | Teste no Linux | Windows |
|---|---|---|---|
| SIS-002 causa investigada antes de corrigir | I | medição em `docs/carga/carga-v030-sis002.json` (antes/depois) | pendente |
| SIS-002 interface responsiva, bloqueios curtos, prioridade interativa | I | `test_07`, teste de carga (5.571 págs.) | pendente |
| SIS-002 pausar, interromper, retomar; progresso persistente | I | `test_06a`, `test_21`, e2e v0.3.0 | pendente |
| SIS-002 fila persistente visível, sem percentuais inventados | I | e2e v0.3.0 (fila no rodapé) | pendente |
| INT-005 página física × editorial × origem × ambígua nos resultados | I | `test_01`, `test_02` | pendente |
| INT-005 confirmação da página editorial por trecho; dupla não presumida | I | `test_02`, `test_14` | pendente |
| INT-006 bruto e normalizado separados; ambiguidade registrada; ambas as formas na recuperação; forma presumida não exibida como literal | I | `test_03`, `test_03b`, `test_03c` | pendente |
| INT-007 sete estados; páginas totais/pesquisáveis/sem texto; sem cor de sucesso para não pesquisável | I | `test_04`, e2e v0.3.0 | pendente |
| BIB-009 OCR opcional, por/eng, 3 modos, original e SHA preservados, texto separado e identificado, ferramenta/versão/idioma/parâmetros, progresso real, pausa/retomada, falha por página, busca no OCR, acesso ao original, confiança registrada | I | `test_05a`, `test_05b`, `test_06b` (Tesseract 5.3.4 real) | pendente; exige instalação do Tesseract pelo pesquisador |
| BIB-010 coleção pai inclui descendentes, documentos distintos, opção "só diretos" | I | `test_08`, `test_biblioteca_v021` (ajustado) | pendente |
| BIB-011 unificação de etiquetas: prévia completa; filtro velho; seleção alterada | I (causa original não reproduzida) | `test_09` | pendente (repetir 3 vezes, roteiro 4.2) |
| BIB-012 destino explícito, coleção/etiqueta opcionais, lote vincular/desvincular sem excluir | I | `test_10`, `test_11`, e2e v0.3.0 | pendente |
| BIB-013 classes de comparação de autoria; institucionais; sobrenome primeiro sem alterar o original | I | `test_12` | pendente |
| BIB-014 revisão centralizada | I | `test_12b`, e2e v0.3.0 | pendente |
| BIB-015 nome do arquivo só como nome provisório | I | `test_12b`, e2e v0.3.0 | pendente |
| BIB-016 total de páginas × intervalo; valores existentes preservados e sinalizados | I | `test_12b` | pendente |
| UX-013 menu em ícones; lateral redimensionável; rolagem independente; pesquisa em coleções e etiquetas; dicas; tamanhos lembrados | I | e2e v0.3.0 (menu) | pendente |
| UX-014 paginação editorial a partir do visualizador | I | sem teste automatizado específico | pendente |
| UX-015 marcadores técnicos distinguidos; renomear local; manuais; PDF intocado | I | `test_ux015` | pendente |
| UX-016 grupos recolhíveis, expandir/recolher tudo, contagens, ordenação, estado mantido | I | `test_ux016`, e2e v0.2.1 | pendente |
| UX-017 contexto ampliado em formato de leitura; bruto disponível | I | `test_ux017` | pendente |
| UX-018 filtrar documentos × buscar no conteúdo; alvos maiores | I | revisão visual (capturas) | pendente |

## Frente B — Fichamentos

| Requisito | Estado | Teste no Linux | Windows |
|---|---|---|---|
| FIC-001 seis modalidades e modelos próprios; criação a partir de documento, trecho, destaque, anotação ou projeto | I (modelos próprios só pela API) | `test_13`, e2e v0.3.0 | pendente |
| FIC-002 tipos epistêmicos dos itens | I | `test_13` | pendente |
| FIC-003 localização (documento, SHA, página física, editorial e origem, origem do texto) | I | `test_13`, `test_14` | pendente |
| FIC-004 estados automáticos de conferência + conferência humana | I | `test_14`, e2e v0.3.0 | pendente |
| FIC-005 versões e reutilização com origem | I (restaurar versão pela interface: A) | `test_13`, `test_16` | pendente |
| FIC-006 lista, filtros e fluxo | I | `test_13`, `test_17` | pendente |

## Frente C — Evidências

| Requisito | Estado | Teste no Linux | Windows |
|---|---|---|---|
| EVI-001 modelos e tipos de coluna | I (salvar modelo próprio pela interface: A) | `test_15` | pendente |
| EVI-002 rastreabilidade por célula, várias fontes, célula sem suporte sinalizada | I | `test_15`, e2e v0.3.0 | pendente |
| EVI-003 banco de conceitos sem consolidação automática | I | `test_16` | pendente |
| EVI-004 banco de argumentos, quatro relações, notas separadas, contagem com aviso | I | `test_16` (independência entre projetos: `test_17`) | pendente |
| EVI-005 campos metodológicos manuais, sem pontuação | I | `test_15` | pendente |
| EVI-006 histórico e reutilização | I | `test_15`, `test_16` | pendente |
| EVI-007 fichamento → linha da matriz | I | `test_evi007`, e2e v0.3.0 | pendente |

## Seções 11 a 13

| Requisito | Estado | Teste no Linux | Windows |
|---|---|---|---|
| Exportação DOCX, XLSX, Markdown; cópia de citação; ABNT só com aprovados; incompletas sinalizadas | I | `test_18` (estrutura dos arquivos) | pendente: abrir no Word e no Excel |
| Atualização direta da v0.2.1; backup antes; migração versionada; recuperação documentada | I | `test_19`, teste cruzado com o código real da v0.2.1 (ida e volta) | pendente |
| Backup e restauração isolados com os novos registros | I | `test_20` | pendente |
| Encerramento e reinício preservando dados e retomando tarefas | I | `test_21`, e2e (ciclo de servidor) | pendente |
| Preservação total dos dados | I | `test_19`, `test_20`, `test_21` (o teste 22 do PROMPT 005 está coberto por eles; não há função `test_22` separada), teste cruzado | pendente |
| Teste de carga ≈25 PDFs, ≥ 5.500 páginas | I | 24 PDFs, 5.571 páginas (`docs/carga/carga-v030-final.json`) | pendente com a biblioteca real |
| Não excluir, enfraquecer ou desativar testes | cumprido | 188 da v0.2.1 continuam; alterações justificadas no relatório | — |
