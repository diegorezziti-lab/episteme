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
# 0.4.2 (PROMPT 007-A): nenhum executável gerado na instalação é usado. O Episteme roda como
# "python -m episteme" pelo python.exe do ambiente, que é a cópia do lançador ASSINADO do Python
# oficial (python.org). O antigo backend\.venv\Scripts\episteme.exe era um lançador gerado pelo
# uv, sem assinatura e diferente em cada pasta, e foi bloqueado pelo Controle Inteligente de Aplicativos.
$PythonVenv = Join-Path $Venv 'Scripts\python.exe'
if (-not (Test-Path $PythonVenv)) {
    $alt = Join-Path $Venv 'bin/python'  # só para os testes dos scripts fora do Windows
    if (Test-Path $alt) { $PythonVenv = $alt }
}
$RegistroScripts = Join-Path $Raiz 'registro-scripts.txt'
$NomeScript = if ($MyInvocation.PSCommandPath) { Split-Path -Leaf $MyInvocation.PSCommandPath } else { 'comum.ps1' }
$SemPausa = [bool]$env:EPISTEME_SEM_PAUSA  # testes automatizados: sem Read-Host nem janelas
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

# ---------------------------------------------------------------- execução segura de processos
function Ocultar-Pessoal([string]$texto) {
    # O registro não deve expor o nome do usuário nem a pasta pessoal.
    if (-not $texto) { return $texto }
    if ($env:USERPROFILE) { $texto = $texto.Replace($env:USERPROFILE, '%USERPROFILE%') }
    if ($env:USERNAME) { $texto = $texto.Replace($env:USERNAME, '<usuario>') }
    return $texto
}

function Registrar([string]$mensagem) {
    try {
        $linha = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [$NomeScript] $(Ocultar-Pessoal $mensagem)"
        Add-Content -Path $RegistroScripts -Value $linha -Encoding UTF8 -ErrorAction Stop
    } catch { }
}

function Pausar([string]$texto = 'Pressione Enter para fechar') {
    if (-not $SemPausa) { Read-Host $texto | Out-Null }
}

function Explicar-Bloqueio([string]$arquivo, [string]$erro) {
    Write-Host ''
    if ($erro -match 'Controle de Aplicativo|Application Control|bloqueou|blocked|4551') {
        Write-Host 'O Windows bloqueou a execução de um programa necessário ao Episteme.' -ForegroundColor Red
        Write-Host "Arquivo: $(Ocultar-Pessoal $arquivo)"
        Write-Host 'Isso acontece quando o Controle Inteligente de Aplicativos (Smart App Control) está ativo e o'
        Write-Host 'arquivo não tem assinatura digital reconhecida. NÃO desative a proteção. A solução é usar o'
        Write-Host 'Python oficial (python.org), que é assinado:'
        Write-Host '   1. winget install --id Python.Python.3.14 -e --source winget'
        Write-Host '   2. execute de novo scripts\instalar.cmd (ele refaz o ambiente com esse Python)'
        Write-Host 'Para um relatório detalhado (somente leitura), execute scripts\diagnosticar.cmd.'
    } else {
        Write-Host "Não foi possível executar: $(Ocultar-Pessoal $arquivo)" -ForegroundColor Red
        Write-Host "Motivo: $(Ocultar-Pessoal $erro)"
    }
}

# Executa um programa e devolve sempre um objeto (Codigo, Saida, Falha), mesmo quando o processo
# nem chega a iniciar (arquivo ausente ou bloqueado). Nunca lê $LASTEXITCODE sem antes defini-lo.
function Executar([string]$arquivo, [string[]]$argumentos = @(), [switch]$Capturar, [switch]$SemErros) {
    $r = [pscustomobject]@{ Codigo = $null; Saida = ''; Falha = $null }
    if (-not (Test-Path -LiteralPath $arquivo)) {
        $r.Falha = "arquivo não encontrado: $arquivo"; $r.Codigo = 9009
        Registrar "falha ao executar: $($r.Falha)"
        return $r
    }
    $global:LASTEXITCODE = 0
    try {
        if ($Capturar -and $SemErros) { $r.Saida = (& $arquivo @argumentos 2>$null | Out-String) }
        elseif ($Capturar) { $r.Saida = (& $arquivo @argumentos | Out-String) }
        else { & $arquivo @argumentos }
        $r.Codigo = $global:LASTEXITCODE
    } catch {
        $r.Falha = $_.Exception.Message; $r.Codigo = 126
        Registrar "processo não iniciou: $arquivo :: $($r.Falha)"
    }
    if ($r.Codigo -ne 0 -and -not $r.Falha) { Registrar "código de saída $($r.Codigo): $arquivo $($argumentos -join ' ')" }
    return $r
}

function Executar-Episteme([string[]]$argumentos, [switch]$Capturar, [string]$Python = $PythonVenv) {
    return Executar $Python (@('-m', 'episteme') + $argumentos) -Capturar:$Capturar
}

