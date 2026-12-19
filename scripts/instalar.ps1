# Instala o Episteme: Python e dependências fixadas (via uv), interface e atalho na área de trabalho.
# Este é o ÚNICO script que acessa a internet (para baixar o Python e as bibliotecas).
. "$PSScriptRoot\comum.ps1"

Escrever-Titulo 'Episteme — instalação'
Write-Host "Pasta do programa: $Raiz"

# Arquivos baixados da internet (ZIP) ficam marcados como bloqueados pelo Windows.
Get-ChildItem -Path $Raiz -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

Exigir-Uv
Write-Host ("uv: " + (uv --version))

Escrever-Titulo 'Python e bibliotecas (versões fixadas em backend\uv.lock)'
Push-Location $Backend
try {
    uv sync --frozen --no-dev @(Extras-Semantica)
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências Python (uv sync).' }
} finally { Pop-Location }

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
$linhas += (& $ExeEpisteme diagnostico)
$linhas += ''
$linhas += 'Bibliotecas Python:'
Push-Location $Backend
try { $linhas += (uv pip list --python $Venv 2>$null) } finally { Pop-Location }
$linhas | Set-Content -Path $registro -Encoding UTF8
Write-Host "Versões registradas em: $registro"

Escrever-Titulo 'Atalho na área de trabalho'
& "$PSScriptRoot\criar-atalho.ps1"

Write-Host ''
Write-Host 'Instalação concluída.' -ForegroundColor Green
Write-Host 'Abra o Episteme pelo atalho "Episteme" na área de trabalho (ou scripts\iniciar.cmd).'
