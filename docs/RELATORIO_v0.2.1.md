# Relatório de entrega — Episteme v0.2.1

| Item | Valor |
|---|---|
| Versão | 0.2.1 (correção; sem mudança de escopo) |
| Data | 17/12/2026 |
| Banco | revisão `0002` (sem migração nova) |
| Motivo | falha de 1 de 3 testes de ponta a ponta no Windows na v0.2.0 (`test_fluxo_completo_incremento_a`, `net::ERR_CONNECTION_REFUSED` na porta 8799, linha 227) |
| Incremento C | não iniciado |

## 1. Conclusão

**Falha do mecanismo de testes, não regressão da aplicação.** O defeito estava na forma como o teste parava e reiniciava o servidor, e se manifesta no Windows. Junto, foi encontrado e corrigido um ponto fraco real, mas pequeno, no início do serviço (item 4).

Os 112 testes de backend aprovados no Windows já cobriam as funções da aplicação. Os outros dois testes de ponta a ponta, que não reiniciam o servidor no meio do fluxo, também passaram lá.

## 2. Causa raiz

A linha 227 é o `p.goto(.../entrar?t=<token>)` logo após `srv.parar()` e `srv.iniciar()`. O mecanismo da v0.2.0 tinha três fragilidades que, juntas, explicam o erro:

1. **Encerramento sem limpeza no Windows.** `parar()` usava `Popen.terminate()`. No Linux isso envia SIGTERM: o Uvicorn encerra de forma ordenada e o bloco `finally` apaga `execucao/instancia.json`. No Windows, `terminate()` é `TerminateProcess`, que mata o processo sem executar `finally`. Resultado: `instancia.json`, com o **token antigo**, permanece no disco.
2. **Processo filho que sobrevive por instantes.** No Windows, o `python.exe` do ambiente virtual (`.venv\Scripts\python.exe`) é um lançador que inicia o interpretador real como processo filho. `terminate()` atinge o lançador; o filho, que é quem escuta na porta, é encerrado pelo sistema em seguida, de forma assíncrona. Assim, `wait()` pode retornar enquanto a porta ainda aceita conexões por um breve intervalo.
3. **Critério de prontidão insuficiente.** `iniciar()` considerava o serviço pronto quando "`instancia.json` existe e a porta aceita conexão". Logo após o reinício, as duas condições já eram verdadeiras por causa do estado antigo. O teste recebia o token velho na primeira verificação, antes de o serviço novo sequer abrir a porta, e o navegador encontrava a porta fechada: `ERR_CONNECTION_REFUSED`.

**Por que passa no Linux:** o SIGTERM limpa `instancia.json`, então o teste espera o arquivo novo. Além disso, `python` do ambiente virtual no Linux é um link simbólico, sem processo filho.

**Por que é intermitente:** depende de o processo antigo ainda aceitar conexões no instante da primeira verificação. O início da v0.2.0 faz mais trabalho que o da v0.1.0 (preparação do banco e verificação de FTS5), o que aumenta a janela. A v0.1.0 passou no Windows com o mesmo mecanismo; isso é compatível com uma condição de corrida, mas não a prova.

**O que está confirmado e o que é inferência:**
- Confirmado por leitura do código: os itens 1 e 3.
- Confirmado no Linux: o mecanismo, reproduzido (seção 3).
- Item 2: comportamento documentado do lançador do `venv` no Windows. Não pude observá-lo, porque não tenho um Windows. Ele não é necessário para a falha (os itens 1 e 3 bastam se a porta antiga demorar milissegundos a fechar), mas torna a janela maior.

## 3. Reprodução no Linux

Simulei o lançador do Windows com um processo intermediário (`lancador.py`) que, ao receber `terminate()`, sai imediatamente e só encerra o filho (com SIGKILL, sem limpeza) 0,2 s depois.

| Cenário | Resultado |
|---|---|
| Lógica antiga de `parar`/`iniciar`, script isolado (3 execuções) | token velho reaproveitado nas 3; com 0,3 s até a navegação (tempo de criar contexto e página), `Connection refused` nas 3, o mesmo erro do Windows |
| Teste e2e antigo (v0.2.0) com o lançador simulado (2 execuções) | falhou nas 2, na mesma etapa de reinício. O sintoma visível foi "sessão inválida" (token velho) e não conexão recusada, porque no Linux o navegador chega quando o serviço novo já escuta |
| Teste e2e antigo sem o lançador simulado | passou (como no Linux original) |
| Teste e2e novo (v0.2.1) com o lançador simulado (2 execuções) | passou nas 2 |
| Mecanismo novo, script isolado com lançador, incluindo encerramento **forçado** (3 execuções) | token novo sempre; navegação 200; após encerramento forçado, reinício correto |

