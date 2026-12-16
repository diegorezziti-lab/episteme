# Registro das decisões aprovadas
15/12/2026 — baseline conceitual. Fonte: escolhas explícitas do pesquisador ao longo do planejamento nesta conversa. Os detalhes completos estão no PRD e documentos especializados.

| ID | Decisão | Estado |
|---|---|---|
| D01 | Aplicação local no navegador Windows, pessoal e expansível; múltiplos projetos | Aprovada |
| D02 | IA exclusivamente local; bases públicas externas para descoberta autorizada | Aprovada |
| D03 | Investigação somente sobre documentos previamente importados; modo rigoroso | Aprovada |
| D04 | Word permanece ambiente de escrita; exportação/cópia, suplemento futuro | Aprovada |
| D05 | Biblioteca central, PDF/DOCX/TXT/RIS/BibTeX, coleções e etiquetas, leitor interno, notas, Zotero, metadados revisáveis | Aprovada |
| D06 | Estratégias sugeridas pela IA e aprovadas; seleção manual dos resultados externos; histórico, tradução local, revisões e mapas, contrapontos padrão nas análises profundas | Aprovada |
| D07 | Afirmações sem suporte com advertência explícita; interpretações separadas; verificação automática e humana; citações exatas; auditoria e testes recorrentes | Aprovada |
| D08 | Matrizes personalizáveis com origem por célula, conceitos por autor, seis fichamentos e modelos, banco de argumentos, compartilhamento explícito, avaliação por delineamento, versões | Aprovada |
| D09 | Exportação Word/Excel/PDF/RIS/BibTeX/Markdown; exclusivamente ABNT (substitui APA) | Aprovada |
| D10 | Projetos personalizáveis, contexto automático, controle metodológico, seis diários, Gantt, versões Word, ética, orientação, alertas não vinculantes | Aprovada |
| D11 | Documental, qualitativo Bardin/Spink, codificação assistida revisada, transcrição/pseudonimização local, estatística/epidemiologia/psicometria, scripts reproduzíveis, triangulação, instrumentos licenciados | Aprovada |
| D12 | Auditoria multidimensional, perfis/bancas personalizáveis, notas justificadas, editais, correções pontuais, versões, defesa, similaridade local limitada, pareceres e autonomia | Aprovada |
| D13 | Design petróleo/bronze/marfim; temas, três painéis, abas, tela dividida, sessão, dashboard, busca/atalhos, personalização, PT-BR, fila e cancelamento, menus/contexto | Aprovada |
| D14 | Simplicidade e hardware existente; não exigir IA poderosa para problemas hipercomplexos | Aprovada |
| D15 | Monólito modular e stack candidata, modelo compacto, divisão A–D do MVP | **Aprovada em 16/12/2026 (PROMPT 002)** com ajustes: React/TypeScript, Python/FastAPI, SQLite, SQLAlchemy/Alembic; pypdfium2 condicionado à qualidade da extração; Ollama como padrão de IA local (Incremento C), llama.cpp como alternativa |
| D16 | Dados públicos/sintéticos no MVP; dados empíricos isolados, sem prontuários | **Aprovada em 16/12/2026**: criptografia própria em repouso adiada até antes do uso de dados sensíveis; MVP somente com dados públicos, autorizados ou sintéticos |

| D17 | Repositório Git privado no GitHub somente para código, documentação e materiais de teste públicos ou sintéticos | Aprovada em 16/12/2026 (repositório `diegorezziti-lab/episteme`) |
| D18 | Pasta de dados padrão `%LOCALAPPDATA%\Episteme`, fora do OneDrive, alterável pelo usuário | Aprovada em 16/12/2026 |
| D19 | Corpus de testes científicos e gabarito preparados pela engenharia e revisados pela direção científica e pelo pesquisador antes da validação do Incremento C | Aprovada em 16/12/2026 |
| D20 | Incremento A ampliado: importação múltipla, visualizador básico de PDF (páginas, zoom), abrir original externamente; temas claro e escuro com tokens centralizados; atalho na área de trabalho; módulos futuros discretos como "Planejado" | Aprovada em 16/12/2026 (PROMPT 002) |
| D21 | Distinguir existência bibliográfica, localização, correspondência literal, sustentação semântica, adequação contextual, qualidade metodológica e aprovação humana; correspondência literal não implica aprovação | Aprovada em 16/12/2026; prevista em ARCHITECTURE.md, implementação nos Incrementos C–D |
| D22 | Episteme v0.1.0 aprovado funcionalmente para evolução (56 testes no Linux e 56 no Windows; instalação e uso no computador do pesquisador; nenhuma falha impeditiva) | Aprovada em 16/12/2026 (PROMPT 003) |
| D23 | Incremento B autorizado, incluindo a estabilização TEC-001 a TEC-004; Incremento C não autorizado | Aprovada em 16/12/2026 (PROMPT 003) |
| D24 | Abrir automaticamente o painel de propriedades ao selecionar um documento: não implementar por ora | Decisão do PO em 16/12/2026 |