# ---------------------------------------------------------------- Python assinado
function Assinatura([string]$arquivo) {
    # Get-AuthenticodeSignature só existe no Windows; fora dele, informa "indisponível".
    if (-not (Test-Path -LiteralPath $arquivo)) { return [pscustomobject]@{ Status = 'Ausente'; Assinante = '' } }
    if (-not (Get-Command Get-AuthenticodeSignature -ErrorAction SilentlyContinue)) {
        return [pscustomobject]@{ Status = 'Indisponivel'; Assinante = '' }
    }
    try {
        $a = Get-AuthenticodeSignature -LiteralPath $arquivo -ErrorAction Stop
        $quem = if ($a.SignerCertificate) { ($a.SignerCertificate.Subject -replace '^CN=([^,]+).*$', '$1') } else { '' }
        return [pscustomobject]@{ Status = [string]$a.Status; Assinante = $quem }
    } catch { return [pscustomobject]@{ Status = 'Erro'; Assinante = $_.Exception.Message } }
}

function Estado-SmartAppControl {
    # Somente leitura. 0 = desativado, 1 = ativado, 2 = avaliação.
    try {
        $v = (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy' -Name 'VerifiedAndReputablePolicyState' -ErrorAction Stop).VerifiedAndReputablePolicyState
        switch ($v) { 0 { return 'desativado' } 1 { return 'ativado' } 2 { return 'avaliacao' } default { return "desconhecido ($v)" } }
    } catch { return 'desconhecido' }
}

function Python-Base-Do-Ambiente {
    # Interpretador que criou o ambiente (linha "home" de pyvenv.cfg).
    $cfg = Join-Path $Venv 'pyvenv.cfg'
    if (-not (Test-Path $cfg)) { return $null }
    $home_ = (Get-Content $cfg | Where-Object { $_ -match '^\s*home\s*=' } | Select-Object -First 1) -replace '^\s*home\s*=\s*', ''
    if (-not $home_) { return $null }
    foreach ($nome in @('python.exe', 'python3.14', 'python3', 'python')) {
        $c = Join-Path $home_.Trim() $nome
        if (Test-Path $c) { return $c }
    }
    return $null
}

function Candidatos-Python314 {
    $c = New-Object System.Collections.Generic.List[string]
    if ($env:EPISTEME_PYTHON) { $c.Add($env:EPISTEME_PYTHON) }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $r = Executar (Get-Command py).Source @('-3.14', '-c', 'import sys; print(sys.executable)') -Capturar -SemErros
        if ($r.Codigo -eq 0 -and $r.Saida.Trim()) { $c.Add($r.Saida.Trim()) }
    }
    foreach ($p in @("$env:LOCALAPPDATA\Programs\Python\Python314\python.exe", "$env:ProgramFiles\Python314\python.exe",
                      "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe")) {  # instalador tradicional e Python install manager
        if ($p -and (Test-Path $p)) { $c.Add($p) }
    }
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        $r = Executar (Get-Command uv).Source @('python', 'find', '--python-preference', 'only-system', '3.14') -Capturar -SemErros
        if ($r.Codigo -eq 0 -and $r.Saida.Trim()) { $c.Add($r.Saida.Trim()) }
    }
    return $c | Select-Object -Unique
}

# Escolhe o Python 3.14 para o ambiente: no Windows, exige assinatura válida (Python oficial),
# a menos que o Controle Inteligente de Aplicativos esteja comprovadamente desativado.
function Escolher-Python {
    $candidatos = @(Candidatos-Python314)
    foreach ($p in $candidatos) {
        $a = Assinatura $p
        Write-Host "  candidato: $(Ocultar-Pessoal $p) — assinatura: $($a.Status) $($a.Assinante)"
        if ($a.Status -eq 'Valid') { return $p }
    }
    if (-not (Get-Command Get-AuthenticodeSignature -ErrorAction SilentlyContinue)) {
        return $(if ($candidatos) { $candidatos[0] } else { $null })  # fora do Windows (testes)
    }
    $sac = Estado-SmartAppControl
    if ($sac -eq 'desativado' -and $candidatos) {
        Write-Host 'Aviso: nenhum Python 3.14 assinado encontrado. Como o Controle Inteligente de Aplicativos está desativado, será usado um Python sem assinatura.' -ForegroundColor Yellow
        return $candidatos[0]
    }
    return $null
}

function Exigir-Python-Assinado-No-Ambiente {
    # Depois do "uv sync": o python.exe do ambiente precisa estar assinado e executar.
    $a = Assinatura $PythonVenv
    if ($a.Status -notin @('Valid', 'Indisponivel')) {
        Write-Host "O Python do ambiente não tem assinatura válida ($($a.Status))." -ForegroundColor Red
        return $false
    }
    $r = Executar $PythonVenv @('-c', 'import sys; print(sys.version)') -Capturar
    if ($r.Falha -or $r.Codigo -ne 0) {
        Explicar-Bloqueio $PythonVenv ("$($r.Falha)")
        return $false
    }
    Write-Host "Python do ambiente: $($r.Saida.Trim()) — assinatura: $($a.Status) $($a.Assinante)"
    return $true
}

