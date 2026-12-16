# Estabilização da fundação — TEC-001 a TEC-004

PROMPT 003, item 2. As hipóteses vieram da inspeção estática feita pela direção conceitual. Cada uma ganhou um teste em `backend/tests/test_estabilizacao.py`, executado **antes** da correção (contra o código da v0.1.0) e **depois** dela.

| ID | Hipótese | Reproduzida? | Gravidade observada | Correção |
|---|---|---|---|---|
| TEC-001 | Conflito em importações simultâneas de arquivos idênticos | **Sim**, em 3 de 3 execuções | **Alta.** A segunda importação falhava com `IntegrityError` e, no tratamento do erro, **apagava o arquivo original que a primeira acabara de registrar**. O banco ficava apontando para um arquivo inexistente. | Etapa "verificar → mover → registrar" serializada por trava; `IntegrityError` tratado como duplicata; o arquivo só é removido se foi criado pela própria operação **e** não tem registro. |
| TEC-002 | Falha na exclusão física após a exclusão do registro | **Sim**, por simulação de arquivo em uso (`PermissionError`, comum no Windows com o PDF aberto ou o antivírus) | Média. A API respondia erro 500 embora o documento já tivesse sido excluído do banco, e o arquivo ficava órfão para sempre. | A falha física não desfaz a exclusão: fica registrada no log, e `limpar_orfaos` remove os originais sem registro a cada inicialização (só arquivos no padrão `originais/xx/<sha256>.pdf`). |
| TEC-003 | Validação dos caminhos declarados no manifesto de restauração | **Parcialmente.** Os três cenários de restauração testados já eram barrados por verificações posteriores. Mas o teste mostrou um problema **relacionado e real**: o servidor e o backup usavam o `caminho_relativo` gravado no banco, de modo que um banco adulterado podia fazer o Episteme servir ou copiar um arquivo **fora** da pasta de dados. | Média, porque exige um banco adulterado. | Manifesto validado explicitamente: só caminhos permitidos, exatamente os arquivos do ZIP e nome igual ao hash. O caminho do original agora é derivado **somente do SHA-256**, nunca do texto do banco. Backup e restauração recusam registros com caminho inválido. |
| TEC-004 | Conflito entre temporários de backups simultâneos | **Sim**, com 4 backups simultâneos | Média. Três de quatro falharam (`FileNotFoundError`), porque usavam o mesmo arquivo temporário e o mesmo nome final no mesmo segundo. | Um backup por vez (trava), temporários com nome único (UUID) e reserva atômica do nome final. A pasta de restauração também ganhou sufixo único. |

## Resultado dos testes

- Antes das correções (código v0.1.0): 3 aprovados e 5 reprovados entre os 8 testes novos. As falhas correspondem a TEC-001, TEC-002 (2 testes), o servidor seguindo o caminho do banco (TEC-003) e TEC-004.
- Depois das correções: 8 de 8 aprovados, em 5 execuções seguidas. Os 54 testes anteriores continuam aprovados.

## Impacto em instalações existentes

TEC-001 só ocorre com duas importações **simultâneas** do **mesmo** arquivo, por exemplo dois cliques rápidos em "Importar" com o mesmo PDF. Na v0.2.0, **Configurações → Manutenção → Verificar originais** aponta documentos cujo original está ausente no disco, o que permite detectar ocorrências anteriores (teste: `test_original_ausente_gera_erro_explicito`).
