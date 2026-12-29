# Episteme

Estação de trabalho científica pessoal e local, usada pelo navegador do Windows e escrita em português brasileiro.

**Versão atual: 0.4.3 (candidata corretiva: histórico das execuções exportado do registro gravado, matriz com estados de verificação, campo de similaridade digitável, comparador em português, identificação de páginas mistas de referências e opção de termos discriminativos; mesmo Python oficial assinado da 0.4.2).** Inclui projetos com notas; biblioteca central de PDFs com originais preservados por SHA-256; extração e busca no texto com página física e editorial; coleções, etiquetas, destaques e anotações; OCR local opcional com o Tesseract instalado por você; fichamentos em seis modalidades com conferência das citações no texto do documento; matrizes de evidências com fonte por célula; bancos de conceitos e de argumentos; módulo de Investigação com estratégias booleanas, escopo documental, execuções registradas e classificação manual; busca semântica e híbrida **opcionais**, com modelo local instalado só por pedido seu; referências ABNT só com metadados aprovados; exportação para Word (DOCX), Excel (XLSX) e Markdown.
Ela **não** inclui IA generativa, modelos de linguagem, importação de DOCX/TXT/RIS/BibTeX nem consultas automáticas a bases externas (a consulta ao Crossref só acontece quando você pede). Sem o modelo opcional, tudo funciona com a busca lexical. Veja [BACKLOG.md](BACKLOG.md).

**Já usa a v0.4.2?** Siga [docs/ATUALIZACAO_v0.4.3.md](docs/ATUALIZACAO_v0.4.3.md) (`scripts\atualizar.cmd`, sem migração do banco). Roteiro de homologação: [docs/HOMOLOGACAO_WINDOWS_v0.4.3.md](docs/HOMOLOGACAO_WINDOWS_v0.4.3.md). **Na v0.4.0 ou v0.4.1?** Siga antes [docs/ATUALIZACAO_v0.4.2.md](docs/ATUALIZACAO_v0.4.2.md). Se o Episteme não abrir, execute `scripts\diagnosticar.cmd` (somente leitura). Roteiro de homologação: [docs/HOMOLOGACAO_WINDOWS_v0.4.1.md](docs/HOMOLOGACAO_WINDOWS_v0.4.1.md). **Ainda na v0.3.0?** Siga [docs/ATUALIZACAO_v0.4.0.md](docs/ATUALIZACAO_v0.4.0.md): `scripts\atualizar.cmd` faz backup, instala a 0.4.0 em outra pasta e o primeiro início atualiza o banco sozinho. Versões anteriores à 0.3.0 devem passar primeiro pela 0.3.0. Roteiro de homologação: [docs/HOMOLOGACAO_WINDOWS_v0.4.0.md](docs/HOMOLOGACAO_WINDOWS_v0.4.0.md).

Os dados ficam no seu computador. Nenhum documento é enviado à internet: o serviço escuta somente em `127.0.0.1`.

---

## Instalação no Windows (uma vez)

Requisitos: Windows 10 ou 11 de 64 bits e cerca de 500 MB livres. Não é preciso ter privilégio de administrador nem trocar o hardware.

