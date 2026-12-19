# Funções compartilhadas pelos scripts do Episteme (Windows PowerShell 5.1 ou PowerShell 7).
# 'Continue': no Windows PowerShell 5.1, mensagens de progresso que programas externos
# escrevem em stderr não devem interromper o script. Os códigos de saída são conferidos.
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

$Raiz = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Raiz 'backend'
$Frontend = Join-Path $Raiz 'frontend'
$Venv = Join-Path $Backend '.venv'
$ExeEpisteme = Join-Path $Venv 'Scripts\episteme.exe'
$Interface = Join-Path $Backend 'episteme\static\interface\index.html'

function Escrever-Titulo([string]$texto) {
    Write-Host ''
    Write-Host "== $texto ==" -ForegroundColor Cyan
}

# Busca semântica opcional (006-C): se o pesquisador já instalou um modelo local, os scripts
# mantêm as dependências opcionais ao sincronizar; caso contrário, nada a mais é instalado.
function Extras-Semantica {
    $base = if ($env:EPISTEME_HOME) { $env:EPISTEME_HOME } else { Join-Path $env:LOCALAPPDATA 'Episteme' }
    $modelos = Join-Path $base 'modelos'
    if (Test-Path $modelos) {
        $ok = Get-ChildItem -Path $modelos -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path (Join-Path $_.FullName 'episteme-modelo.json') }
        if ($ok) { return @('--extra', 'semantica') }
    }
    return @()
}

function Exigir-Uv {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host ''
        Write-Host 'O gerenciador "uv" não foi encontrado.' -ForegroundColor Yellow
        Write-Host 'Instale-o uma única vez com UM dos comandos abaixo (em um PowerShell comum) e abra um novo terminal:'
        Write-Host '   winget install --id=astral-sh.uv -e --source winget'
        Write-Host '   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'
        Write-Host 'Depois execute novamente este script.'
        exit 1
    }
}
