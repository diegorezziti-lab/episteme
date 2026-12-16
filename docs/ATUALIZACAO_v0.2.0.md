# Atualização da v0.1.0 para a v0.2.0 (Windows)

Os dados do Episteme ficam em `%LOCALAPPDATA%\Episteme\dados\`, fora da pasta do programa. Por isso a atualização é feita instalando a versão nova em **outra pasta**, sem mexer nos dados. A primeira inicialização da v0.2.0 faz sozinha um backup e atualiza o banco.

## Antes de começar

- Deixe a v0.1.0 instalada onde está (por exemplo, `C:\Users\<você>\Downloads\Episteme-v0.1.0\`). Ela serve de volta caso algo dê errado.
- Opcional, mas recomendado: na v0.1.0, abra **Configurações → Backup e restauração** e clique em **Criar backup agora**.

## Passo a passo

1. **Encerre o Episteme** (botão **Encerrar** na interface ou `scripts\encerrar.cmd` da v0.1.0).
2. **Desbloqueie o ZIP novo.** Clique com o botão direito em `Episteme-v0.2.0.zip`, abra **Propriedades**, marque **Desbloquear** e clique em **OK**.
3. **Extraia em uma pasta nova**, por exemplo `C:\Users\<você>\Downloads\Episteme-v0.2.0\`. Não extraia por cima da v0.1.0.
4. **Execute `scripts\instalar.cmd`** da pasta nova. O atalho **Episteme** da área de trabalho passa a apontar para a v0.2.0.
5. **Abra o Episteme pelo atalho.** Na janela do serviço aparece:
   `Atualizando o banco de dados; criando backup de segurança antes…`
   Nessa primeira abertura, o Episteme:
   - grava um backup completo (banco + originais) em `dados\backups\episteme-backup-AAAAMMDD-HHMMSS.zip`;
   - atualiza o banco da revisão `0001` para a `0002`, sem alterar projetos, notas, metadados, histórico de versões, vínculos, originais nem hashes;
   - coloca todos os PDFs já importados na fila de indexação. O texto é extraído em segundo plano, página por página. O rodapé mostra o progresso, e a busca avisa quais documentos ainda não estão pesquisáveis.
6. **Confira:**
   - **Configurações → Sobre esta versão** mostra `Episteme 0.2.0` e revisão `0002`;
   - **Configurações → Manutenção → Verificar originais** termina sem problemas;
   - seus projetos, notas e metadados aparecem como antes.
7. **Opcional:** execute `scripts\testar.cmd` da pasta nova e envie o `relatorio-testes-windows.txt`.

A pasta da v0.1.0 pode ser apagada depois que você estiver satisfeito com a v0.2.0. Os dados não ficam nela.

## Se algo der errado (voltar para a v0.1.0)

A v0.1.0 não abre um banco já atualizado para a revisão `0002`. Para voltar, restaure o backup automático criado no passo 5. Nada é apagado neste procedimento.

1. Encerre o Episteme.
2. No Explorador de Arquivos, abra `%LOCALAPPDATA%\Episteme\` e **renomeie** a pasta `dados` para `dados-v0.2.0` (ela fica guardada).
3. Abra o PowerShell na pasta `backend` da **v0.1.0** e execute, trocando o nome do backup pelo que está em `dados-v0.2.0\backups\`. Use o backup criado no horário da atualização:
   ```powershell
   .\.venv\Scripts\episteme.exe restaurar "$env:LOCALAPPDATA\Episteme\dados-v0.2.0\backups\episteme-backup-AAAAMMDD-HHMMSS.zip" "$env:LOCALAPPDATA\Episteme\dados"
   ```
   O comando confere o SHA-256 de cada arquivo e a integridade do banco antes de concluir.
4. Abra a v0.1.0 com `scripts\iniciar.cmd` da pasta da v0.1.0. Para o atalho voltar a apontar para ela, execute `scripts\instalar.cmd` da v0.1.0.
5. Avise a engenharia com o arquivo `dados-v0.2.0\logs\episteme.log`. O log não contém o conteúdo dos documentos.

## O que muda nos dados

| Item | v0.1.0 | v0.2.0 |
|---|---|---|
| Originais (`originais\`) | somente leitura, nome = SHA-256 | **inalterados** |
| Projetos, notas, metadados, histórico, vínculos | revisão 0001 | **preservados**; tabelas novas adicionadas |
| Texto dos PDFs | não existia | extraído por página para `episteme.db` (índice FTS5); pode ser apagado e refeito (“Reindexar texto”) sem tocar no PDF |
| Backup | banco + originais | igual; o manifesto passa a contar também páginas indexadas, sugestões, coleções, etiquetas, destaques e anotações |

Testes automatizados correspondentes: `backend/tests/test_migracao.py`. Além deles, a engenharia executou uma verificação cruzada com o código real da v0.1.0, que criou os dados e o backup, seguida da atualização pela v0.2.0 (ver o relatório da versão).
