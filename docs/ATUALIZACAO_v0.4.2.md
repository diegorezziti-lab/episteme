# Atualização para a v0.4.2 (Windows) — compatibilidade com o Controle Inteligente de Aplicativos

A v0.4.2 corrige o bloqueio do Episteme pelo **Controle Inteligente de Aplicativos** (Smart App Control) do Windows 11. As funcionalidades são as mesmas da v0.4.1. **O banco não muda** (revisão `0008`): biblioteca, PDFs, projetos, fichamentos, matrizes, investigações, históricos, configurações, o modelo semântico instalado e os índices são usados como estão. Nada é reimportado, reconstruído nem reindexado.

**Nenhuma proteção do Windows deve ser desativada.** O que muda é o Python: a v0.4.2 usa o **Python oficial do python.org**, assinado digitalmente pela Python Software Foundation, em vez do Python que o uv baixava (sem assinatura). Causa e alternativas: `RELATORIO_007A.md`.

## Por que não usar `scripts\atualizar.cmd` desta vez

O atualizador é executado pela versão **instalada** (0.4.1), e é justamente o programa dela que o Windows está bloqueando. Por isso esta atualização é feita pelo caminho manual. A partir da 0.4.2, o atualizador também usa o Python assinado.

## Passo a passo

1. **Instale o Python 3.14 oficial** (gratuito). Num PowerShell comum:
   `winget install --id Python.Python.3.14 -e --source winget`
   Alternativa: o instalador "Windows installer (64-bit)" de https://www.python.org/downloads/windows/. Feche e abra o PowerShell depois.
2. **(Recomendado) Copie a pasta de dados** `%LOCALAPPDATA%\Episteme\dados` para um pendrive ou outra pasta. A v0.4.1 não abre, então o backup pelo programa não está disponível; o passo 6 faz um backup automático antes do primeiro início, mas uma cópia independente é a proteção mais segura.
3. **Confira o pacote**: `Get-FileHash .\Episteme-v0.4.2.zip -Algorithm SHA256` deve ser igual ao conteúdo de `Episteme-v0.4.2.zip.sha256`.
4. **Desbloqueie o ZIP**: botão direito → Propriedades → marque **Desbloquear** → OK.
5. **Extraia numa pasta nova** (ex.: `...\Downloads\Episteme-v0.4.2\`). Não extraia por cima da v0.4.1 e não apague a pasta dela ainda.
6. **Execute `scripts\instalar.cmd`** da pasta nova. Ele:
   - mostra o estado do Controle Inteligente de Aplicativos e procura o Python 3.14 oficial, conferindo a assinatura digital (para com instruções se não encontrar; **nunca** baixa um Python sem assinatura);
   - cria o ambiente com esse Python e as bibliotecas fixadas (inclusive as da busca semântica, se o modelo estiver instalado);
   - confere que o `python.exe` do ambiente está assinado e executa; se não, **não** declara a instalação concluída;
   - faz um **backup automático** dos dados existentes;
   - recria o atalho **Episteme** na área de trabalho.
7. **Abra pelo atalho.** Em Configurações → Sobre esta versão: `0.4.2`, revisão `0008`. Em Desempenho e busca semântica, o modelo e os trechos indexados continuam lá.
8. **Execute `scripts\testar.cmd`** e envie o `relatorio-testes-windows.txt` (agora inclui o estado da proteção e a assinatura do Python). Esperado: 349 testes de backend coletados (aprovados + pulados; pulados os de OCR real sem o Tesseract e 6 testes de scripts que só rodam fora do Windows) e 10 de navegador.
9. **Execute `scripts\diagnosticar.cmd`** e envie o `diagnostico-windows.txt`. Ele é somente leitura e compara as pastas da v0.4.0, v0.4.1 e v0.4.2 (Python de origem, assinaturas, eventos 3076/3077 do Windows). É o que permite responder com evidência por que a v0.4.0 funcionava. Se a leitura dos eventos pedir permissão, rode-o uma vez num PowerShell aberto como administrador (só leitura).

## Se ainda houver bloqueio

- A janela não fecha mais sem explicação: a mensagem diz qual arquivo foi bloqueado. Erros ficam em `registro-scripts.txt` na pasta do programa (sem nome de usuário).
- Envie `diagnostico-windows.txt`. O bloqueio de alguma biblioteca nativa (arquivos `.pyd`/`.dll` das dependências) **não** pôde ser testado sem o Windows com a proteção ativa; se ocorrer, o diagnóstico mostra o arquivo, e a decisão sobre assinatura (relatório, seção 4) passa a ser necessária.

## Voltar

A v0.4.1 continua na pasta antiga, mas está bloqueada pela proteção neste computador. Os dados não mudaram de formato; qualquer versão 0.4.x abre os mesmos dados.

## Remover o Python baixado pelo uv (opcional, depois de tudo funcionando)

O Python sem assinatura baixado pelo uv deixa de ser usado. Pode ficar onde está ou ser removido com `uv python uninstall 3.14` (não afeta o Python oficial nem os dados).
