# Atualização da v0.2.0 para a v0.2.1 (Windows)

A v0.2.1 **altera o banco de dados** (revisão `0002` → `0003`). Na primeira abertura, antes de migrar, o Episteme cria sozinho um **backup completo** em `%LOCALAPPDATA%\Episteme\dados\backups\`. Depois disso, o texto de todos os documentos é reprocessado em segundo plano com a normalização nova (hifenização, caracteres invisíveis, ligaduras). Durante o reprocessamento o texto antigo continua pesquisável; os PDFs originais não são tocados.

Quem ainda está na v0.1.0 segue estes mesmos passos: o Episteme aplica as migrações `0002` e `0003` em sequência, com backup antes.

## Passo a passo (somente desta vez)

A v0.2.0 não tem o atualizador por ZIP; por isso esta atualização é feita como a anterior. A partir da v0.2.1, as próximas versões poderão ser instaladas com `atualizar.cmd` (seção seguinte).

1. **Encerre o Episteme** (botão **Encerrar** na interface ou `scripts\encerrar.cmd`).
2. **Confira o pacote (opcional, recomendado).** No PowerShell: `Get-FileHash .\Episteme-v0.2.1.zip -Algorithm SHA256`. O valor deve ser igual ao do arquivo `Episteme-v0.2.1.zip.sha256` entregue junto.
3. **Desbloqueie o ZIP.** Botão direito em `Episteme-v0.2.1.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
4. **Extraia em uma pasta nova**, por exemplo `C:\Users\<você>\Downloads\Episteme-v0.2.1\`. Não extraia por cima da v0.2.0.
5. **Execute `scripts\instalar.cmd`** da pasta nova. O atalho **Episteme** passa a apontar para a v0.2.1.
6. **Abra pelo atalho.** A primeira abertura mostra "Atualizando o banco de dados; criando backup de segurança antes…" e demora alguns segundos a mais.
7. **Confira** em **Configurações → Sobre esta versão**: `Episteme 0.2.1`, revisão `0003`. Na biblioteca, os documentos podem aparecer por alguns instantes como "Indexando x/y" (reprocessamento); a busca funciona durante esse tempo.
8. **Execute `scripts\testar.cmd`** da pasta nova e envie o `relatorio-testes-windows.txt`. Esperado: 188 testes de backend e 4 de ponta a ponta aprovados.

## Atualizações futuras (a partir da v0.2.1): `atualizar.cmd`

Com a v0.2.1 instalada, uma versão nova entregue como ZIP é instalada assim:

1. Execute `scripts\atualizar.cmd` **da pasta da versão instalada** (ou arraste o ZIP sobre ele).
2. Escolha o ZIP. O script confere produto, versão (só aceita versão mais nova), estrutura, caminhos seguros e o SHA-256 de cada arquivo contra o manifesto do pacote, e mostra o SHA-256 do pacote para você comparar com o da entrega.
3. Depois da sua confirmação: encerra o Episteme, faz backup completo, instala a versão nova em `%LOCALAPPDATA%\Episteme\programa\Episteme-vX.Y.Z`, instala as dependências fixadas, abre a versão nova em segundo plano para migrar e conferir que ela responde, e só então aponta o atalho para ela.
4. Se a conferência falhar, os dados são restaurados do backup feito no passo 3 e o atalho continua na versão anterior.
5. Ao final, pergunta se deseja remover pastas de versões antigas dentro de `programa` (os dados nunca são removidos).

Não há atualização automática pela internet. O pacote não tem assinatura criptográfica (ver DECISIONS E31): a garantia de origem é a comparação do SHA-256 com o valor entregue.

## Voltar para a v0.2.0

A v0.2.0 não abre um banco na revisão `0003`. Para voltar:

1. Encerre o Episteme.
2. Renomeie `%LOCALAPPDATA%\Episteme\dados` para `dados-v0.2.1` (não apague).
3. Na pasta da v0.2.0, execute no PowerShell:
   `.\.venv\Scripts\episteme.exe restaurar "%LOCALAPPDATA%\Episteme\dados-v0.2.1\backups\episteme-backup-AAAAMMDD-HHMMSS.zip" "%LOCALAPPDATA%\Episteme\dados"`
   usando o backup criado na primeira abertura da v0.2.1 (o mais antigo daquele dia).
4. Execute `scripts\instalar.cmd` da pasta da v0.2.0 para o atalho voltar a apontar para ela.

Alterações feitas na v0.2.1 depois da migração (paginação editorial, coleções novas etc.) não existem nesse backup. Esse caminho de volta foi testado no Linux com o código real da v0.2.0 (ver `docs/RELATORIO_v0.2.1.md`); não foi testado no Windows.
