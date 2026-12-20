"""SIS-001: verificação, extração e conferência de pacotes de atualização locais."""

from __future__ import annotations

import hashlib
import json
import zipfile

import pytest

from episteme.servicos import atualizacao
from episteme.servicos.erros import ErroEpisteme


def _pacote(tmp_path, versao="9.0.0", alterar=None, extra=None, manifesto_extra=None, nome_zip=None):
    arquivos = {o: f"conteudo {o}".encode() for o in atualizacao.OBRIGATORIOS if o != "MANIFESTO.json"}
    arquivos["backend/episteme/__init__.py"] = f'"""x"""\n__version__ = "{versao}"\n'.encode()
    manifesto = {"produto": "Episteme", "versao": versao, "revisao_esquema": "0003",
                 "arquivos": {k: hashlib.sha256(v).hexdigest() for k, v in arquivos.items()}}
    manifesto.update(manifesto_extra or {})
    if alterar:
        arquivos[alterar] = b"adulterado"
    z = tmp_path / (nome_zip or f"Episteme-v{versao}.zip")
    raiz = f"Episteme-v{versao}"
    with zipfile.ZipFile(z, "w") as zf:
        for k, v in arquivos.items():
            zf.writestr(f"{raiz}/{k}", v)
        zf.writestr(f"{raiz}/MANIFESTO.json", json.dumps(manifesto))
        for nome, conteudo in (extra or {}).items():
            zf.writestr(nome, conteudo)
    return z


def test_pacote_valido_e_aceito(tmp_path):
    info = atualizacao.verificar_pacote(_pacote(tmp_path), "0.2.1")
    assert info["versao"] == "9.0.0" and info["arquivos"] == len(atualizacao.OBRIGATORIOS) - 1
    assert len(info["sha256_pacote"]) == 64


@pytest.mark.parametrize(
    ("kw", "trecho"),
    [
        ({"alterar": "backend/uv.lock"}, "alterado ou corrompido"),
        ({"extra": {"Episteme-v9.0.0/virus.exe": b"x"}}, "fora do manifesto"),
        ({"extra": {"Episteme-v9.0.0/../fora.txt": b"x"}}, "caminhos inválidos"),
        ({"extra": {"outra/pasta.txt": b"x"}}, "mais de uma pasta raiz"),
        ({"manifesto_extra": {"produto": "Outro"}}, "não identifica o Episteme"),
        ({"manifesto_extra": {"versao": "9.9.9"}}, "não corresponde ao nome da pasta"),
    ],
)
def test_pacotes_invalidos_sao_recusados(tmp_path, kw, trecho):
    with pytest.raises(ErroEpisteme) as e:
        atualizacao.verificar_pacote(_pacote(tmp_path, **kw), "0.2.1")
    assert trecho in e.value.mensagem


def test_versao_igual_ou_anterior_e_recusada(tmp_path):
    with pytest.raises(ErroEpisteme, match="mais nova"):
        atualizacao.verificar_pacote(_pacote(tmp_path, versao="0.2.1"), "0.2.1")
    with pytest.raises(ErroEpisteme, match="mais nova"):
        atualizacao.verificar_pacote(_pacote(tmp_path, versao="0.1.0"), "0.2.1")


def test_arquivo_que_nao_e_zip(tmp_path):
    f = tmp_path / "Episteme-v9.0.0.zip"
    f.write_bytes(b"isto nao e zip")
    with pytest.raises(ErroEpisteme, match="não é um pacote ZIP"):
        atualizacao.verificar_pacote(f, "0.2.1")


def test_extracao_em_pasta_versionada_sem_sobrescrever(tmp_path):
    z = _pacote(tmp_path)
    destino = tmp_path / "programa"
    pasta = atualizacao.extrair(z, destino, "0.2.1")
    assert pasta == destino / "Episteme-v9.0.0"
    assert (pasta / "MANIFESTO.json").exists() and (pasta / "backend/uv.lock").exists()
    assert not [p for p in destino.iterdir() if p.name.startswith(".extraindo")]
    with pytest.raises(ErroEpisteme, match="já existe"):
        atualizacao.extrair(z, destino, "0.2.1")


def test_conferencia_inicia_o_servico_real_e_migra(raiz, monkeypatch):
    # pasta de dados vazia: a conferência cria o banco, aplica as migrações e encerra o serviço
    r = atualizacao.conferir(prazo=60)
    from episteme import __version__

    assert r["versao"] == __version__ and r["revisao_esquema"] == "0008" and r["fts5"] is True
    assert not (raiz / "execucao" / "instancia.json").exists()


def test_cli_verificar(tmp_path, capsys):
    from episteme.principal import main

    assert main(["atualizacao", "verificar", str(_pacote(tmp_path))]) == 0
    assert json.loads(capsys.readouterr().out)["versao"] == "9.0.0"
    assert main(["atualizacao", "verificar", str(_pacote(tmp_path, alterar="backend/uv.lock", nome_zip="b.zip"))]) == 1
