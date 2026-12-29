# Backup e restauração — Episteme v0.1.0

## O que o backup contém

Cada backup é um único arquivo `episteme-backup-AAAAMMDD-HHMMSS.zip` (horário em UTC), com:

| Item no ZIP | Conteúdo |
|---|---|
| `banco/episteme.db` | cópia consistente do banco, feita pela API de backup do SQLite (pode ser feita com o Episteme aberto) |
| `originais/xx/<sha256>.pdf` | todos os PDFs registrados na biblioteca |
| `manifesto.json` | versão do Episteme, revisão do esquema do banco, data, contagens (projetos, notas, documentos…) e o SHA-256 e o tamanho de cada arquivo |

Antes de gravar, o Episteme confere o SHA-256 de cada original. Se algum original tiver sido alterado ou removido do disco, o backup é **cancelado** com uma mensagem clara, para que o problema não passe despercebido. O ZIP é gravado como `.parcial` e só é renomeado depois que a verificação termina.

O que **não** entra no backup: a configuração (`configuracao.json`), os logs e os arquivos temporários. Os índices de busca, previstos a partir do Incremento B, também ficam de fora porque podem ser reconstruídos.

## Criar um backup

- **Pela interface:** vá em **Configurações**, depois **Backup e restauração** e clique em **Criar backup agora**.
- **Pela linha de comando**, com o Episteme aberto ou fechado:
  ```powershell
  backend\.venv\Scripts\python.exe -m episteme backup
  ```

O arquivo fica em `%LOCALAPPDATA%\Episteme\dados\backups\`. O botão **Abrir pasta de backups** abre essa pasta no Explorador.

**Recomendação:** copie os backups regularmente para fora do computador, por exemplo para um disco externo. Um backup que fica no mesmo disco não protege contra a perda do disco.

O Episteme também cria um backup **automático** antes de atualizar a estrutura do banco (migração) em uma versão futura.

## Restaurar

A restauração **nunca sobrescreve** os dados atuais. Ela sempre acontece em uma pasta nova.

### Pela interface

1. Em **Configurações**, vá a **Backup e restauração**. Na lista de backups, clique em **Restaurar em pasta nova**.
2. O Episteme extrai o backup em `%LOCALAPPDATA%\Episteme\restauracoes\restauracao-AAAAMMDD-HHMMSS\` e verifica:
   - o SHA-256 de cada arquivo em relação ao manifesto;
   - se o ZIP traz algum caminho não permitido (proteção contra arquivos maliciosos);
   - a integridade do banco (`PRAGMA integrity_check` e as chaves estrangeiras);
   - se cada original referenciado no banco está presente e íntegro;
   - se as contagens restauradas conferem com as do manifesto.
3. Um relatório mostra o resultado. Se qualquer verificação falhar, a pasta parcial é apagada e nada muda.
4. Para **passar a usar** a pasta restaurada, clique em **Usar esta pasta na próxima inicialização**, encerre o Episteme e abra-o de novo. A pasta anterior continua intacta no disco.

Para restaurar um backup guardado em outro lugar (como um disco externo), copie o `.zip` para a pasta de backups e recarregue a página de Configurações.

### Pela linha de comando

```powershell
backend\.venv\Scripts\python.exe -m episteme restaurar D:\Backups\episteme-backup-20261216-120000.zip C:\Users\<você>\AppData\Local\Episteme\restauracoes\teste
```

O comando imprime o relatório de verificação. Para usar a pasta restaurada, ajuste `pasta_dados` em `%LOCALAPPDATA%\Episteme\configuracao.json` (com o Episteme fechado) ou use a tela de Configurações.

## Testes automatizados que cobrem este procedimento

`backend/tests/test_backup.py`:

- backup e restauração preservam projetos, notas, documentos, metadados, vínculos e os bytes dos originais;
- a restauração recusa uma pasta de destino que não esteja vazia;
- um original adulterado dentro do ZIP é detectado e a restauração é desfeita;
- um ZIP com caminho malicioso (`../`) é recusado;
- um arquivo que não é ZIP é recusado;
- o backup é cancelado se um original foi alterado no disco;
- a ativação só aceita pastas criadas por restauração.

O teste de ponta a ponta (`tests/e2e/test_fluxo_navegador.py`) cria e restaura um backup pela interface.

## Limitações conhecidas

- Os backups não são criptografados. Isso é coerente com a decisão de adiar a criptografia até haver dados sensíveis (DECISIONS.md, D16).
- Não há backup agendado nem rotação automática nesta versão.
- O limite de restauração é de 4 GB de conteúdo descompactado.
