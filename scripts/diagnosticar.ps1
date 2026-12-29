# Diagnóstico SOMENTE LEITURA da compatibilidade com o Controle Inteligente de Aplicativos (Smart App Control).
# Não altera nada no sistema, não desativa proteções e não acessa a internet. Grava diagnostico-windows.txt
# na pasta do programa, sem o nome do usuário. Útil para comparar a pasta da v0.4.0 com a da v0.4.1.
. "$PSScriptRoot\comum.ps1"
$saida = New-Object System.Collections.Generic.List[string]
function L([string]$t = '') { $saida.Add((Ocultar-Pessoal $t)); Write-Host (Ocultar-Pessoal $t) }

function Hash([string]$p) { try { (Get-FileHash -LiteralPath $p -Algorithm SHA256 -ErrorAction Stop).Hash.Substring(0, 16) } catch { '-' } }
function Arquivo([string]$rotulo, [string]$p) {
    if (-not $p -or -not (Test-Path -LiteralPath $p)) { L "  $rotulo : ausente"; return }
    $a = Assinatura $p
    $i = Get-Item -LiteralPath $p
    L ("  {0} : {1}" -f $rotulo, $p)
    L ("      assinatura: {0} {1} | SHA-256 (início): {2} | {3} bytes | modificado {4:yyyy-MM-dd HH:mm}" -f $a.Status, $a.Assinante, (Hash $p), $i.Length, $i.LastWriteTime)
}

L "Episteme — diagnóstico do Windows ($(Get-Date -Format 'yyyy-MM-dd HH:mm'))"
try { $so = Get-CimInstance Win32_OperatingSystem; L "Sistema: $($so.Caption) $($so.Version) (build $($so.BuildNumber))" } catch { L 'Sistema: indisponível' }
L "Controle Inteligente de Aplicativos: $(Estado-SmartAppControl)  (0/desativado, 1/ativado, 2/avaliação)"
L ''
L 'Gerenciador uv:'
$uv = Get-Command uv -ErrorAction SilentlyContinue
if ($uv) { Arquivo 'uv.exe' $uv.Source; $r = Executar $uv.Source @('--version') -Capturar; L "  versão: $($r.Saida.Trim()) $($r.Falha)" } else { L '  não encontrado' }
L ''
L 'Pythons 3.14 encontrados:'
foreach ($p in @(Candidatos-Python314)) { Arquivo 'python' $p }

# Pastas do programa: esta, as instaladas pelo atualizador e pastas irmãs Episteme-v* (ex.: Downloads)
$pastas = New-Object System.Collections.Generic.List[string]
$pastas.Add($Raiz)
foreach ($b in @((Join-Path $env:LOCALAPPDATA 'Episteme\programa'), (Split-Path -Parent $Raiz), (Split-Path -Parent (Split-Path -Parent $Raiz)))) {
    if ($b -and (Test-Path $b)) {
        Get-ChildItem -Path $b -Directory -Filter 'Episteme-v*' -ErrorAction SilentlyContinue | ForEach-Object {
            foreach ($cand in @($_.FullName, (Join-Path $_.FullName $_.Name))) {
                if (Test-Path (Join-Path $cand 'backend\episteme\__init__.py')) { $pastas.Add($cand) }
            }
        }
    }
}
foreach ($pasta in ($pastas | Select-Object -Unique)) {
    L ''
    $ver = (Select-String -Path (Join-Path $pasta 'backend\episteme\__init__.py') -Pattern '__version__\s*=\s*"([^"]+)"' -ErrorAction SilentlyContinue | Select-Object -First 1)
    L "Pasta do programa: $pasta  (versão $(if ($ver) { $ver.Matches[0].Groups[1].Value } else { '?' }))"
    $venv = Join-Path $pasta 'backend\.venv'
    $cfg = Join-Path $venv 'pyvenv.cfg'
    if (Test-Path $cfg) {
        Get-Content $cfg | Where-Object { $_ -match '^(home|version|version_info|uv)\s*=' } | ForEach-Object { L "  pyvenv.cfg: $_" }
        $home_ = ((Get-Content $cfg | Where-Object { $_ -match '^\s*home\s*=' } | Select-Object -First 1) -replace '^\s*home\s*=\s*', '').Trim()
        if ($home_) { Arquivo 'Python de origem' (Join-Path $home_ 'python.exe') }
    } else { L '  ambiente Python ausente' }
    Arquivo 'python.exe do ambiente' (Join-Path $venv 'Scripts\python.exe')
    Arquivo 'episteme.exe (lançador gerado pelo uv; não é mais usado a partir da 0.4.2)' (Join-Path $venv 'Scripts\episteme.exe')
}

L ''
L 'Eventos de integridade de código dos últimos 60 dias (3076 = seria bloqueado, modo de avaliação; 3077 = bloqueado; 3033 = assinatura insuficiente):'
try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-CodeIntegrity/Operational'; Id = 3033, 3076, 3077; StartTime = (Get-Date).AddDays(-60) } -ErrorAction Stop |
        Where-Object { $_.Message -match 'Episteme|python|\\uv\\|\.venv' } | Select-Object -First 40
    if (-not $ev) { L '  nenhum evento relacionado' }
    foreach ($e in $ev) {
        $arq = if ($e.Message -match '(?i)([A-Z]:\\[^\r\n"]+?\.(exe|dll|pyd))') { $matches[1] } else { ($e.Message -split "`n")[0] }
        L ("  {0:yyyy-MM-dd HH:mm} evento {1}: {2}" -f $e.TimeCreated, $e.Id, $arq)
    }
} catch { L "  não foi possível ler o registro de eventos ($($_.Exception.Message)). Pode ser preciso abrir o PowerShell como administrador só para esta leitura." }

$arqDiag = Join-Path $Raiz 'diagnostico-windows.txt'
$saida | Set-Content -Path $arqDiag -Encoding UTF8
Write-Host ''
Write-Host "Relatório gravado em: $arqDiag" -ForegroundColor Green
Pausar
