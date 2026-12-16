# Cria (ou recria) o atalho "Episteme" na área de trabalho do usuário.
. "$PSScriptRoot\comum.ps1"
$areaDeTrabalho = [Environment]::GetFolderPath('Desktop')
$caminho = Join-Path $areaDeTrabalho 'Episteme.lnk'
$shell = New-Object -ComObject WScript.Shell
$atalho = $shell.CreateShortcut($caminho)
$atalho.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$atalho.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Minimized -File `"$PSScriptRoot\iniciar.ps1`""
$atalho.WorkingDirectory = $Raiz
$atalho.IconLocation = (Join-Path $PSScriptRoot 'recursos\episteme.ico') + ',0'
$atalho.Description = 'Episteme — estação de trabalho científica local'
$atalho.WindowStyle = 7  # minimizada
$atalho.Save()
Write-Host "Atalho criado: $caminho"
