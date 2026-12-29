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
    # Mesmo Python (oficial, assinado) do ambiente instalado; nunca baixar outro.
    $env:UV_PYTHON_DOWNLOADS = 'never'
    $pyBase = Python-Base-Do-Ambiente
    $argPy = if ($pyBase) { @('--python', $pyBase) } else { @() }
    uv sync --frozen @argPy @(Extras-Semantica)
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependências de teste.' }
    if (-not (Exigir-Python-Assinado-No-Ambiente)) { throw 'O Python do ambiente não pode ser executado (veja acima).' }

    $so = Get-CimInstance Win32_OperatingSystem
    $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
    $ramGB = [math]::Round($so.TotalVisibleMemorySize / 1MB, 1)
    $livreGB = [math]::Round($so.FreePhysicalMemory / 1MB, 1)

    Escrever-Titulo 'Testes de backend (pytest)'
    # "python -m pytest": não usa o pytest.exe gerado na instalação (sem assinatura).
    $u = Executar $PythonVenv @('-m', 'pytest', '-q', '-p', 'no:cacheprovider') -Capturar
    $saidaUnid = "$($u.Falha)$($u.Saida)"; $codUnid = $u.Codigo
    Write-Host $saidaUnid

    Escrever-Titulo 'Teste de ponta a ponta no Microsoft Edge (abre janelas invisíveis)'
    $e = Executar $PythonVenv @('-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-m', 'e2e') -Capturar
    $saidaE2E = "$($e.Falha)$($e.Saida)"; $codE2E = $e.Codigo
    Write-Host $saidaE2E
} finally { Pop-Location }

$d = Executar-Episteme @('diagnostico') -Capturar
$diag = "$($d.Falha)$($d.Saida)"
$sac = Estado-SmartAppControl
$assin = Assinatura $PythonVenv
@"
Episteme — relatório de testes no Windows
Data: $($inicio.ToString('yyyy-MM-dd HH:mm'))
Sistema: $($so.Caption) $($so.Version)
Processador: $cpu
Memória: $ramGB GB total, $livreGB GB livre no início
Controle Inteligente de Aplicativos: $sac
Python do ambiente: assinatura $($assin.Status) $($assin.Assinante)
Diagnóstico do Episteme:
$(Ocultar-Pessoal $diag)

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
