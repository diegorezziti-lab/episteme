# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Versões seguem SemVer.

## [Não lançado]

### Documentação
- Resultado dos testes no Windows do pesquisador (54 + 2 aprovados) e instruções para o Controle de Aplicativo Inteligente (desbloquear o ZIP) e para o winget (`--source winget`).

## [0.1.0] — 16/12/2026 — Incremento A (Fundação)

### Adicionado
- Serviço local (FastAPI/Uvicorn) que escuta somente em 127.0.0.1, com token de sessão por execução, verificação de Host/Origin, cabeçalho anti-CSRF e CSP restritiva.
- Banco SQLite com migrações Alembic (revisão `0001`) e verificação de FTS5 na inicialização.
- Projetos: criar, editar, arquivar, desarquivar, excluir (com confirmação) e definir o projeto ativo.
- Notas simples por projeto: criar, editar, excluir; isoladas entre projetos.
- Biblioteca central de PDFs: importação individual e múltipla; original preservado byte a byte, somente leitura, identificado por SHA-256; deduplicação sem nova cópia física; validação de assinatura e estrutura (PDFium); limite de 200 MB por arquivo; nome do arquivo saneado.
- Metadados bibliográficos manuais e versionados (inclui campos para normas); campos ausentes ficam em branco; histórico de versões.
- Vínculo de documentos a projetos; exclusão com integridade referencial e confirmação.
- Visualizador PDF interno (PDF.js): navegação entre páginas, zoom (botões, Ctrl+/−, ajustar à largura, 100%) e abertura do original no aplicativo padrão do Windows.
- Backup em ZIP com manifesto e SHA-256 de cada arquivo; restauração verificada em pasta nova; ativação da pasta restaurada na próxima inicialização; backup automático antes de migrações.
- Interface em português com três painéis redimensionáveis e recolhíveis, temas claro, escuro e automático a partir de tokens centralizados, rodapé com o estado real do serviço e módulos futuros marcados como "Planejado".
- Scripts Windows: `instalar`, `iniciar`, `encerrar`, `testar` (.cmd/.ps1) e atalho na área de trabalho.
- Linha de comando `episteme` com os comandos iniciar, encerrar, abrir, backup, restaurar e diagnostico.
- Testes: 54 testes de backend e 2 de ponta a ponta com navegador real; verificação de contraste WCAG.
- Documentação: README, ARCHITECTURE, DECISIONS (com decisões de engenharia E01–E12), BACKLOG, relatório de entrega, procedimento de backup, licenças e capturas de tela.
