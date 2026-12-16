# Inicia o serviço local (somente 127.0.0.1) e abre o navegador. Não acessa a internet.
. "$PSScriptRoot\comum.ps1"
$Host.UI.RawUI.WindowTitle = 'Episteme — serviço local (feche esta janela ou use "Encerrar" na interface)'
if (-not (Test-Path $ExeEpisteme)) {
    Write-Host 'O Episteme ainda não foi instalado. Execute scripts\instalar.cmd primeiro.' -ForegroundColor Yellow
    Read-Host 'Pressione Enter para sair'
    exit 1
}
& $ExeEpisteme iniciar
$codigo = $LASTEXITCODE
if ($codigo -ne 0) {
    Write-Host ''
    Write-Host "O Episteme terminou com erro (código $codigo). Veja a mensagem acima." -ForegroundColor Yellow
    Read-Host 'Pressione Enter para fechar'
}
exit $codigo