Alterações futuras: registrar data, responsável, justificativa, alternativa, impacto e aprovação. Não reinterpretar escolhas aprovadas sem autorização. Software: versão 0.1.0 (Incremento A) implementada em 16/12/2026; ver CHANGELOG.md.


---

# Decisões de engenharia (Claude)

Registradas conforme CLAUDE.md. Formato: data, decisão, justificativa, alternativa, impacto.

| ID | Data | Decisão | Justificativa | Alternativa considerada | Impacto |
|---|---|---|---|---|---|
| E01 | 16/12/2026 | Python 3.14 gerenciado pelo `uv`, dependências fixadas em `uv.lock` | O uv instala o Python sozinho (um pré-requisito a menos); a série 3.14 é madura e recebe correções; há wheels Windows de todas as dependências | Python 3.13 (somente correções de segurança desde out/2026); 3.15 (lançado em out/2026, ecossistema menos testado) | Instalação reprodutível |
| E02 | 16/12/2026 | Preferir a última correção de séries estáveis e consolidadas (Vite 7.3, TypeScript 5.9, React 19.2, PDF.js 5.7, react-resizable-panels 3.0) em vez das versões mais recentes (Vite 8, TypeScript 7, PDF.js 6) | Diretriz do PROMPT 002: estabilidade e compatibilidade acima de novidade | Versões mais recentes | Atualização deliberada no futuro |
| E03 | 16/12/2026 | pypdfium2 (Apache/BSD) para validar e contar páginas de PDFs; PyMuPDF não usado | PyMuPDF é AGPL-3.0 | PyMuPDF | Extração de texto (Inc. B) será avaliada com pypdfium2; se insuficiente, rediscutir com dados |
| E04 | 16/12/2026 | Interface distribuída já compilada dentro do ZIP | O usuário não precisa instalar Node.js | Compilar na instalação (exigiria Node) | Node só para desenvolvimento |
| E05 | 16/12/2026 | Token de sessão por execução + verificação de Host/Origin + cabeçalho anti-CSRF | SECURITY.md: "não presumir que localhost é segurança suficiente" | Somente loopback | Outros sites e outros usuários do Windows não acessam a API |
| E06 | 16/12/2026 | Nenhum metadado é extraído automaticamente do PDF na importação (nem o campo Title interno) | Esses campos costumam estar errados (por exemplo, "Microsoft Word - doc1.docx"); a regra é não presumir | Pré-preencher com metadados internos | O usuário preenche manualmente; sugestões rastreáveis podem vir no Inc. B |
| E07 | 16/12/2026 | Deduplicação por SHA-256 do arquivo inteiro | Determinística e verificável | Comparação por título/DOI (heurística) | Versões diferentes do mesmo artigo (arquivos distintos) não são unificadas automaticamente |
| E08 | 16/12/2026 | Restauração sempre em pasta nova, com ativação explícita na próxima inicialização | Preservar os dados atuais; permitir conferência antes da troca | Sobrescrever a pasta atual | Requer reinício para usar dados restaurados |
| E09 | 16/12/2026 | Testes de interface por Playwright (Python) contra o servidor real; sem Vitest nesta versão | Cobre o fluxo real com menos ferramentas; a lógica de interface ainda é simples | Vitest para componentes | Reavaliar quando houver lógica de interface relevante |
| E10 | 16/12/2026 | Fontes do sistema (Segoe UI para a interface, Cambria para títulos) em vez de fontes embutidas | Zero downloads e boa legibilidade no Windows; o DESIGN_SYSTEM deixa a tipografia como proposta | Fontes livres embutidas | Aparência pode variar fora do Windows |
| E11 | 16/12/2026 | Atalho abre uma janela PowerShell minimizada com o serviço | Erros de inicialização ficam visíveis; fechar a janela também encerra | Processo oculto (pythonw) | Uma janela minimizada na barra de tarefas enquanto o Episteme está aberto |
| E12 | 16/12/2026 | `opentelemetry-api` aceito como dependência transitiva obrigatória do FastAPI | É só a API de instrumentação, sem SDK nem exportador; o teste de rede confirma ausência de conexões | Trocar o framework | Nenhum |
