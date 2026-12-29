# Encerra o serviço local do Episteme, se estiver em execução.
. "$PSScriptRoot\comum.ps1"
if (-not (Test-Path $PythonVenv)) { Write-Host 'Episteme não instalado nesta pasta.'; exit 0 }
$r = Executar-Episteme @('encerrar')
if ($r.Falha) { Explicar-Bloqueio $PythonVenv $r.Falha; exit 1 }
exit $r.Codigo
