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
Push-Location $Backend
try {
    Escrever-Titulo 'Modelos disponíveis'
    uv run --frozen --no-dev --extra semantica python -m episteme.instalar_modelo --listar
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências opcionais (uv).' }
    Escrever-Titulo "Instalação do modelo $Modelo"
    if ($DePasta) {
        uv run --frozen --no-dev --extra semantica python -m episteme.instalar_modelo $Modelo --de-pasta $DePasta
    } else {
        uv run --frozen --no-dev --extra semantica python -m episteme.instalar_modelo $Modelo
    }
    if ($LASTEXITCODE -ne 0) { throw 'O modelo não foi instalado.' }
    Escrever-Titulo 'Concluído'
    Write-Host 'Feche e abra o Episteme e ative em Configurações > Desempenho e busca semântica.'
} finally { Pop-Location }