1. **Instale o Python 3.14 oficial** (python.org, gratuito, assinado digitalmente pela Python Software Foundation). Ele é exigido desde a v0.4.2 porque o Controle Inteligente de Aplicativos (Smart App Control) do Windows 11 bloqueia programas sem assinatura, como o Python que o uv baixaria sozinho:
   ```powershell
   winget install --id Python.Python.3.14 -e --source winget
   ```
   (ou o "Windows installer (64-bit)" de https://www.python.org/downloads/windows/). Nenhuma proteção do Windows precisa ser desativada.
2. **Instale o `uv`**, o gerenciador que instala as bibliotecas. Abra o PowerShell e execute **um** destes comandos:
   ```powershell
   winget install --id=astral-sh.uv -e --source winget
   ```
   ou
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
   Depois, feche e abra o PowerShell de novo.
3. **Desbloqueie e extraia o pacote.** Clique com o botão direito em `Episteme-v0.4.3.zip`, vá em **Propriedades**, marque **Desbloquear** e clique em **OK**. Sem isso, o Controle de Aplicativo Inteligente do Windows 11 bloqueia os scripts. Depois, extraia em uma pasta local, como `C:\Programas\Episteme`. Não use uma pasta do OneDrive.
4. **Execute** `scripts\instalar.cmd` com um duplo clique. O script:
   - procura o Python 3.14 oficial e confere a assinatura digital (para, com instruções, se não houver; nunca baixa um Python sem assinatura);
   - instala as bibliotecas com as versões fixadas em `backend/uv.lock` e confere se o Python do ambiente está assinado e executa;
   - faz um backup dos dados existentes, se houver;
   - registra as versões instaladas em `versoes-instaladas.txt`;
   - cria o atalho **Episteme** na área de trabalho.

O pacote ZIP já traz a interface compilada, então o Node.js **não** é necessário. O Node só é exigido para quem instalar a partir do repositório Git (veja "Desenvolvimento").

## Uso

- **Abrir:** use o atalho **Episteme** na área de trabalho. Uma janela do PowerShell abre minimizada (é o serviço local) e o navegador padrão abre o Episteme automaticamente.
- **Encerrar**, de qualquer um destes jeitos:
  - clique em **Encerrar** no canto superior direito da interface;
  - execute `scripts\encerrar.cmd`;
  - feche a janela minimizada "Episteme — serviço local".
- **Abrir de novo com o serviço já rodando:** use o atalho outra vez. Ele detecta a instância em execução e apenas abre o navegador.

### Onde ficam os dados

`%LOCALAPPDATA%\Episteme\dados\`, que normalmente é `C:\Users\<você>\AppData\Local\Episteme\dados\`. Lá ficam:

| Pasta ou arquivo | Conteúdo |
|---|---|
| `episteme.db` | banco SQLite (projetos, notas, metadados, vínculos, texto extraído e índice de busca, destaques e anotações) |
| `originais\` | cópias somente leitura dos PDFs importados, nomeadas pelo SHA-256 |
| `backups\` | arquivos `episteme-backup-AAAAMMDD-HHMMSS.zip` |
| `logs\` | diagnóstico sem conteúdo de documentos |

A pasta pode ser alterada em **Configurações → Pasta de dados**. A mudança vale na próxima inicialização, e os dados não são movidos automaticamente: para levá-los, use backup e restauração.

### Busca, destaques e anotações

- Ao importar, o texto de cada PDF é extraído em segundo plano, página por página. O rodapé mostra o progresso, e a biblioteca permite interromper e retomar. O PDF nunca é alterado.
- Busque pela caixa no topo da tela ou pelo menu **Busca no texto**. Use aspas para frases exatas, `OU`, `NÃO` (ou `-palavra`) e `palavra*` para prefixo. Acentos e maiúsculas são ignorados. Um clique no resultado abre o documento na página certa.
- No visualizador, selecione um trecho para destacar (quatro cores) ou copiar. **Ctrl+F** busca no documento e **F3** vai à próxima ocorrência. Destaques e anotações pertencem ao projeto ativo; sem projeto ativo, ficam na biblioteca central.
- Páginas sem camada de texto (por exemplo, digitalizadas, em branco ou só com imagem) só ficam pesquisáveis depois de OCR. O OCR é opcional, local e pedido por documento na aba **Detalhes técnicos**; exige o Tesseract instalado por você (o Episteme não baixa programas nem idiomas). A aba **Detalhes técnicos** do documento lista essas páginas, com link para abri-las.
- Entre aspas, a busca encontra só a frase exata, mesmo quando ela quebra de uma linha para outra. O resultado mostra quantos documentos, páginas e ocorrências foram encontrados e pode ser agrupado por documento.

### Organização da biblioteca (v0.2.1)

- A lateral da biblioteca mostra a árvore de coleções (pastas virtuais: um documento pode estar em várias, sem cópia de arquivo) e as etiquetas. Excluir uma coleção nunca exclui documentos.
- Marque vários documentos para classificá-los em lote (adicionar ou remover coleções e etiquetas).
- O painel de propriedades tem as abas **Metadados** (inclui sugestões, consulta opcional ao Crossref pelo DOI e paginação editorial), **Organização**, **Anotações** e **Detalhes técnicos**.
- A página editorial (impressa) só é usada quando o pesquisador a registra: por intervalo em **Metadados → Paginação editorial** ou em cada destaque. O Episteme não deduz a página editorial.

### Fichamentos e evidências (v0.3.0)

- **Fichar:** selecione um trecho no visualizador e clique em **Fichar**, ou use **Fichar** em um destaque. O trecho entra como citação direta, com documento, página física e (se você confirmar) página editorial. O Episteme confere o trecho com o texto do documento e mostra o resultado (localizada, após normalização, ambígua, texto de OCR ou não localizada); a conferência no original é sua e fica registrada à parte.
- **Fichamentos** (menu): lista com filtros, editor com os campos da modalidade, itens tipados (citação, paráfrase, síntese, interpretação, comentário, hipótese, questão), versões, reutilização em outro projeto (cópia com origem) e exportação DOCX ou Markdown.
- **Evidências** (menu, por projeto): matrizes com colunas tipadas e fontes por célula (células sem fonte ficam sinalizadas), linhas criadas a partir de fichamentos, exportação XLSX; banco de conceitos (definições lado a lado e relações declaradas por você); banco de argumentos (evidências favoráveis, contrárias, contextuais e limitadoras, com notas separadas). Contagens não expressam verdade nem qualidade.
- **Revisão de metadados** (menu): documentos incompletos, sugestões lado a lado com o valor aprovado, alertas e possíveis duplicatas. Sem título aprovado, o nome do arquivo aparece só como nome provisório.
- **Importação:** antes de importar, você escolhe o destino (padrão: só a biblioteca central).
- **Rodapé:** clique no estado da indexação para ver a fila, pausar ou continuar.

### Investigação (v0.4.0)

- Em **Investigação**, crie uma investigação no projeto (questão, objetivo, hipóteses, protocolo do modelo escolhido). O modelo organiza o registro; não certifica metodologia.
- Em **Estratégias de busca**, escreva a expressão com `AND`/`OR`/`NOT` (ou `E`/`OU`/`NÃO`, sempre em maiúsculas), aspas para frase exata, parênteses para agrupar e `*` para prefixo, por exemplo `("saúde mental" OR "mental health") AND (policial OR police)`. Erros aparecem com a posição. Defina o escopo (projeto ou biblioteca, coleções, etiquetas, documentos, tipos, período) e clique em **Executar e registrar**. No mecanismo lexical, sinônimos e traduções entram só se você os escrever; veja a busca semântica opcional abaixo. Todas as páginas encontradas ficam acessíveis, com paginação (não há mais o limite de 2.000).
- Cada execução fica registrada e não muda depois. Em **Resultados**, classifique cada página (excluir exige justificativa) e use **Usar este resultado…** para criar fichamento, definição, evidência, fonte de matriz ou anotação sem redigitar. Em **Área de trabalho**, reúna selecionados, vínculos, dúvidas, contrapontos e lacunas. Exporte em DOCX ou Markdown.

### Busca semântica local (opcional; v0.4.0)

Recurso opcional que encontra trechos próximos da consulta mesmo com outras palavras ou em outro idioma (por exemplo, "coping" encontra "estratégias de enfrentamento"). Complementa a busca lexical, que continua igual. Roda só neste computador, na CPU, sem internet depois de instalado. Proximidade não é prova, causalidade, qualidade metodológica nem grau de confiança.

**Ativação (uma vez, só se você quiser):**

1. Feche o Episteme. Na pasta do programa, execute `scripts\ativar-semantica.cmd`.
2. O script instala as dependências opcionais (onnxruntime, tokenizers e numpy, versões fixadas; cerca de 60 MB) e mostra o modelo: `intfloat/multilingual-e5-small`, variante quantizada int8, licença MIT, revisão `614241f622f5…`, 135 MB, de `https://huggingface.co/intfloat/multilingual-e5-small`. Digite `SIM` para baixar. Cada arquivo tem tamanho e SHA-256 conferidos; se não conferir, nada é instalado. O modelo fica em `%LOCALAPPDATA%\Episteme\modelos`.
   - Sem internet neste computador: baixe antes `onnx/model_qint8_avx512_vnni.onnx` e `tokenizer.json` da revisão indicada e use `scripts\ativar-semantica.cmd -DePasta D:\pasta\com\os\arquivos` (mesma conferência).
   - Se a variante quantizada não funcionar neste processador, instale a de precisão completa: `scripts\ativar-semantica.cmd -Modelo multilingual-e5-small` (487 MB, usa mais memória).
3. Abra o Episteme, vá a **Configurações → Desempenho e busca semântica**, marque **Busca semântica ativada**, escolha o perfil (Econômico, Equilibrado ou Alto desempenho) e peça a indexação de um projeto, coleções, documentos ou da biblioteca inteira. A indexação roda em segundo plano, pode ser pausada, cancelada e retomada, e não começa sozinha.
4. Em **Investigação → Estratégias de busca**, escolha o mecanismo **Semântico** (consulta em linguagem natural) ou **Híbrido** (expressão booleana + consulta semântica). Cada execução registra modelo, revisão, parâmetros e processador. Na tela **Busca no conteúdo**, a modalidade também pode ser trocada para Semântica ou Híbrida (lexical é o padrão); essa busca rápida não fica registrada.
5. Ao carregar, o modelo é conferido com vetores de referência (autoverificação). Se a variante quantizada não for fiel neste processador, a semântica é recusada com a recomendação da variante de precisão completa. O modelo roda num processo separado: "Liberar memória" devolve toda a memória dele ao sistema.

**Para desativar:** desmarque em Configurações. O índice semântico pode ser apagado lá mesmo ("Apagar e reconstruir índice"); documentos, fichamentos, investigações e execuções antigas não são afetados. O backup não inclui o índice nem o modelo (são reconstruíveis).

### Atualizar para uma nova versão

A partir da v0.2.1, execute `scripts\atualizar.cmd` da pasta da versão instalada e escolha o ZIP da nova versão. Da 0.3.0 para a 0.4.0: [docs/ATUALIZACAO_v0.4.0.md](docs/ATUALIZACAO_v0.4.0.md).

### Backup

Use **Configurações → Backup e restauração**. O procedimento completo está em [docs/BACKUP_E_RESTAURACAO.md](docs/BACKUP_E_RESTAURACAO.md).

## Testes no Windows

Execute `scripts\testar.cmd`. O script instala as dependências de teste (pytest e Playwright para Python), roda os testes de backend e o teste de ponta a ponta no Microsoft Edge que já vem no Windows, e grava `relatorio-testes-windows.txt` na pasta do programa.

## Documentação

| Documento | Conteúdo |
|---|---|
| [CHANGELOG.md](CHANGELOG.md) | alterações por versão |
| [BACKLOG.md](BACKLOG.md) | o que falta, por incremento |
| [DECISIONS.md](DECISIONS.md) | decisões do Product Owner e da engenharia |
| [ARCHITECTURE.md](ARCHITECTURE.md) | arquitetura técnica implementada |
| [docs/RELATORIO_008.md](docs/RELATORIO_008.md) | v0.4.3: registro das execuções, interface, recuperação, avaliação e medições 0.4.2 × 0.4.3 |
| [docs/ATUALIZACAO_v0.4.3.md](docs/ATUALIZACAO_v0.4.3.md) | atualização 0.4.2 → 0.4.3 |
| [docs/HOMOLOGACAO_WINDOWS_v0.4.3.md](docs/HOMOLOGACAO_WINDOWS_v0.4.3.md) | roteiro de homologação da v0.4.3 |
| [docs/RELATORIO_007A.md](docs/RELATORIO_007A.md) | v0.4.2: causa do bloqueio pelo Smart App Control, solução, alternativas de assinatura |
| [docs/ATUALIZACAO_v0.4.2.md](docs/ATUALIZACAO_v0.4.2.md) | atualização para a v0.4.2 (Python oficial assinado) |
| [docs/RELATORIO_007.md](docs/RELATORIO_007.md) | relatório de entrega da v0.4.1 (PROMPT 007): escopo, testes, avaliação, medições, limitações |
| [docs/ATUALIZACAO_v0.4.1.md](docs/ATUALIZACAO_v0.4.1.md) | atualização da v0.4.0 para a v0.4.1 e procedimento de volta |
| [docs/HOMOLOGACAO_WINDOWS_v0.4.1.md](docs/HOMOLOGACAO_WINDOWS_v0.4.1.md) | roteiro de homologação da v0.4.1 no Windows |
| [docs/RELATORIO_v0.4.0.md](docs/RELATORIO_v0.4.0.md) | relatório de entrega da v0.4.0: escopo, testes, medições, limitações |
| [docs/ATUALIZACAO_v0.4.0.md](docs/ATUALIZACAO_v0.4.0.md) | atualização da v0.3.0 para a v0.4.0 e procedimento de volta |
| [docs/HOMOLOGACAO_WINDOWS_v0.4.0.md](docs/HOMOLOGACAO_WINDOWS_v0.4.0.md) | roteiro de homologação no Windows (13 passos) |
| [docs/PROGRESSO_v0.4.0.md](docs/PROGRESSO_v0.4.0.md) | progresso da v0.4.0 (etapas 006-A a 006-D) e como retomar |
| [docs/RELATORIO_v0.3.0.md](docs/RELATORIO_v0.3.0.md) | relatório de entrega da v0.3.0: escopo, testes, medições, limitações |
| [docs/ATUALIZACAO_v0.3.0.md](docs/ATUALIZACAO_v0.3.0.md) | atualização da v0.2.1 para a v0.3.0 e procedimento de volta |
| [docs/HOMOLOGACAO_WINDOWS_v0.3.0.md](docs/HOMOLOGACAO_WINDOWS_v0.3.0.md) | roteiro de homologação manual no Windows |
| [docs/ACEITE_v0.3.0.md](docs/ACEITE_v0.3.0.md) | checklist de aceite da v0.3.0 |
| [docs/RELATORIO_v0.2.0.md](docs/RELATORIO_v0.2.0.md) | relatório de entrega da v0.2.0: testes, critérios, limitações |
| [docs/RELATORIO_v0.2.1.md](docs/RELATORIO_v0.2.1.md) | v0.2.1: causa da falha do teste e2e no Windows e correção |
| [docs/ATUALIZACAO_v0.2.1.md](docs/ATUALIZACAO_v0.2.1.md) | atualização da v0.2.0 para a v0.2.1 |
| [docs/ATUALIZACAO_v0.2.0.md](docs/ATUALIZACAO_v0.2.0.md) | atualização da v0.1.0 e procedimento de volta |
| [docs/ESTABILIZACAO_TEC.md](docs/ESTABILIZACAO_TEC.md) | correções TEC-001 a TEC-004 |
| [docs/RELATORIO_v0.1.0.md](docs/RELATORIO_v0.1.0.md) | relatório de entrega da v0.1.0 |
| [docs/BACKUP_E_RESTAURACAO.md](docs/BACKUP_E_RESTAURACAO.md) | procedimento de backup e restauração |
| [docs/LICENCAS.md](docs/LICENCAS.md) | licenças das dependências |
| [docs/CONTRASTE.md](docs/CONTRASTE.md) | verificação de contraste das cores |
| [docs/especificacao/](docs/especificacao/) | pacote de especificações aprovado (baseline 15/12/2026) |

## Desenvolvimento

```bash
# backend
cd backend
uv sync                        # inclui dependências de teste
uv run pytest                  # testes de backend
uv run pytest -m e2e           # ponta a ponta (Chrome/Edge instalado)
uv run python -m episteme iniciar        # serviço em http://127.0.0.1:8765

# interface (Node.js 22.13 ou mais recente)
cd frontend
npm ci
npm run build                  # gera backend/episteme/static/interface
```

Para gerar o pacote de distribuição, execute `scripts/empacotar.sh`, que produz `dist/Episteme-v0.4.0.zip`.

Somente dados públicos ou sintéticos devem ser usados nesta fase. Não coloque documentos institucionais restritos, dados de participantes ou credenciais no repositório.
