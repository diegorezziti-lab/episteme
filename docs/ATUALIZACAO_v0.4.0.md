# Atualização da v0.3.0 para a v0.4.0 (Windows)

A v0.4.0 **altera o banco de dados**: revisão `0004` → `0005` → `0006` → `0007` → `0008`, aplicadas em sequência na primeira abertura. Elas acrescentam os campos de integridade das citações (006-A), as tabelas da Investigação (006-B), a lista completa de resultados e os parâmetros dos mecanismos de busca (006-C) e as impressões por página e o formato da citação (006-D). **Antes** de migrar, o Episteme cria sozinho um **backup completo** em `%LOCALAPPDATA%\Episteme\dados\backups\`. Nenhum texto é reextraído, nenhum PDF é reimportado e os originais não são tocados. A biblioteca **não** precisa ser apagada.

A atualização vale **a partir da v0.3.0**. Quem estiver em versão anterior deve instalar a v0.3.0 primeiro.

A busca semântica é **opcional** e **não** é instalada pela atualização: sem ela, tudo funciona com a busca lexical. Ative-a só depois de conferir os dados (passo 8 do roteiro de homologação).

## A. Caminho manual (recomendado)

1. **Faça um backup você mesmo**, além do automático: na v0.3.0, **Configurações → Backup e restauração → Criar backup agora**. Anote o nome do arquivo.
2. **Encerre o Episteme** (botão **Encerrar** ou `scripts\encerrar.cmd`).
3. **Confira o pacote.** No PowerShell, na pasta onde está o ZIP:
   `Get-FileHash .\Episteme-v0.4.0.zip -Algorithm SHA256`
   O valor deve ser igual ao do arquivo `Episteme-v0.4.0.zip.sha256` entregue junto.
4. **Desbloqueie o ZIP.** Botão direito em `Episteme-v0.4.0.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
5. **Extraia em uma pasta nova**, por exemplo `C:\Users\<você>\Downloads\Episteme-v0.4.0\`. **Não** extraia por cima da v0.3.0 e não apague a pasta da v0.3.0 (ela é o caminho de volta).
6. **Execute `scripts\instalar.cmd`** da pasta nova. O atalho **Episteme** passa a apontar para a v0.4.0. Nenhuma dependência de IA é instalada.
7. **Abra pelo atalho.** A primeira abertura mostra "Atualizando o banco de dados; criando backup de segurança antes…" e demora alguns segundos a mais (as impressões das páginas são calculadas uma vez; com 5.500 páginas, poucos segundos).
8. **Confira** em **Configurações → Sobre esta versão**: `Episteme 0.4.0`, revisão `0008`. Confira a biblioteca (os 25 documentos), projetos, coleções, etiquetas, destaques, anotações, fichamentos, matrizes, conceitos, argumentos e os backups anteriores.
9. **Execute `scripts\testar.cmd`** da pasta nova e envie o `relatorio-testes-windows.txt`. Esperado: **319 testes de backend**, dos quais alguns aparecem como **pulados** e isso é correto: os que exigem o extra `semantica` (numpy), enquanto você não ativar a busca semântica, e os de OCR real, sem o Tesseract. Os demais devem ser aprovados. Mais **9 de ponta a ponta** (no da 006-D, a parte semântica só roda com o modelo instalado; sem ele, o teste confere a mensagem de indisponibilidade).
10. Siga o roteiro [HOMOLOGACAO_WINDOWS_v0.4.0.md](HOMOLOGACAO_WINDOWS_v0.4.0.md).

## B. Atualizador por ZIP (`atualizar.cmd`)

Com a v0.3.0 instalada:

1. Execute `scripts\atualizar.cmd` **da pasta da v0.3.0** (ou arraste o ZIP sobre ele) e escolha `Episteme-v0.4.0.zip`.
2. O script confere o pacote, mostra o SHA-256, faz backup com a versão instalada, extrai em `%LOCALAPPDATA%\Episteme\programa\Episteme-v0.4.0`, instala as dependências, inicia a versão nova para migrar e conferir, e só então troca o atalho. Em falha, restaura os dados do backup e mantém o atalho na v0.3.0.

As etapas em Python desse fluxo (backup pela versão antiga, migração com backup automático, conferência) foram testadas no Linux com o código real da v0.3.0; a execução do `atualizar.cmd` no Windows **não** foi feita pela engenharia. Se algo falhar, use a seção A.

## Busca semântica (opcional, depois da atualização)

1. Com o Episteme encerrado, execute `scripts\ativar-semantica.cmd` da pasta da v0.4.0. Ele instala as dependências opcionais (cerca de 60 MB) e, só depois de você digitar `SIM`, baixa **um** modelo (variante int8, 135 MB) com SHA-256 conferido. Nada é baixado sem a sua confirmação, e o pacote não contém modelos.
2. Ao usar a semântica pela primeira vez, o modelo é conferido com vetores de referência (**autoverificação**). Se a variante int8 não for fiel neste processador (ela foi publicada para processadores com AVX-512; o Ryzen 5800H tem AVX2), a semântica é recusada com a mensagem e a recomendação: `scripts\ativar-semantica.cmd -Modelo multilingual-e5-small` (precisão completa, 487 MB). Os dois modelos nunca são baixados juntos.
3. Depois de uma atualização futura, o modelo continua em `%LOCALAPPDATA%\Episteme\modelos` e não precisa ser baixado de novo; o `instalar.cmd` mantém as dependências opcionais quando há modelo instalado.

## Voltar para a v0.3.0

A v0.3.0 não abre um banco na revisão `0008`. Para voltar:

1. Encerre o Episteme.
2. Renomeie `%LOCALAPPDATA%\Episteme\dados` para `dados-v0.4.0` (não apague).
3. Na pasta da v0.3.0, no PowerShell:
   `.\backend\.venv\Scripts\episteme.exe restaurar "$env:LOCALAPPDATA\Episteme\dados-v0.4.0\backups\episteme-backup-AAAAMMDD-HHMMSS.zip" "$env:LOCALAPPDATA\Episteme\dados"`
   usando o backup que você criou no passo 1 ou o automático da primeira abertura da v0.4.0 (o primeiro daquele horário; ele tem a revisão `0004`).
4. Execute `scripts\instalar.cmd` da pasta da v0.3.0 para o atalho voltar a apontar para ela.

O que foi feito na v0.4.0 depois da migração (investigações, execuções, conferências novas etc.) **não** existe nesse backup; continua na pasta `dados-v0.4.0`. O índice semântico e o modelo nunca entram no backup: são reconstruíveis.

## O que foi testado (Linux, sem Windows)

Teste cruzado com o **código real da v0.3.0** (commit `6d71098`, `tests/carga/cruzado_v030_v040.py`):

1. A v0.3.0 criou dados em revisão `0004`: 2 PDFs, metadados aprovados, projeto, coleção com subcoleção, etiqueta, destaque com anotação, fichamento com citações (uma conferida), matriz vinda do fichamento com célula editada duas vezes, conceito com definição documental e autoral, argumento com evidência, e um backup.
2. Backup com o executável da v0.3.0 (como no `atualizar.cmd`), depois o código atual abriu os dados: backup automático antes da migração, revisão `0008`, **nenhuma diferença** em documentos (SHA-256, títulos, projetos, coleções, etiquetas), destaques, anotações, fichamento (trechos, páginas, conferência), matriz (colunas, valores, naturezas, fontes), conceito, argumento, versões da célula e busca; PDFs originais idênticos; os 3 backups (inclusive o da v0.3.0) presentes; investigação lexical funcionando sobre os dados antigos.
3. O backup **feito pela v0.3.0** foi restaurado pelo código atual numa pasta isolada, sem índice semântico: migração até `0008` e **nenhuma diferença**; semântica indisponível com o motivo; busca lexical e booleana funcionando.
