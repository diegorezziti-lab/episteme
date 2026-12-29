# Inicia o serviço local (somente 127.0.0.1) e abre o navegador. Não acessa a internet.
# 0.4.2: executa "python -m episteme" com o Python assinado do ambiente; nenhuma falha fecha a janela sem explicação.
. "$PSScriptRoot\comum.ps1"
try { $Host.UI.RawUI.WindowTitle = 'Episteme — serviço local (feche esta janela ou use "Encerrar" na interface)' } catch { }

function Avisar-Falha([string]$texto) {
    # O atalho abre esta janela minimizada: além do texto, mostra uma caixa de mensagem visível.
    Write-Host ''
    Write-Host $texto -ForegroundColor Yellow
    if (-not $SemPausa) {
        try {
            Add-Type -AssemblyName System.Windows.Forms -ErrorAction Stop
            [System.Windows.Forms.MessageBox]::Show($texto, 'Episteme não iniciou', 'OK', 'Warning') | Out-Null
        } catch { }
    }
    Pausar
}

if (-not (Test-Path $PythonVenv)) {
    Registrar 'ambiente Python ausente'
    Avisar-Falha 'O Episteme ainda não foi instalado nesta pasta (ambiente Python ausente). Execute scripts\instalar.cmd primeiro.'
    exit 1
}
$r = Executar-Episteme (@('iniciar') + $args)
if ($r.Falha) {
    Explicar-Bloqueio $PythonVenv $r.Falha
    Avisar-Falha ("O Episteme não iniciou: o Windows não permitiu executar o Python do ambiente.`n`n" +
        "Veja as instruções nesta janela ou execute scripts\diagnosticar.cmd. Registro: registro-scripts.txt na pasta do programa.")
    exit 1
}
if ($r.Codigo -ne 0) {
    Avisar-Falha "O Episteme terminou com erro (código $($r.Codigo)). Veja a mensagem acima nesta janela. Registro: registro-scripts.txt na pasta do programa."
}
exit $r.Codigo
