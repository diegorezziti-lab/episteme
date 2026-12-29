# Instala o Episteme: Python e dependências fixadas (via uv), interface e atalho na área de trabalho.
# Este é o ÚNICO script que acessa a internet (para baixar o Python e as bibliotecas).
. "$PSScriptRoot\comum.ps1"

Escrever-Titulo 'Episteme — instalação'
Write-Host "Pasta do programa: $Raiz"

# Arquivos baixados da internet (ZIP) ficam marcados como bloqueados pelo Windows.
Get-ChildItem -Path $Raiz -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

Exigir-Uv
Write-Host ("uv: " + (uv --version))

Escrever-Titulo 'Python oficial assinado (exigido pelo Controle Inteligente de Aplicativos)'
Write-Host "Controle Inteligente de Aplicativos: $(Estado-SmartAppControl)"
$PythonBase = Escolher-Python
if (-not $PythonBase) {
    Registrar 'nenhum Python 3.14 assinado encontrado'
    Write-Host ''
    Write-Host 'Não foi encontrado um Python 3.14 oficial (python.org, assinado pela Python Software Foundation).' -ForegroundColor Red
    Write-Host 'O Python baixado automaticamente pelo uv não tem assinatura digital e é bloqueado quando o'
    Write-Host 'Controle Inteligente de Aplicativos está ativo (ou pode passar a ser, se estiver em avaliação).'
    Write-Host 'Instale o Python oficial (gratuito) com o comando abaixo, feche este terminal e execute este script de novo:'
    Write-Host '   winget install --id Python.Python.3.14 -e --source winget'
    Write-Host 'Alternativa: instalador "Windows installer (64-bit)" de https://www.python.org/downloads/windows/'
    Write-Host 'Nenhuma proteção do Windows precisa ser desativada.'
    exit 1
}
Write-Host "Python escolhido: $(Ocultar-Pessoal $PythonBase)"

Escrever-Titulo 'Bibliotecas (versões fixadas em backend\uv.lock)'
$env:UV_PYTHON_DOWNLOADS = 'never'   # nunca baixar um Python sem assinatura
Push-Location $Backend
try {
    # Se o ambiente existente foi criado com outro Python (por exemplo, o baixado pelo uv), o uv o recria.
    uv sync --frozen --no-dev --python $PythonBase @(Extras-Semantica)
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências Python (uv sync).' }
} finally { Pop-Location }
if (-not (Exigir-Python-Assinado-No-Ambiente)) {
    Registrar 'python do ambiente sem assinatura válida ou bloqueado'
    Write-Host 'A instalação NÃO foi concluída. Execute scripts\diagnosticar.cmd e envie o relatório.' -ForegroundColor Red
    exit 1
}
$diag = Executar-Episteme @('diagnostico') -Capturar
if ($diag.Falha -or $diag.Codigo -ne 0) {
    Explicar-Bloqueio $PythonVenv "$($diag.Falha)"
    Write-Host $diag.Saida
    Write-Host 'A instalação NÃO foi concluída: o Episteme não respondeu ao diagnóstico.' -ForegroundColor Red
    exit 1
}

Escrever-Titulo 'Interface'
if (Test-Path $Interface) {
    Write-Host 'Interface já compilada (incluída no pacote). Nada a fazer.'
} elseif (Get-Command npm -ErrorAction SilentlyContinue) {
    Push-Location $Frontend
    try {
        npm ci --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { throw 'Falha no npm ci.' }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar a interface.' }
    } finally { Pop-Location }
} else {
    Write-Host 'A interface não está compilada e o Node.js não foi encontrado.' -ForegroundColor Yellow
    Write-Host 'Use o pacote ZIP oficial (que já traz a interface compilada) ou instale o Node.js LTS e rode este script de novo.'
    exit 1
}

Escrever-Titulo 'Registro das versões instaladas'
$registro = Join-Path $Raiz 'versoes-instaladas.txt'
$linhas = @()
$linhas += "Episteme — versões instaladas em $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
$linhas += ''
$linhas += $diag.Saida.TrimEnd()
$linhas += ''
$linhas += 'Bibliotecas Python:'
Push-Location $Backend
try { $linhas += (uv pip list --python $Venv 2>$null) } finally { Pop-Location }
$linhas | Set-Content -Path $registro -Encoding UTF8
Write-Host "Versões registradas em: $registro"

Escrever-Titulo 'Backup dos dados existentes (antes do primeiro início desta versão)'
$baseDados = if ($env:EPISTEME_HOME) { $env:EPISTEME_HOME } else { Join-Path $env:LOCALAPPDATA 'Episteme' }
if ((Test-Path (Join-Path $baseDados 'configuracao.json')) -or (Test-Path (Join-Path $baseDados 'dados\episteme.db'))) {
    $bk = Executar-Episteme @('backup') -Capturar
    Write-Host $bk.Saida.Trim()
    if ($bk.Falha -or $bk.Codigo -ne 0) {
        Write-Host 'Não foi possível criar o backup automático. Faça uma cópia da pasta %LOCALAPPDATA%\Episteme\dados antes de abrir o Episteme.' -ForegroundColor Yellow
    }
} else { Write-Host 'Nenhum dado existente: nada a copiar.' }

Escrever-Titulo 'Atalho na área de trabalho'
& "$PSScriptRoot\criar-atalho.ps1"

Write-Host ''
Write-Host 'Instalação concluída.' -ForegroundColor Green
Write-Host 'Abra o Episteme pelo atalho "Episteme" na área de trabalho (ou scripts\iniciar.cmd).'