## 4. Correções

### Mecanismo de testes (não altera a aplicação)

O novo `backend/tests/servidor_teste.py` é usado pelos testes de ponta a ponta e pelos testes novos.

- **Encerramento pelo caminho real.** `parar()` chama `POST /api/sistema/encerrar`, como o botão Encerrar e `episteme encerrar`, e aguarda o processo terminar. `terminate()`/`kill()` ficam só como recurso se o serviço não terminar; um contador registra quantas vezes isso ocorreu.
- **Porta.** Depois de parar, exige que a porta esteja fechada e, se não estiver, falha com mensagem explicativa. Antes de iniciar, exige a porta livre.
- **Prontidão verificada.** O serviço só é considerado pronto quando `instancia.json` traz um token **diferente** do anterior e uma requisição autenticada com esse token (`/api/sistema/estado`) é aceita. Isso elimina o token velho e qualquer processo antigo na porta.
- **Saída do serviço** gravada em arquivo, e não em um PIPE que nunca era lido (um PIPE cheio pode bloquear o processo). A saída é exibida se o início falhar.
- **Esperas.** Nenhum tempo de espera foi aumentado para "fazer passar". As esperas são por condição verificável; os prazos máximos (30 s para iniciar, 15 s para encerrar, 10 s para a porta fechar) só evitam travar em caso de defeito.

### Aplicação (`episteme/principal.py`)

- `iniciar` e `abrir` deixavam de abrir um novo serviço quando existia `instancia.json` e a porta respondia, mesmo que o arquivo fosse remanescente de uma execução encerrada à força (por exemplo, janela do serviço fechada no Windows) e outro programa ocupasse a porta. Agora confirmam que o serviço registrado reconhece o token. Caso contrário, informam a porta ocupada.
- `iniciar --sem-navegador` abria o navegador quando o serviço já estava em execução; agora respeita a opção.

Não houve mudança em banco, interface, rotas da API nem nas funções do Incremento B.

## 5. Testes executados (Linux, contêiner de desenvolvimento)

| Comando | Resultado |
|---|---|
| `uv run pytest` | **118 aprovados** (112 anteriores + 6 novos em `test_ciclo_servidor.py`) |
| `uv run pytest -m e2e` | **3 aprovados**, em 3 execuções seguidas |
| e2e do Incremento A com o lançador simulado | v0.2.0: 2 de 2 falharam; v0.2.1: 2 de 2 aprovados |
| `npm run build` | sem erros |

Testes novos:
1. o critério antigo aceitava instância remanescente (documenta o defeito);
2. a prontidão rejeita o token remanescente;
3. a prontidão rejeita um token novo que o processo na porta não reconhece;
4. três reinícios seguidos do serviço real: token novo a cada vez, token antigo recusado (401), porta fechada e `instancia.json` apagado após cada encerramento, nenhum encerramento forçado;
5. `iniciar` não confia em instância remanescente com a porta ocupada por outro programa e não abre o navegador;
6. `iniciar --sem-navegador` com o serviço já em execução não abre o navegador.

**Não executado:** nenhum teste no Windows nesta versão. A correção só pode ser considerada confirmada após `scripts\testar.cmd` no seu computador.

## 6. Limitações

- O papel do lançador do `venv` (item 2 da causa) é inferido da documentação e simulado; não foi observado no seu Windows. Se quiser confirmar, com o Episteme aberto, execute no PowerShell `Get-Process python | Select-Object Id, Path`: aparecerão dois processos, o da pasta `.venv` e o do Python instalado.
- Se o serviço for encerrado à força (por exemplo, fechando a janela), `instancia.json` continua ficando para trás; a v0.2.1 apenas deixa de confiar nele. Isso não afeta os dados: o SQLite e a fila de indexação já tratam encerramentos abruptos, como testado na v0.2.0.

## 7. Arquivos

- Novos:
  - `backend/tests/servidor_teste.py`
  - `backend/tests/test_ciclo_servidor.py`
  - `docs/ATUALIZACAO_v0.2.1.md`
  - `docs/RELATORIO_v0.2.1.md`
- Alterados:
  - `backend/tests/e2e/test_fluxo_navegador.py` (passa a usar o mecanismo compartilhado; o roteiro dos três fluxos não mudou)
  - `backend/episteme/principal.py`
  - versão em `backend/episteme/__init__.py`, `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json` e `frontend/package-lock.json`
  - `CHANGELOG.md`, `DECISIONS.md` (E23) e `README.md`

## 8. Uso

Atualização: `docs/ATUALIZACAO_v0.2.1.md`. É uma troca de pasta, sem migração; para voltar, basta reinstalar o atalho da v0.2.0.
