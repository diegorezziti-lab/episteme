# Relatório de entrega — Episteme v0.1.0 (Incremento A, Fundação)

Data: 16/12/2026 · Engenharia: Claude · Autorização: PROMPT 002 (Product Owner) · Repositório: `diegorezziti-lab/episteme` (privado)

## 0. Aprovação

**Aprovado funcionalmente pelo Product Owner em 16/12/2026 (PROMPT 003, DECISIONS D22).** Itens conferidos pelo PO: criação de projeto, importação de PDF, metadados manuais, vínculo com projeto, visualização interna, zoom, abertura externa, deduplicação, backup, encerramento e reinicialização com persistência.

## 1. Situação em uma linha

O Incremento A está **implementado e testado no Linux e no Windows** (notebook do pesquisador, 16/12/2026 19:00: 54 + 2 testes aprovados; relatório em `docs/testes/relatorio-testes-windows-2026-12-16.txt`). Pendentes: conferência manual (atalho, "Abrir externamente", encerramento) e a **validação** pelo pesquisador.

## 2. Planejado × implementado × testado × validado

| Item (PROMPT 002 e proposta 001) | Planejado | Implementado | Testado (Linux) | Testado (Windows) | Validado (PO) |
|---|---|---|---|---|---|
| Instalação e inicialização local, navegador sem hospedagem | sim | sim | sim (instalação limpa a partir do ZIP) | sim (testes automáticos) | não |
| Segurança local (loopback, Host, token, anti-CSRF, CSP) | sim | sim | sim (12 testes + teste de rede real) | sim (testes automáticos) | não |
| Projetos: CRUD, arquivar, projeto ativo | sim | sim | sim | sim (testes automáticos) | não |
| Notas por projeto, isoladas | sim | sim | sim | sim (testes automáticos) | não |
| Biblioteca: importação individual e múltipla de PDF | sim | sim | sim | sim (testes automáticos) | não |
| Original preservado (SHA-256, somente leitura) e deduplicação | sim | sim | sim | sim (testes automáticos) | não |
| Metadados manuais, versionados, ausentes em branco | sim | sim | sim | sim (testes automáticos) | não |
| Exclusão com vínculos e confirmação | sim | sim | sim | sim (testes automáticos) | não |
| Visualizador PDF: páginas, zoom | sim | sim | sim (Chrome) | sim (testes automáticos) | não |
| Abrir original em aplicativo externo | sim | sim | parcial: rota testada com abridor simulado; abertura real **não** testada | **não** | não |
| Backup e restauração verificados | sim | sim | sim | sim (testes automáticos) | não |
| Temas claro, escuro e automático com tokens | sim | sim | sim (capturas + contraste WCAG) | sim (testes automáticos) | não |
| Módulos futuros como "Planejado" | sim | sim | sim | sim (testes automáticos) | não |
| Atalho na área de trabalho e encerramento documentado | sim | sim | parcial: scripts validados pelo analisador do PowerShell 7 no Linux; atalho **não** testado | **não** | não |
| Registro das versões instaladas | sim | sim (`versoes-instaladas.txt` gerado por `instalar`) | não (específico do Windows) | **não** | não |

## 3. Arquivos criados

Todos os arquivos são novos (primeira versão). Principais:

