# Relatório — PROMPT 007-A — Episteme v0.4.2 (compatibilidade com o Smart App Control)

Data: 29/12/2026. Correção emergencial da v0.4.1, sem funcionalidades novas. Esquema `0008` mantido (sem migração). Testado **somente no Linux**; a compatibilidade com o Controle Inteligente de Aplicativos (Smart App Control, SAC) **não está validada** e só pode ser declarada após a homologação num Windows real com a proteção ativa.

## 1. Causa

- `backend\.venv\Scripts\episteme.exe` não é código do Episteme: é o **lançador de ponto de entrada** que o `uv sync` gera na instalação a partir de `[project.scripts]` do `pyproject.toml` (um executável "trampolim" do uv com o caminho do ambiente embutido). Por isso ele **não tem assinatura** (`NotSigned`, confirmado pelo PO) e seu conteúdo **muda a cada pasta de instalação**: o da v0.4.1 é um arquivo novo, sem histórico de reputação, mesmo que o da v0.4.0 tenha rodado.
- O SAC aplica a política *VerifiedAndReputableDesktop*: executa o que é assinado por emissor confiável ou tem reputação na nuvem da Microsoft; o resto é bloqueado (evento 3077).
- Problema maior encontrado na investigação: o **Python** usado também não é assinado. O relatório da v0.1.0 registra que o Python foi "baixado pelo uv" (builds *python-build-standalone*, sem assinatura Authenticode), e o `python.exe` do ambiente é cópia dele. Há relatos públicos idênticos de bloqueio de Pythons e ambientes do uv pelo SAC desde outubro de 2026 (issue astral-sh/uv#22869; issues de outros projetos com o mesmo lançador). Corrigir só o `episteme.exe` trocaria um bloqueio por outro.
- Erro secundário: `iniciar.ps1` lia `$LASTEXITCODE` com `Set-StrictMode`; quando o processo nem inicia, a variável não existe, o script terminava com erro e a janela do atalho (minimizada) fechava sem explicação.

**Por que a v0.4.0 funcionava:** não foi possível determinar com certeza sem dados do computador. Os arquivos não são idênticos entre as versões (o lançador muda por pasta, e o Python pode ter mudado se o uv foi atualizado). Hipóteses compatíveis com os fatos: (a) o SAC estava em **modo de avaliação** e passou a **ativado** (o Windows faz essa troca sozinho), o que transforma eventos 3076 (só registro) em 3077 (bloqueio); (b) a decisão de reputação da nuvem para arquivos novos mudou. O `scripts\diagnosticar.cmd` (somente leitura) foi criado para responder isso com evidência: mostra o estado do SAC, o Python de origem e as assinaturas e hashes dos executáveis de cada pasta (0.4.0, 0.4.1, 0.4.2) e os eventos 3076/3077/3033 dos últimos 60 dias.

## 2. Solução (sem custo, sem contornar a proteção)

1. **Nenhum executável gerado na instalação é usado.** Todos os scripts executam `python -m episteme …` pelo `python.exe` do ambiente; `[project.scripts]` foi removido, de modo que o `episteme.exe` nem é mais gerado. `testar` usa `python -m pytest` (não o `pytest.exe` gerado).
2. **Python oficial assinado.** `instalar.cmd` procura o Python 3.14 do python.org (`py -3.14`, pastas padrão do instalador e do Python install manager, `uv python find --python-preference only-system`), confere a assinatura com `Get-AuthenticodeSignature` e cria o ambiente com ele (`uv sync --python <caminho>`, `UV_PYTHON_DOWNLOADS=never`). O `python.exe` do ambiente criado pelo uv a partir desse Python é a cópia do lançador assinado da distribuição oficial. Se não houver Python assinado, a instalação **para** com a instrução `winget install --id Python.Python.3.14 -e --source winget`; só com o SAC comprovadamente desativado aceita um Python sem assinatura (com aviso).
3. **Instalação só é declarada concluída** se o `python.exe` do ambiente tiver assinatura válida, executar e o Episteme responder ao diagnóstico. Antes do primeiro início, faz backup automático dos dados existentes.
4. **Scripts revistos** (iniciar, instalar, atualizar, encerrar, testar, ativar-semantica): função única `Executar` que devolve código e falha mesmo quando o processo não inicia (nunca lê `$LASTEXITCODE` indefinido); mensagem específica para bloqueio por política, orientando a solução sem desativar proteções; `iniciar` mostra também uma caixa de mensagem (a janela do atalho é minimizada) e aguarda; erros vão para `registro-scripts.txt` com a pasta pessoal e o nome do usuário ocultados. `atualizar` usa o Python assinado da versão instalada e o da nova, mantendo verificação de manifesto e SHA-256, backup e restauração em caso de falha.

Nada mudou no código do aplicativo além da versão (0.4.2): busca, desempenho, dados e correções da 007 estão preservados.

## 3. Testes executados (Linux)

| Conjunto | Resultado |
|---|---|
| Backend completo (com extra semântico), inclusive os 9 novos testes dos scripts (`tests/test_scripts_windows.py`, PowerShell 7 no Linux) | 349 aprovados |
| Navegador | 10 aprovados de 10 |
| Falhas de inicialização simuladas: ambiente ausente; arquivo que o sistema recusa executar (mesma exceção "failed to run" do bloqueio); processo com código 3; encerrar com falha; instalar sem Python 3.14 | Todas tratadas: código de saída correto, mensagem, sem erro de variável indefinida, registro gravado sem dados pessoais; instalação não declarada concluída |
| Sintaxe de todos os `.ps1` (parser do PowerShell) | Sem erros |
| `diagnosticar.ps1` executado (no Linux, as leituras exclusivas do Windows informam "indisponível") | Sem erros |
| Pacote extraído | 670 arquivos, sem modelos e sem `episteme.exe`; extraído, dependências instaladas e 349 testes aprovados; aceito pelo verificador de atualização da v0.4.1 (versão 0.4.2, revisão 0008, SHA-256 conferido) |

**Não testado (exige Windows real):** assinatura do `python.exe` do ambiente criado a partir do Python oficial; execução sob o SAC ativado; bibliotecas nativas das dependências (`.pyd`/`.dll`: pydantic-core, pypdfium2, onnxruntime etc.) sob o SAC; recriação pelo uv de um ambiente antigo com outro interpretador (feita aqui com o mesmo interpretador); `Get-WinEvent` e leitura do estado do SAC; caixa de mensagem do `iniciar`.

## 4. Alternativas de assinatura (para decisão do PO, se a homologação mostrar que são necessárias)

| Alternativa | Custo | Disponível para pessoa física no Brasil | Observação |
|---|---|---|---|
| **Python oficial assinado + sem executáveis próprios (adotada)** | Zero | Sim | Não há executável do Episteme a assinar; depende da reputação/assinatura do Python e das bibliotecas de terceiros |
| Certificado de assinatura de código OV (DigiCert, Sectigo etc.) | ~US$ 150–300/ano; chave obrigatoriamente em token/HSM | Sim, com validação de identidade | Só assina arquivos nossos; não é legítimo reassinar binários de terceiros |
| Azure Artifact Signing (antigo Trusted Signing) | ~US$ 9,99/mês | **Não**: pessoa física só EUA e Canadá | — |
| Microsoft Store (MSIX) | Gratuito | Sim | A Microsoft assina o pacote, mas exige reempacotar como aplicativo MSIX (mudança arquitetural fora do escopo) |
| SignPath Foundation | Gratuito | — | Só projetos de código aberto; o repositório é privado |
| Certificado autoassinado | Gratuito | — | Não é aceito pelo SAC fora de ambientes corporativos; instalá-lo como confiável seria contornar a proteção — descartado |

Nenhum serviço foi contratado. Fonte dos custos e da elegibilidade: página da Microsoft "Code signing options for Windows app developers" (consultada em 29/12/2026).

## 5. Pendências

- Homologação no Windows 11 com o SAC **ativado**: instalar o Python oficial, `instalar.cmd`, abrir pelo atalho, `testar.cmd`, `diagnosticar.cmd` (`ATUALIZACAO_v0.4.2.md`).
- Se alguma biblioteca nativa for bloqueada, o diagnóstico indicará o arquivo e a decisão da seção 4 passa a ser necessária.
- Responder com evidência por que a v0.4.0 funcionava (diagnóstico do computador do PO).

## 6. Arquivos

Alterados: `scripts/comum.ps1`, `iniciar.ps1`, `instalar.ps1`, `atualizar.ps1`, `encerrar.ps1`, `testar.ps1`, `ativar-semantica.ps1`, `backend/pyproject.toml` (sem `[project.scripts]`, versão), `episteme/__init__.py`, `frontend/package.json`, `uv.lock`, `README.md`, `docs/BACKUP_E_RESTAURACAO.md`, `.gitignore`, CHANGELOG, DECISIONS, BACKLOG. Novos: `scripts/diagnosticar.ps1` e `.cmd`, `backend/tests/test_scripts_windows.py`, `docs/ATUALIZACAO_v0.4.2.md`, este relatório.
