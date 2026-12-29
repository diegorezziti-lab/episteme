"""Scripts do Windows (PROMPT 007-A): falhas de inicialização simuladas, sem variáveis não definidas,
terminal com explicação, registro sem dados pessoais. Executa com o PowerShell disponível (pwsh no Linux,
powershell.exe no Windows). Os testes com processos falsos usam scripts de shell e rodam só fora do Windows."""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPTS = RAIZ / "scripts"
PS = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PS is None, reason="PowerShell indisponível")
so_unix = pytest.mark.skipif(os.name == "nt", reason="processos falsos são scripts de shell")
ERROS_ESTRITOS = ("VariableIsUndefined", "has not been set", "não foi definida", "PropertyNotFoundStrict")


def _ps(arquivo: Path, *args: str, env: dict | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    e = {**os.environ, "EPISTEME_SEM_PAUSA": "1", **(env or {})}
    return subprocess.run([PS, "-NoProfile", "-NonInteractive", "-File", str(arquivo), *args],
                          capture_output=True, text=True, timeout=120, env=e, cwd=cwd)


def _instalacao_falsa(tmp_path: Path, python: str | None) -> Path:
    """Cópia dos scripts numa pasta de programa falsa; ``python`` é o conteúdo do interpretador falso."""
    raiz = tmp_path / "Episteme-v0.4.2"
    shutil.copytree(SCRIPTS, raiz / "scripts")
    (raiz / "backend" / "episteme").mkdir(parents=True)
    (raiz / "backend" / "episteme" / "__init__.py").write_text('__version__ = "0.4.2"\n')
    if python is not None:
        b = raiz / "backend" / ".venv" / "bin"
        b.mkdir(parents=True)
        (b / "python").write_text(python)
    return raiz


def _executavel(p: Path) -> None:
    p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def test_todos_os_scripts_sem_erro_de_sintaxe():
    for f in sorted(SCRIPTS.glob("*.ps1")):
        cmd = (f"$e=$null; [System.Management.Automation.Language.Parser]::ParseFile('{f}',[ref]$null,[ref]$e) | Out-Null;"
               " if ($e) { $e | % { $_.ToString() }; exit 1 }")
        r = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, (f.name, r.stdout, r.stderr)


def test_nenhum_script_usa_os_lancadores_gerados_na_instalacao():
    for f in SCRIPTS.glob("*.ps1"):
        t = f.read_text(encoding="utf-8-sig")
        if f.name != "diagnosticar.ps1":  # o diagnóstico só LÊ a assinatura do lançador antigo
            assert "episteme.exe'" not in t and "ExeEpisteme" not in t, f.name
        assert "uv run" not in t, f.name  # "uv run pytest" usaria o pytest.exe sem assinatura
    assert "[project.scripts]\n" not in (RAIZ / "backend" / "pyproject.toml").read_text()
    assert (SCRIPTS / "diagnosticar.cmd").exists()


def test_mensagem_de_bloqueio_orienta_sem_desativar_protecao(tmp_path):
    t = tmp_path / "t.ps1"
    t.write_text(f'. "{SCRIPTS / "comum.ps1"}"\n'
                 "Explicar-Bloqueio 'C:\\x\\python.exe' 'Program python.exe failed to run: An Application Control policy has blocked this file'\n",
                 encoding="utf-8-sig")
    r = _ps(t)
    assert "Controle Inteligente de Aplicativos" in r.stdout and "winget install --id Python.Python.3.14" in r.stdout
    assert "NÃO desative" in r.stdout


@so_unix
def test_iniciar_sem_ambiente_explica_e_sai_com_erro(tmp_path):
    raiz = _instalacao_falsa(tmp_path, None)
    r = _ps(raiz / "scripts" / "iniciar.ps1")
    assert r.returncode == 1
    assert "ainda não foi instalado" in r.stdout
    assert not any(x in r.stdout + r.stderr for x in ERROS_ESTRITOS)


@so_unix
def test_iniciar_com_python_que_nao_executa_trata_a_falha(tmp_path):
    """Simula o bloqueio: o arquivo existe mas o sistema se recusa a executá-lo (sem permissão de execução).
    Antes da 0.4.2, ler $LASTEXITCODE depois disso derrubava o script e fechava a janela."""
    raiz = _instalacao_falsa(tmp_path, "#!/bin/sh\nexit 0\n")  # sem permissão de execução
    r = _ps(raiz / "scripts" / "iniciar.ps1", env={"USERNAME": "pesquisadorx"})
    saida = r.stdout + r.stderr
    assert r.returncode == 1, saida
    assert "O Episteme não iniciou" in saida
    assert not any(x in saida for x in ERROS_ESTRITOS), saida
    reg = (raiz / "registro-scripts.txt").read_text(encoding="utf-8-sig")
    assert "processo não iniciou" in reg and "[iniciar.ps1]" in reg


@so_unix
def test_iniciar_repassa_codigo_de_saida_e_usa_python_m_episteme(tmp_path):
    raiz = _instalacao_falsa(tmp_path, '#!/bin/sh\necho "$@" > "$(dirname "$0")/args.txt"\nexit 3\n')
    _executavel(raiz / "backend" / ".venv" / "bin" / "python")
    r = _ps(raiz / "scripts" / "iniciar.ps1")
    assert r.returncode == 3, r.stdout + r.stderr
    assert "código 3" in r.stdout
    assert (raiz / "backend" / ".venv" / "bin" / "args.txt").read_text().split() == ["-m", "episteme", "iniciar"]


@so_unix
def test_encerrar_com_falha_de_execucao_nao_quebra(tmp_path):
    raiz = _instalacao_falsa(tmp_path, "#!/bin/sh\nexit 0\n")
    r = _ps(raiz / "scripts" / "encerrar.ps1")
    assert r.returncode == 1 and not any(x in r.stdout + r.stderr for x in ERROS_ESTRITOS)


@so_unix
def test_registro_oculta_pasta_pessoal_e_usuario(tmp_path):
    raiz = _instalacao_falsa(tmp_path, None)
    t = raiz / "scripts" / "t.ps1"
    t.write_text('. "$PSScriptRoot\\comum.ps1"\nRegistrar "falha em $env:USERPROFILE\\x de $env:USERNAME"\n', encoding="utf-8-sig")
    _ps(t, env={"USERPROFILE": "/home/fulano", "USERNAME": "fulano"})
    reg = (raiz / "registro-scripts.txt").read_text(encoding="utf-8-sig")
    assert "fulano" not in reg and "%USERPROFILE%" in reg


@so_unix
def test_instalar_recusa_concluir_sem_python(tmp_path):
    """Sem nenhum Python 3.14 encontrado, a instalação para com orientação (não declara sucesso)."""
    raiz = _instalacao_falsa(tmp_path, None)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    uv = fake_bin / "uv"
    uv.write_text("#!/bin/sh\n[ \"$1\" = \"--version\" ] && echo 'uv 0.0-teste' && exit 0\nexit 2\n")
    _executavel(uv)
    r = _ps(raiz / "scripts" / "instalar.ps1", env={"PATH": f"{fake_bin}:/usr/bin:/bin", "LOCALAPPDATA": str(tmp_path / "la")})
    saida = r.stdout + r.stderr
    assert r.returncode == 1, saida
    assert "Python.Python.3.14" in saida and "Instalação concluída" not in saida
    assert not any(x in saida for x in ERROS_ESTRITOS), saida


# ------------------------------------------------------------------ 0.4.3 (PROMPT 008, §3)
@so_unix
def test_caminhos_com_espacos_e_acentos(tmp_path):
    """Pasta do programa e argumentos com espaços e acentos chegam intactos ao Python (sem quebra nem troca de caracteres)."""
    base = tmp_path / "Meus Documentos" / "Pesquisa de Ação"
    base.mkdir(parents=True)
    raiz = _instalacao_falsa(base, '#!/bin/sh\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$(dirname "$0")/args.txt"\nexit 0\n')
    _executavel(raiz / "backend" / ".venv" / "bin" / "python")
    r = _ps(raiz / "scripts" / "iniciar.ps1", "--porta", "8799")
    assert r.returncode == 0, r.stdout + r.stderr
    args = (raiz / "backend" / ".venv" / "bin" / "args.txt").read_text(encoding="utf-8").splitlines()
    assert args == ["-m", "episteme", "iniciar", "--porta", "8799"]
    t = raiz / "scripts" / "t.ps1"
    t.write_text('. "$PSScriptRoot\\comum.ps1"\n$r = Executar-Episteme @(\'backup\', \'C:\\Usuários\\Maria José\\cópia de segurança.zip\') -Capturar\n'
                 'exit $r.Codigo\n', encoding="utf-8-sig")
    r = _ps(t)
    assert r.returncode == 0, r.stdout + r.stderr
    args = (raiz / "backend" / ".venv" / "bin" / "args.txt").read_text(encoding="utf-8").splitlines()
    assert args == ["-m", "episteme", "backup", "C:\\Usuários\\Maria José\\cópia de segurança.zip"]
    reg = (raiz / "registro-scripts.txt").read_text(encoding="utf-8-sig") if (raiz / "registro-scripts.txt").exists() else ""
    assert "\ufffd" not in reg


def test_nenhum_script_exige_administrador():
    """Instalação e uso por usuário comum: nada pede elevação nem grava fora do perfil do usuário."""
    for f in list(SCRIPTS.glob("*.ps1")) + list(SCRIPTS.glob("*.cmd")):
        t = f.read_text(encoding="utf-8-sig", errors="replace")
        assert "RunAsAdministrator" not in t and "-Verb RunAs" not in t and "runas " not in t.lower(), f.name
        assert "HKLM:" not in t.replace("HKLM:\\SYSTEM\\CurrentControlSet\\Control\\CI\\Policy", ""), f.name  # só leitura do estado do SAC
        assert "ProgramData" not in t, f.name
