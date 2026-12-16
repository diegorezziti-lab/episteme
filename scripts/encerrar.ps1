# Encerra o serviço local do Episteme, se estiver em execução.
. "$PSScriptRoot\comum.ps1"
if (-not (Test-Path $ExeEpisteme)) { Write-Host 'Episteme não instalado.'; exit 0 }
& $ExeEpisteme encerrar
