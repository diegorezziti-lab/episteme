# Atualiza o Episteme a partir de um pacote ZIP local (sem internet para o pacote).
# Uso: arraste o ZIP sobre "atualizar.cmd", ou execute: scripts\atualizar.cmd "C:\caminho\Episteme-vX.Y.Z.zip"
# Sem argumento, abre uma janela para escolher o pacote.
# Etapas: verificar pacote -> encerrar -> backup -> extrair em pasta versionada -> dependências ->
# conferir a versão nova (migração com backup automático) -> atalho -> opcional: remover versões anteriores.
# Os dados em %LOCALAPPDATA%\Episteme\dados nunca são apagados por este script.
param([string]$Pacote)
. "$PSScriptRoot\comum.ps1"

function Falhar([string]$msg) {
    Write-Host ''
    Write-Host "ATUALIZAÇÃO INTERROMPIDA: $msg" -ForegroundColor Red
    Write-Host 'A versão instalada continua sendo usada pelo atalho.'
    exit 1
}

Escrever-Titulo 'Episteme — atualização por pacote ZIP'
if (-not (Test-Path $ExeEpisteme)) { Falhar "Instalação atual não encontrada em $Raiz." }

if (-not $Pacote) {
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Title = 'Escolha o pacote de atualização do Episteme'
    $dlg.Filter = 'Pacote do Episteme (Episteme-v*.zip)|Episteme-v*.zip|ZIP (*.zip)|*.zip'
    if ($dlg.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { Falhar 'Nenhum pacote escolhido.' }
    $Pacote = $dlg.FileName
}
$Pacote = (Resolve-Path -LiteralPath $Pacote -ErrorAction SilentlyContinue).Path
if (-not $Pacote) { Falhar 'Pacote não encontrado.' }
Unblock-File -LiteralPath $Pacote -ErrorAction SilentlyContinue

Escrever-Titulo '1. Verificação do pacote (identidade, versão, estrutura e integridade)'
$saida = & $ExeEpisteme atualizacao verificar $Pacote | Out-String
if ($LASTEXITCODE -ne 0) { Falhar ($saida.Trim()) }
$info = $saida | ConvertFrom-Json
Write-Host "Pacote: Episteme $($info.versao) (instalada: $($info.versao_instalada)); $($info.arquivos) arquivos conferidos."
Write-Host "SHA-256 do pacote: $($info.sha256_pacote)"
Write-Host 'Compare esse valor com o informado na entrega da versão.' -ForegroundColor Yellow
$resp = Read-Host 'O valor confere e deseja continuar? (S/N)'
if ($resp -notmatch '^[sS]') { Falhar 'Cancelado pelo pesquisador.' }

Escrever-Titulo '2. Encerramento seguro do Episteme'
& $ExeEpisteme encerrar

Escrever-Titulo '3. Backup completo dos dados antes de qualquer alteração'
$saidaBackup = & $ExeEpisteme backup | Out-String
if ($LASTEXITCODE -ne 0) { Falhar ("Não foi possível criar o backup: " + $saidaBackup.Trim()) }
$backup = ($saidaBackup -replace '(?s).*Backup criado:\s*', '').Trim()
Write-Host "Backup: $backup"

Escrever-Titulo '4. Instalação em pasta versionada'
$programas = Join-Path $env:LOCALAPPDATA 'Episteme\programa'
$saidaExtr = & $ExeEpisteme atualizacao extrair $Pacote --destino $programas | Out-String
if ($LASTEXITCODE -ne 0) { Falhar ($saidaExtr.Trim()) }
$Nova = ($saidaExtr | ConvertFrom-Json).pasta
Write-Host "Versão nova em: $Nova"
Get-ChildItem -Path $Nova -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

Escrever-Titulo '5. Dependências da versão nova (versões fixadas)'
Exigir-Uv
Push-Location (Join-Path $Nova 'backend')
try { uv sync --frozen --no-dev @(Extras-Semantica); $codigo = $LASTEXITCODE } finally { Pop-Location }
if ($codigo -ne 0) { Falhar "Falha ao instalar as dependências da versão nova. A pasta $Nova pode ser apagada." }
$ExeNovo = Join-Path $Nova 'backend\.venv\Scripts\episteme.exe'

Escrever-Titulo '6. Conferência da versão nova (migração controlada e teste do serviço)'
$saidaConf = & $ExeNovo atualizacao conferir | Out-String
if ($LASTEXITCODE -ne 0) {
    Write-Host $saidaConf
    Write-Host 'A conferência falhou. Restaurando os dados a partir do backup da etapa 3...' -ForegroundColor Yellow
    $dados = Join-Path $env:LOCALAPPDATA 'Episteme\dados'
    $guardada = "$dados-falha-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    Rename-Item -LiteralPath $dados -NewName (Split-Path $guardada -Leaf)
    & $ExeEpisteme restaurar $backup $dados
    if ($LASTEXITCODE -ne 0) {
        Falhar "A restauração automática falhou. Os dados da tentativa estão em $guardada e o backup em $backup. Siga docs\ATUALIZACAO no procedimento manual."
    }
    Falhar "A versão nova não passou na conferência. Os dados foram restaurados do backup; os da tentativa estão em $guardada."
}
$conf = $saidaConf | ConvertFrom-Json
Write-Host "Versão nova respondeu: $($conf.versao), revisão do banco $($conf.revisao_esquema)."

Escrever-Titulo '7. Atalho principal'
& (Join-Path $Nova 'scripts\criar-atalho.ps1')

Escrever-Titulo '8. Versões anteriores'
$anteriores = @()
if (Test-Path $programas) {
    $anteriores += Get-ChildItem -Path $programas -Directory | Where-Object { $_.FullName -ne $Nova -and $_.Name -like 'Episteme-v*' } | ForEach-Object { $_.FullName }
}
if ($Raiz -ne $Nova) { $anteriores += $Raiz }
$anteriores = $anteriores | Where-Object { Test-Path (Join-Path $_ 'backend\episteme\__init__.py') } | Select-Object -Unique
if ($anteriores) {
    Write-Host 'Pastas de versões anteriores do programa (não contêm seus dados):'
    $anteriores | ForEach-Object { Write-Host "  $_" }
    $resp = Read-Host 'Remover essas pastas agora? (S/N)'
    if ($resp -match '^[sS]') {
        foreach ($p in $anteriores) {
            try { Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction Stop; Write-Host "Removida: $p" }
            catch { Write-Host "Não foi possível remover $p (talvez esteja aberta). Remova depois manualmente." -ForegroundColor Yellow }
        }
    } else { Write-Host 'Mantidas. Você pode removê-las depois.' }
}

Write-Host ''
Write-Host "Atualização concluída: Episteme $($conf.versao). Abra pelo atalho da área de trabalho." -ForegroundColor Green
