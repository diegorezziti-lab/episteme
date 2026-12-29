# Atualização para a v0.4.3 (Windows) — a partir da v0.4.2

A v0.4.3 é uma candidata corretiva construída sobre a v0.4.2. **O banco não muda** (revisão `0008`): biblioteca, PDFs, projetos, fichamentos, matrizes, investigações e todo o histórico de execuções, configurações, o modelo semântico instalado, os índices e as filas são usados como estão. Nada é reimportado, reconstruído nem reindexado. O Python continua o **oficial, assinado** (o mesmo da v0.4.2); nenhuma proteção do Windows deve ser desativada.

Ainda na v0.4.0 ou v0.4.1? Faça primeiro a atualização manual descrita em `ATUALIZACAO_v0.4.2.md`.

## Passo a passo (pelo atualizador da v0.4.2)

1. Abra o Episteme 0.4.2 e, em Configurações → Backup, crie um backup (o atualizador também faz um, mas um backup feito por você é a proteção mais simples de conferir).
2. **Confira o pacote**: num PowerShell, `Get-FileHash .\Episteme-v0.4.3.zip -Algorithm SHA256` deve ser igual ao conteúdo de `Episteme-v0.4.3.zip.sha256`.
3. **Desbloqueie o ZIP**: botão direito → Propriedades → **Desbloquear** → OK.
4. Arraste o ZIP sobre `scripts\atualizar.cmd` da **pasta da v0.4.2** (ou execute `scripts\atualizar.cmd "C:\caminho com espaços\Episteme-v0.4.3.zip"`). Ele:
   - confere identidade, versão, estrutura e o SHA-256 de cada arquivo do pacote e mostra o SHA-256 do ZIP para você comparar;
   - encerra o Episteme e faz o **backup completo**;
   - extrai a v0.4.3 numa pasta versionada (`%LOCALAPPDATA%\Episteme\programa\Episteme-v0.4.3`), sem tocar na v0.4.2;
   - instala as dependências fixadas **com o mesmo Python oficial assinado** (`UV_PYTHON_DOWNLOADS=never`);
   - executa a conferência da versão nova; se falhar, **restaura os dados do backup** e guarda os da tentativa à parte;
   - recria o atalho e pergunta se deseja remover as pastas das versões anteriores (os dados nunca ficam nelas).
5. Abra pelo atalho. Em Configurações → Sobre esta versão: `0.4.3`, revisão `0008`.
6. Execute `scripts\testar.cmd` da pasta nova e envie o `relatorio-testes-windows.txt`. Resultado no Linux, com o extra semântico e o Tesseract: **367 testes de backend** e **11 de navegador** passaram (0.4.2: 349 + 10). Testes que dependem de recursos ausentes no computador (Tesseract, modelo semântico) aparecem como pulados, com o motivo no relatório; envie o relatório inteiro.

## Alternativa manual (se o atualizador não puder ser usado)

1. Backup pelo programa (passo 1 acima).
2. Extraia o ZIP numa pasta nova (caminhos com espaços e acentos funcionam; evite OneDrive).
3. Execute `scripts\instalar.cmd` da pasta nova: ele exige e confere o Python 3.14 oficial assinado, faz backup automático dos dados existentes e recria o atalho.

## Voltar para a v0.4.2

A pasta da v0.4.2 continua instalada até você removê-la. Os dados não mudam de formato: a v0.4.2 abre os mesmos dados, inclusive as execuções gravadas pela v0.4.3 (os campos novos ficam guardados e são ignorados por ela). Teste real no Linux: `tests/carga/cruzado_v042_v043.py` (0.4.2 → 0.4.3 → 0.4.2 sem diferenças, em pasta com espaços e acentos).

## O que muda para o pesquisador

- O histórico exportado (DOCX/Markdown) traz o registro completo de cada execução. Execuções feitas pela 0.4.2 ou antes mostram "não registrado nesta execução" onde a versão não gravava a informação; nada é recalculado.
- Novas execuções gravam todas as opções, inclusive as desligadas.
- A heurística de tipo de página passa à versão 2: páginas **mistas** (texto do corpo e começo das referências) deixam de ser ocultadas pelo filtro de referências; listas que continuam na página seguinte passam a ser identificadas. Execuções antigas não mudam; uma nova execução da mesma estratégia pode ocultar um número diferente de páginas (o registro diz a versão da heurística).