- `backend/episteme/`: `principal.py`, `aplicacao.py`, `seguranca.py`, `config.py`, `banco.py`, `modelos.py`, `api/esquemas.py`, `servicos/{armazenamento,backup,auditoria,erros}.py`, `migracoes/` (revisão `0001`).
- `backend/tests/`: `test_seguranca.py`, `test_projetos.py`, `test_biblioteca.py`, `test_backup.py`, `test_sistema.py`, `e2e/test_fluxo_navegador.py`, `pdf_sintetico.py`, `conftest.py`.
- `frontend/src/`: `App.tsx`, `contexto.tsx`, `api.ts`, `rotas.ts`, `tipos.ts`, `estilos/{tokens,global}.css`, `componentes/{Layout,VisualizadorPdf,PainelDocumento,FormularioProjeto}.tsx`, `paginas/{VisaoGeral,Projetos,ProjetoDetalhe,Biblioteca,DocumentoVisualizar,Configuracoes}.tsx`.
- `scripts/`: `instalar`, `iniciar`, `encerrar`, `testar` (.cmd e .ps1), `comum.ps1`, `criar-atalho.ps1`, `empacotar.sh`, `verificar_contraste.py`, `recursos/episteme.ico`.
- Documentação: `README.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `CHANGELOG.md`, `BACKLOG.md`, `CLAUDE.md`, `docs/{RELATORIO_v0.1.0,BACKUP_E_RESTAURACAO,LICENCAS,CONTRASTE}.md`, `docs/capturas/`, `docs/especificacao/` (pacote aprovado + PROMPT 002), `docs/propostas/PROPOSTA_TECNICA_001.md`.

## 4. Decisões técnicas relevantes

Estão detalhadas em `DECISIONS.md` (E01–E12). Em resumo:

- Python 3.14 via uv; séries estáveis em vez das versões mais recentes (Vite 7, TypeScript 5.9, PDF.js 5.7).
- pypdfium2 no lugar do PyMuPDF (AGPL).
- Interface já compilada dentro do ZIP, para que o Node.js não seja necessário.
- Nenhum metadado presumido a partir do PDF.
- Restauração sempre em pasta nova.
- Token de sessão local.
- Atalho com janela minimizada.

## 5. Testes efetivamente executados

### Ambiente Linux (contêiner de desenvolvimento), 16/12/2026

- Sistema: Linux 6.18 (Ubuntu 24.04), Python 3.14.6, SQLite 3.53.1 (FTS5 disponível), Node.js 22.23.5, Google Chrome for Testing 158.
- `cd backend && uv run --frozen pytest -v`: **54 aprovados, 0 falhas**.
- `cd backend && uv run --frozen pytest -m e2e -v`: **2 aprovados, 0 falhas**. O primeiro percorre o fluxo completo com navegador real e servidor em processo separado, incluindo reinício e encerramento. O segundo confirma que a porta não responde pelo IP de rede do contêiner.
- `cd frontend && npx tsc --noEmit`: sem erros de tipo. `npm run build`: compilação concluída.
- `python3 scripts/verificar_contraste.py`: 34 pares de cores (17 por tema) **todos aprovados** (veja `docs/CONTRASTE.md`).
- `scripts/empacotar.sh`: gerou `dist/Episteme-v0.1.0.zip` (≈ 6 MB, 507 arquivos).
- Instalação limpa a partir do ZIP, em pasta nova: `uv sync --frozen --no-dev`, `episteme diagnostico`, `episteme iniciar`. Resultados: a interface respondeu 200; `/entrar` com token respondeu 303; o estado via API foi lido; as fontes do PDF.js responderam 200; após `episteme encerrar`, a porta ficou fechada.
- Analisador sintático do PowerShell 7.7 (no Linux) sobre os 6 scripts `.ps1`: 0 erros. **Isto não equivale a executá-los no Windows.**

Aviso conhecido nos testes, sem efeito na execução: `StarletteDeprecationWarning` sobre o uso de `httpx` pelo cliente de testes.

Lista dos testes aprovados:

- test_backup.py::test_backup_e_restauracao_preservam_dados_e_vinculos — aprovado
- test_backup.py::test_restauracao_recusa_destino_nao_vazio — aprovado
- test_backup.py::test_restauracao_detecta_original_adulterado — aprovado
- test_backup.py::test_restauracao_recusa_caminho_malicioso — aprovado
- test_backup.py::test_zip_invalido — aprovado
- test_backup.py::test_backup_detecta_original_alterado_no_disco — aprovado
- test_backup.py::test_api_restaurar_e_ativar — aprovado
- test_backup.py::test_nome_de_backup_invalido — aprovado
- test_biblioteca.py::test_importar_preserva_original_byte_a_byte — aprovado
- test_biblioteca.py::test_duplicata_nao_cria_copia_fisica — aprovado
- test_biblioteca.py::test_duplicata_vincula_ao_projeto — aprovado
- test_biblioteca.py::test_importacao_multipla — aprovado
- test_biblioteca.py::test_arquivo_nao_pdf_renomeado — aprovado
- test_biblioteca.py::test_pdf_corrompido — aprovado
- test_biblioteca.py::test_arquivo_vazio — aprovado
- test_biblioteca.py::test_nome_com_caminho_e_controle_e_saneado — aprovado
- test_biblioteca.py::test_metadados_ausentes_ficam_em_branco — aprovado
- test_biblioteca.py::test_metadados_editaveis_versionados_e_persistentes — aprovado
- test_biblioteca.py::test_tipo_documento_invalido — aprovado
- test_biblioteca.py::test_exclusao_com_vinculo_exige_confirmacao_e_remove_original — aprovado
- test_biblioteca.py::test_exclusao_sem_vinculo_nao_pede_confirmacao — aprovado
- test_biblioteca.py::test_vincular_desvincular — aprovado
- test_biblioteca.py::test_abrir_externo_usa_aplicativo_do_sistema — aprovado
- test_biblioteca.py::test_original_ausente_gera_erro_claro — aprovado
- test_projetos.py::test_criar_listar_projeto — aprovado
- test_projetos.py::test_titulo_vazio_e_tipo_invalido — aprovado
- test_projetos.py::test_dois_projetos_persistem_apos_reinicio_sem_misturar_notas — aprovado
- test_projetos.py::test_editar_e_arquivar — aprovado
- test_projetos.py::test_excluir_projeto_exige_confirmacao_e_preserva_documentos — aprovado
- test_projetos.py::test_notas_crud — aprovado
- test_projetos.py::test_projeto_inexistente — aprovado
- test_projetos.py::test_visao_geral — aprovado
- test_seguranca.py::test_api_sem_token_recusada — aprovado
- test_seguranca.py::test_token_errado_recusado — aprovado
- test_seguranca.py::test_host_falso_recusado — aprovado
- test_seguranca.py::test_host_localhost_aceito — aprovado
- test_seguranca.py::test_escrita_sem_cabecalho_recusada — aprovado
- test_seguranca.py::test_origem_externa_recusada — aprovado
- test_seguranca.py::test_origem_local_aceita — aprovado
- test_seguranca.py::test_entrada_define_cookie_httponly_strict — aprovado
- test_seguranca.py::test_entrada_com_token_errado — aprovado
- test_seguranca.py::test_cabecalhos_de_seguranca — aprovado
- test_seguranca.py::test_sem_documentacao_publica_da_api — aprovado
- test_seguranca.py::test_nenhuma_conexao_externa — aprovado
- test_sistema.py::test_estado_informa_ia_indisponivel_de_forma_explicita — aprovado
- test_sistema.py::test_fts5_disponivel — aprovado
- test_sistema.py::test_tema_persistido — aprovado
- test_sistema.py::test_encerrar — aprovado
- test_sistema.py::test_alterar_pasta_de_dados — aprovado
- test_sistema.py::test_pasta_sincronizada_heuristica — aprovado
- test_sistema.py::test_migracao_em_banco_novo_e_idempotente — aprovado
- test_sistema.py::test_reaplicar_migracoes_preserva_dados — aprovado
- test_sistema.py::test_auditoria_sem_conteudo_sensivel — aprovado
- test_sistema.py::test_cli_diagnostico — aprovado
- e2e/test_fluxo_navegador.py::test_fluxo_completo_incremento_a — aprovado
- e2e/test_fluxo_navegador.py::test_servico_nao_escuta_fora_do_loopback — aprovado

### Ambiente Windows (notebook do pesquisador), 16/12/2026 19:00

Executado pelo pesquisador com `scripts\testar.cmd`. Relatório integral: `docs/testes/relatorio-testes-windows-2026-12-16.txt`.

- Sistema: Windows 11 Home Single Language 10.0.26300, AMD Ryzen 7 5800H, 15,4 GB de RAM (5,3 GB livres no início), Python 3.14.11, SQLite 3.50.4 (FTS5 disponível).
- Testes de backend: **54 aprovados, 0 falhas** (5,9 s).
- Ponta a ponta no Microsoft Edge: **2 aprovados, 0 falhas** (12,9 s), incluindo o teste de que a porta não responde pelo IP de rede.
- Instalação: concluída com `scripts\instalar.cmd` depois de duas ações do usuário. A primeira foi **desbloquear o ZIP** (Propriedades → Desbloquear), porque o Controle de Aplicativo Inteligente do Windows 11 bloqueou os scripts baixados. A segunda foi **instalar o uv** com `winget install --id=astral-sh.uv -e --source winget`. O Python baixado pelo uv e o `episteme.exe` **não** foram bloqueados.

Conferência manual pelo pesquisador (16/12/2026): importação de um PDF público de 81 páginas, visualizador e "Abrir externamente" funcionaram. Observação de usabilidade: com o painel direito recolhido, selecionar um documento não mostra os metadados. É preciso abrir o painel pelo botão da barra superior (registrado no BACKLOG; o PO optou por manter assim). Encerramento e reinicialização com persistência foram confirmados pelo PO.

## 6. Checklist dos critérios de aceitação do Incremento A

Legenda: ✅ atendido e testado no Linux · ⏳ depende de teste/validação no Windows · ➖ fora do escopo do Incremento A.

| # | Critério (proposta 001 §7, ACCEPTANCE_CRITERIA e PROMPT 002) | Situação | Evidência |
|---|---|---|---|
| 1 | Instalação pelo README em Windows limpo, sem administrador | ✅ | instalado no notebook do pesquisador; exigiu desbloquear o ZIP (Controle de Aplicativo Inteligente) |
| 2 | Iniciar abre o navegador; serviço não acessível pela rede | ✅ Linux e Windows | `test_servico_nao_escuta_fora_do_loopback` |
| 3 | Requisição sem token, com Host falso ou Origin externa é recusada | ✅ | `test_seguranca.py` |
| 4 | Dois projetos com notas persistem após reinício sem misturar notas | ✅ | `test_dois_projetos_persistem…` + e2e com reinício real |
| 5 | PDF importado preservado byte a byte e somente leitura | ✅ | `test_importar_preserva_original_byte_a_byte` |
| 6 | Duplicata não cria segunda cópia física e é informada | ✅ | `test_duplicata_nao_cria_copia_fisica` + e2e |
| 7 | Metadados editáveis persistem; ausentes em branco; versões | ✅ | `test_metadados_*` |
| 8 | PDF corrompido / não-PDF geram erro claro, sem registro parcial | ✅ | `test_pdf_corrompido`, `test_arquivo_nao_pdf_renomeado` |
| 9 | Exclusão com vínculo pede confirmação; sem órfãos; original removido | ✅ | `test_exclusao_*` + e2e |
| 10 | Backup restaurado em pasta de teste preserva dados, vínculos e hashes | ✅ | `test_backup_e_restauracao_preservam_dados_e_vinculos` + e2e |
| 11 | Migração sobre banco de versão anterior preserva dados | parcial | só existe a revisão 0001: testados banco novo e reaplicação; o teste entre versões fica para a 0002 |
| 12 | Nenhuma conexão de rede de saída | ✅ | `test_nenhuma_conexao_externa` |
| 13 | Navegação por teclado; nenhum botão sem função | ✅ parcial | foco visível, atalhos do visualizador, Enter/Espaço na tabela; não houve auditoria completa de acessibilidade com leitor de tela |
| 14 | Relatório com planejado/implementado/testado/validado | ✅ | este documento |
| 15 | Importação múltipla de PDF | ✅ | `test_importacao_multipla` + e2e |
| 16 | Visualização interna, navegação entre páginas e zoom | ✅ Linux e Windows (Edge) | e2e (capturas 04 e 07) |
| 17 | Abrir original em aplicativo externo | ⏳ | rota testada; abertura real só no Windows |
| 18 | Temas claro e escuro por tokens centralizados | ✅ | `tokens.css`, `docs/CONTRASTE.md`, capturas 05–07 |
| 19 | Atalho na área de trabalho que inicia e abre o navegador; encerramento documentado | ⏳ | `criar-atalho.ps1`, README |
| 20 | Módulos futuros discretos como "Planejado" | ✅ | capturas |
| 21 | Arquivo ilegível gera aviso, não texto inventado | ✅ (para PDFs inválidos) | não há extração de texto nesta versão |
| — | Busca por termo / página, destaques, anotações, DOCX/TXT/RIS/BibTeX | ➖ | Incremento B |

## 7. Capturas de tela da interface implementada

Geradas automaticamente pelo teste de ponta a ponta (Chrome, 1600×900, dados sintéticos), em `docs/capturas/`:

1. `01-visao-geral-vazia.png`: primeira abertura.
2. `02-projeto-com-notas.png`: projeto ativo com nota.
3. `03-biblioteca-metadados.png`: biblioteca com o painel de metadados.
4. `04-visualizador-pagina-1.png`: visualizador PDF no tema claro.
5. `05-visao-geral-tema-escuro.png`.
6. `06-biblioteca-tema-escuro.png`.
7. `07-visualizador-tema-escuro.png`.
8. `08-backup-restauracao.png`: backup criado e restauração verificada.

Os avisos temporários (notificações no canto da tela) foram ocultados só no momento da captura, para não cobrir o conteúdo.

## 8. Limitações conhecidas

- No Windows 11 com o Controle de Aplicativo Inteligente ativo, é preciso **desbloquear o ZIP antes de extrair**. Isso está documentado no README.
- Sem extração de texto, busca no conteúdo, OCR, destaques, anotações e outros formatos (Incremento B).
- Sem IA (Incremento C). O rodapé informa isso explicitamente.
- O filtro da biblioteca procura apenas nos metadados (título, autores, ano, nome do arquivo), não no conteúdo dos PDFs.
- PDFs protegidos por senha são recusados na importação.
- A deduplicação compara arquivos idênticos byte a byte. Versões diferentes do mesmo artigo são tratadas como documentos distintos.
- Sem backup agendado. Restaurar um backup de outra pasta exige copiá-lo para a pasta de backups ou usar a linha de comando.
- Trocar a pasta de dados ou ativar uma restauração exige reiniciar o Episteme.
- Um único usuário e uma única instância por usuário do Windows.
- As datas da interface aparecem no horário local. O nome do arquivo de backup usa UTC.
- Fontes do sistema (Segoe UI e Cambria): a aparência pode diferir fora do Windows.

## 9. Problemas conhecidos

- Nenhuma falha aberta nos testes executados.
- `StarletteDeprecationWarning` no cliente de testes (sem efeito no programa). Registrado no BACKLOG.

## 10. Pendências

1. ~~Executar `scripts\testar.cmd` no Windows~~ (feito em 16/12/2026: 56/56 aprovados).
2. Conferência manual no Windows: atalho, navegador, "Abrir externamente", três formas de encerramento e aparência na resolução habitual.
3. Validação do Product Owner e auditoria da direção científica.
4. Autorização para o Incremento B.

## 11. Instruções de uso

Veja o `README.md` (instalação em 3 passos, uso, encerramento e localização dos dados) e `docs/BACKUP_E_RESTAURACAO.md`.
