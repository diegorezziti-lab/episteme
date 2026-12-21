# Atualização da v0.4.0 para a v0.4.1 (Windows)

A v0.4.1 **não altera o banco de dados**: o esquema continua na revisão `0008`. Não há migração, nenhum texto é reextraído, nenhum PDF é reimportado e os originais não são tocados. Configurações, modelos instalados, índices semânticos, investigações e execuções históricas são mantidos como estão.

A atualização vale **a partir da v0.4.0**. Quem estiver em versão anterior deve instalar a v0.4.0 primeiro (ela migra o banco até a `0008`).

**Quem usou o contorno da variável `EPISTEME_MODELO_SEMANTICO`** na v0.4.0 pode removê-la depois de atualizar: a v0.4.1 encontra sozinha o modelo instalado em `%LOCALAPPDATA%\Episteme\modelos` e permite a ativação pela tela com um único modelo. Não é preciso reinstalar o modelo nem reindexar. Se a variável continuar definida, ela continua valendo e a tela informa isso ("indicado pela variável EPISTEME_MODELO_SEMANTICO").

## A. Caminho manual (recomendado)

1. **Faça um backup**: na v0.4.0, **Configurações → Backup e restauração → Criar backup agora**. Anote o nome do arquivo.
2. **Encerre o Episteme** (botão **Encerrar** ou `scripts\encerrar.cmd`).
3. **Confira o pacote.** No PowerShell, na pasta onde está o ZIP:
   `Get-FileHash .\Episteme-v0.4.1.zip -Algorithm SHA256`
   O valor deve ser igual ao do arquivo `Episteme-v0.4.1.zip.sha256` entregue junto.
4. **Desbloqueie o ZIP.** Botão direito em `Episteme-v0.4.1.zip` → **Propriedades** → marque **Desbloquear** → **OK**.
5. **Extraia em uma pasta nova**, por exemplo `C:\Users\<você>\Downloads\Episteme-v0.4.1\`. Não extraia por cima da v0.4.0 e não apague a pasta dela (é o caminho de volta).
6. **Execute `scripts\instalar.cmd`** da pasta nova. Como há modelo instalado, o instalador mantém as dependências opcionais da busca semântica (nada é baixado da Hugging Face).
7. **Abra pelo atalho.** Confira em **Configurações → Sobre esta versão**: `Episteme 0.4.1`, revisão `0008`.
8. **(Opcional) Remova a variável** `EPISTEME_MODELO_SEMANTICO`, se você a criou: Painel de Controle → Sistema → Configurações avançadas → Variáveis de Ambiente → selecione → Excluir. Feche e abra o Episteme. Em **Configurações → Desempenho e busca semântica** deve aparecer o modelo em "Modelos instalados" e "Modelo em uso", com a busca semântica ainda ativada.
9. **Execute `scripts\testar.cmd`** da pasta nova e envie o `relatorio-testes-windows.txt`. Esperado: ver a seção "Testes" do roteiro de homologação.
10. Siga o roteiro [HOMOLOGACAO_WINDOWS_v0.4.1.md](HOMOLOGACAO_WINDOWS_v0.4.1.md).

## B. Atualizador por ZIP (`atualizar.cmd`)

Com a v0.4.0 instalada, execute `scripts\atualizar.cmd` **da pasta da v0.4.0** e escolha `Episteme-v0.4.1.zip`. O script confere o pacote, mostra o SHA-256, faz backup, extrai em `%LOCALAPPDATA%\Episteme\programa\Episteme-v0.4.1`, instala as dependências, inicia a versão nova para conferir e só então troca o atalho. Em falha, mantém o atalho na v0.4.0.

As etapas em Python desse fluxo foram testadas no Linux com o código real da v0.4.0 (veja abaixo); a execução do `atualizar.cmd` no Windows **não** foi feita pela engenharia. Se algo falhar, use a seção A.

## Voltar para a v0.4.0

Como o esquema não mudou, a v0.4.0 abre os mesmos dados. Para voltar: encerre o Episteme e execute `scripts\instalar.cmd` da pasta da v0.4.0 (o atalho volta a apontar para ela). O que foi criado na v0.4.1 continua nos dados; o que é exclusivo da v0.4.1 (opções de recuperação gravadas em estratégias e execuções) é ignorado pela v0.4.0, sem erro. Atenção: uma estratégia criada na v0.4.1 com opções de recuperação, se **reexecutada na v0.4.0**, roda sem essas opções (a v0.4.0 não as conhece) e pode trazer outro resultado; a execução feita na v0.4.1 continua íntegra. Se você removeu a variável `EPISTEME_MODELO_SEMANTICO`, a v0.4.0 volta a precisar dela para ativar a semântica com um único modelo (é o defeito corrigido nesta versão).

## O que foi testado (Linux, sem Windows)

- **Dados reais de escala da v0.4.0** (acervo sintético de 25 mil páginas, 528 documentos, índice semântico de 109.525 trechos, configuração com semântica ativa) abertos pelo código da v0.4.1 sem migração e sem reindexação; buscas lexical, semântica e híbrida, estratégias, comparação e backup funcionando.
- **Teste cruzado** com o código real da v0.4.0 (commit `33b7b1d`, `backend/tests/carga/cruzado_v040_v041.py`): dados criados pela v0.4.0 (documentos, coleções, etiquetas, destaques, anotações, fichamento com citação conferida, matriz, conceito, argumento, investigação com duas execuções) abertos pela v0.4.1 sem nenhuma diferença; comparador, nova execução com opções e XLSX da matriz funcionando sobre esses dados; **volta à v0.4.0** com os mesmos dados sem nenhuma diferença, execução gravada pela v0.4.1 legível e backup da v0.4.1 listado. Na volta, a reexecução de uma estratégia com "ignorar palavras funcionais" trouxe 0 páginas na v0.4.0 contra 1 na v0.4.1 (comportamento esperado descrito acima).
