# Executa os testes automatizados NESTE computador Windows e grava um relatório.
# Instala as dependências de teste (pytest, Playwright para Python). Usa o Microsoft Edge
# já instalado no Windows; nenhum navegador é baixado.
. "$PSScriptRoot\comum.ps1"
Exigir-Uv
$relatorio = Join-Path $Raiz 'relatorio-testes-windows.txt'
$inicio = Get-Date

Push-Location $Backend
try {
    Escrever-Titulo 'Dependências de teste'
    uv sync --frozen @(Extras-Semantica)
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependências de teste.' }

    $so = Get-CimInstance Win32_OperatingSystem
    $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
    $ramGB = [math]::Round($so.TotalVisibleMemorySize / 1MB, 1)
    $livreGB = [math]::Round($so.FreePhysicalMemory / 1MB, 1)

    Escrever-Titulo 'Testes de backend (pytest)'
    $saidaUnid = uv run --frozen pytest -q -p no:cacheprovider 2>&1 | Out-String
    $codUnid = $LASTEXITCODE
    Write-Host $saidaUnid

    Escrever-Titulo 'Teste de ponta a ponta no Microsoft Edge (abre janelas invisíveis)'
    $saidaE2E = uv run --frozen pytest -q -p no:cacheprovider -m e2e 2>&1 | Out-String
    $codE2E = $LASTEXITCODE
    Write-Host $saidaE2E
} finally { Pop-Location }

$diag = (& $ExeEpisteme diagnostico) -join "`n"
@"
Episteme — relatório de testes no Windows
Data: $($inicio.ToString('yyyy-MM-dd HH:mm'))
Sistema: $($so.Caption) $($so.Version)
Processador: $cpu
Memória: $ramGB GB total, $livreGB GB livre no início
Diagnóstico do Episteme:
$diag

--- Testes de backend (código de saída $codUnid) ---
$saidaUnid
--- Teste de ponta a ponta (código de saída $codE2E) ---
$saidaE2E
"@ | Set-Content -Path $relatorio -Encoding UTF8

Write-Host ''
if ($codUnid -eq 0 -and $codE2E -eq 0) {
    Write-Host 'Todos os testes passaram.' -ForegroundColor Green
} else {
    Write-Host 'Há testes com falha. Veja o relatório.' -ForegroundColor Yellow
}
Write-Host "Relatório: $relatorio"
