# Atualização da v0.2.1 para a v0.3.0 (Windows)

A v0.3.0 **altera o banco de dados** (revisão `0003` → `0004`): cria as tabelas de fichamentos, matrizes, conceitos, argumentos, OCR e tarefas, e reconstrói o índice de busca para incluir as formas alternativas de hifenização. Na primeira abertura, **antes** de migrar, o Episteme cria sozinho um **backup completo** em `%LOCALAPPDATA%\Episteme\dados\backups\`. Nenhum texto é reextraído e os PDFs originais não são tocados. As formas alternativas de hifenização são completadas em segundo plano quando a fila de indexação estiver ociosa; a busca funciona normalmente enquanto isso.

A atualização vale **somente a partir da v0.2.1**. Quem estiver em versão anterior deve instalar a v0.2.1 primeiro.

O caminho recomendado é o **manual** (seção A), porque o atualizador por ZIP (`atualizar.cmd`) ainda não foi validado no Windows. A seção B descreve o atualizador para quem quiser testá-lo.

## A. Caminho manual (recomendado)

1. **Encerre o Episteme** (botão **Encerrar** na interface ou `scripts\encerrar.cmd`).
2. **Faça um backup você mesmo (recomendado)**, além do automático: na v0.2.1, **Configurações → Backup e restauração → Criar backup agora**, antes de encerrar. Ou, com o Episteme encerrado, na pasta da v0.2.1:
   `.\backend\.venv\Scripts\episteme.exe backup`
3. **Confira o pacote.** No PowerShell, na pasta onde está o ZIP:
   `Get-FileHash .\Episteme-v0.3.0.zip -Algorithm SHA256`
   O valor deve ser igual ao do arquivo `Episteme-v0.3.0.zip.sha256` entregue junto.
4. **Desbloqueie o ZIP.** Botão direito em `Episteme-v0.3.0.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
5. **Extraia em uma pasta nova**, por exemplo `C:\Users\<você>\Downloads\Episteme-v0.3.0\`. **Não** extraia por cima da v0.2.1 e não apague a pasta da v0.2.1 (ela é o caminho de volta).
6. **Execute `scripts\instalar.cmd`** da pasta nova. O atalho **Episteme** passa a apontar para a v0.3.0.
7. **Abra pelo atalho.** A primeira abertura mostra "Atualizando o banco de dados; criando backup de segurança antes…" e demora alguns segundos a mais (o índice de busca é reconstruído).
8. **Confira** em **Configurações → Sobre esta versão**: `Episteme 0.3.0`, revisão `0004`. Na biblioteca, confira que os 23 documentos, coleções, etiquetas, destaques, anotações e paginações editoriais continuam lá.
9. **Execute `scripts\testar.cmd`** da pasta nova e envie o `relatorio-testes-windows.txt`. Esperado: **220 testes de backend** (sem o Tesseract instalado: 218 aprovados e 2 pulados, os de OCR real, o que é esperado; com o Tesseract e os idiomas por/eng: 220 aprovados) e **5 de ponta a ponta** aprovados.
10. Siga o roteiro de homologação [HOMOLOGACAO_WINDOWS_v0.3.0.md](HOMOLOGACAO_WINDOWS_v0.3.0.md).

## B. Atualizador por ZIP (`atualizar.cmd`), não validado no Windows

Com a v0.2.1 instalada:

1. Execute `scripts\atualizar.cmd` **da pasta da v0.2.1** (ou arraste o ZIP sobre ele) e escolha `Episteme-v0.3.0.zip`.
2. O script confere o pacote, mostra o SHA-256 para comparação, faz backup, instala em `%LOCALAPPDATA%\Episteme\programa\Episteme-v0.3.0`, migra, confere que a versão nova responde e só então troca o atalho. Em falha, restaura os dados do backup e mantém o atalho na v0.2.1.

Esse fluxo foi testado no Linux em suas etapas Python e na sintaxe do PowerShell, mas **nunca foi executado no Windows**. Se algo falhar, use a seção A.

## OCR (opcional)

O Episteme **não** baixa o Tesseract nem idiomas. Se você decidir usar OCR:

1. Instale o Tesseract para Windows a partir de uma fonte confiável escolhida por você, marcando os idiomas **Portuguese** e **English** durante a instalação.
2. Se ele não ficar em `C:\Program Files\Tesseract-OCR\`, informe o caminho do `tesseract.exe` na aba **Detalhes técnicos** de um documento (seção "OCR local").
3. O OCR só roda quando você pede, documento por documento. Sem o Tesseract, todo o resto funciona normalmente.

## Voltar para a v0.2.1

A v0.2.1 não abre um banco na revisão `0004`. Para voltar:

1. Encerre o Episteme.
2. Renomeie `%LOCALAPPDATA%\Episteme\dados` para `dados-v0.3.0` (não apague).
3. Na pasta da v0.2.1, no PowerShell:
   `.\backend\.venv\Scripts\episteme.exe restaurar "$env:LOCALAPPDATA\Episteme\dados-v0.3.0\backups\episteme-backup-AAAAMMDD-HHMMSS.zip" "$env:LOCALAPPDATA\Episteme\dados"`
   usando o backup criado na primeira abertura da v0.3.0 (o primeiro daquele horário; ele tem a revisão `0003`).
4. Execute `scripts\instalar.cmd` da pasta da v0.2.1 para o atalho voltar a apontar para ela.

Fichamentos, matrizes, conceitos, argumentos, OCR e demais alterações feitas na v0.3.0 depois da migração **não** existem nesse backup (a v0.2.1 não tem onde guardá-los); eles continuam na pasta `dados-v0.3.0`.

Esse caminho (ida e volta) foi testado no Linux com o **código real da v0.2.1** (commit `1d26e88`): dados criados pela v0.2.1, abertos pela v0.3.0 (backup automático com revisão `0003`, migração para `0004`, metadados, coleção, etiqueta, projeto, destaque, anotação, paginação editorial e busca preservados), backup restaurado pela v0.2.1 com contagens conferidas e integridade `ok`. **Não foi testado no Windows.**
