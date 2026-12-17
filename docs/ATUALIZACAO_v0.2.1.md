# Atualização da v0.2.0 para a v0.2.1 (Windows)

A v0.2.1 não altera o banco de dados (continua na revisão `0002`). Os dados em `%LOCALAPPDATA%\Episteme\dados\` não são tocados pela atualização. Nenhum backup automático é gerado, porque não há migração; se quiser, crie um em **Configurações → Backup e restauração → Criar backup agora** antes.

Quem ainda está na v0.1.0 segue `docs/ATUALIZACAO_v0.2.0.md` usando o pacote da v0.2.1: o resultado é o mesmo.

## Passo a passo

1. **Encerre o Episteme** (botão **Encerrar** na interface ou `scripts\encerrar.cmd`).
2. **Desbloqueie o ZIP.** Botão direito em `Episteme-v0.2.1.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
3. **Extraia em uma pasta nova**, por exemplo `C:\Users\<você>\Downloads\Episteme-v0.2.1\`. Não extraia por cima da v0.2.0.
4. **Execute `scripts\instalar.cmd`** da pasta nova. O atalho **Episteme** passa a apontar para a v0.2.1.
5. **Abra pelo atalho e confira** em **Configurações → Sobre esta versão**: `Episteme 0.2.1`, revisão `0002`. Projetos, documentos, destaques e anotações aparecem como antes.
6. **Execute `scripts\testar.cmd`** da pasta nova e envie o `relatorio-testes-windows.txt`. Esperado: 118 testes de backend e 3 de ponta a ponta aprovados.

## Voltar para a v0.2.0

Basta executar `scripts\instalar.cmd` da pasta da v0.2.0 (o atalho volta a apontar para ela). O banco é o mesmo nas duas versões; nada precisa ser restaurado.
