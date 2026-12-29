# Ativação OPCIONAL da busca semântica local (PROMPT 006-C). Executado só pelo pesquisador.
# 1) instala as dependências opcionais (onnxruntime, tokenizers, numpy; versões fixadas no uv.lock);
# 2) instala o modelo escolhido: mostra procedência, revisão, licença e tamanho, pede confirmação,
#    baixa do Hugging Face (ou copia de uma pasta, com -DePasta) e confere tamanho e SHA-256.
# Depois, ative em Configurações > Desempenho e busca semântica. Nada é ativado nem indexado sozinho.
param(
    [string]$Modelo = 'multilingual-e5-small-qint8',
    [string]$DePasta = ''
)
. "$PSScriptRoot\comum.ps1"
Exigir-Uv
if (-not (Test-Path $PythonVenv)) { Write-Host 'Execute scripts\instalar.cmd primeiro.' -ForegroundColor Yellow; exit 1 }
$env:UV_PYTHON_DOWNLOADS = 'never'
$pyBase = Python-Base-Do-Ambiente
$argPy = if ($pyBase) { @('--python', $pyBase) } else { @() }
Push-Location $Backend
try {
    Escrever-Titulo 'Dependências opcionais (versões fixadas)'
    uv sync --frozen --no-dev @argPy --extra semantica
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências opcionais (uv).' }
    if (-not (Exigir-Python-Assinado-No-Ambiente)) { throw 'O Python do ambiente não pode ser executado (veja acima).' }
    Escrever-Titulo 'Modelos disponíveis'
    $r = Executar $PythonVenv @('-m', 'episteme.instalar_modelo', '--listar')
    if ($r.Falha -or $r.Codigo -ne 0) { throw "Falha ao listar os modelos. $($r.Falha)" }
    Escrever-Titulo "Instalação do modelo $Modelo"
    $argsModelo = @('-m', 'episteme.instalar_modelo', $Modelo)
    if ($DePasta) { $argsModelo += @('--de-pasta', $DePasta) }
    $r = Executar $PythonVenv $argsModelo
    if ($r.Falha -or $r.Codigo -ne 0) { throw "O modelo não foi instalado. $($r.Falha)" }
    Escrever-Titulo 'Concluído'
    Write-Host 'Feche e abra o Episteme e ative em Configurações > Desempenho e busca semântica.'
} finally { Pop-Location }
