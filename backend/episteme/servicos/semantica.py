"""Busca semântica local OPCIONAL (PROMPT 006-C, §§7–12).

Camada de recuperação: nada aqui é dado científico. Tudo é reconstruível a partir das páginas.

- Modelo: arquivos ONNX + tokenizador instalados EXPLICITAMENTE pelo pesquisador
  (``python -m episteme.instalar_modelo``), com revisão fixa e SHA-256 verificado. Nada é baixado
  automaticamente; sem o modelo, ou sem as dependências opcionais (onnxruntime, tokenizers, numpy),
  os mecanismos ``semantico`` e ``hibrido`` ficam indisponíveis e a busca lexical continua igual.
- Segmentação: janelas de palavras dentro da página, terminadas em fim de frase quando possível,
  com sobreposição; e um segmento "ponte" quando a frase continua na página seguinte. Cada segmento
  guarda página inicial/final e posições de caractere no texto da página: o trecho mostrado é
  sempre recortado do texto da página (nunca texto gerado) e conferido por um resumo (hash).
- Vetores: arquivo binário int8 (uma linha por segmento, acrescentado ao final) + SQLite com os
  metadados, em ``<pasta de dados>/indices/semantico/<modelo>/``. Lido por mapeamento de memória:
  o índice não é carregado inteiro. Busca exata (força bruta em blocos) com filtro de escopo.
- Indexação: em segundo plano, um documento por vez, em lotes pequenos; pausar/cancelar/retomar
  persistentes; retoma do último lote gravado; erros por documento; cede a vez às ações do
  pesquisador e, por padrão, não roda junto com o OCR nem com a indexação de texto.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from episteme.config import Configuracao
from episteme.servicos import recuperacao
from episteme.servicos.consulta_booleana import analisar
from episteme.servicos.erros import ErroEpisteme
from episteme.servicos.recuperacao import (
    ConsultaPreparada,
    PaginaEncontrada,
    RespostaMecanismo,
)

log = logging.getLogger("episteme.semantica")

ARQUIVO_MANIFESTO = "episteme-modelo.json"

# Configuração de segmentação (gravada no índice e em cada execução; mudar exige reconstruir)
SEGMENTACAO = {"versao": 1, "palavras_alvo": 110, "palavras_max": 160, "sobreposicao": 25, "ponte_palavras": 50, "minimo_palavras": 8}

# Perfis de desempenho: parâmetros REAIS usados pelo indexador e pelo modelo
PERFIS = {
    "economico": {"rotulo": "Econômico", "threads": 2, "lote": 8, "pausa_lote_s": 0.25,
                  "descricao": "2 núcleos, lotes de 8 trechos e pausa entre lotes. Indexa devagar; deixa o computador livre."},
    "equilibrado": {"rotulo": "Equilibrado", "threads": 4, "lote": 16, "pausa_lote_s": 0.05,
                    "descricao": "4 núcleos e lotes de 16 trechos. Padrão."},
    "alto": {"rotulo": "Alto desempenho", "threads": max(4, min(8, (os.cpu_count() or 8))), "lote": 32, "pausa_lote_s": 0.0,
             "descricao": "Até 8 núcleos e lotes de 32 trechos. Mais rápido; o computador fica mais ocupado."},
}

PADROES = {"ativa": False, "modelo": None, "perfil": "equilibrado", "descarregar_minutos": 10, "permitir_simultaneo": False}

K_PADRAO = 200  # trechos mais próximos devolvidos pela busca semântica (limite operacional declarado)
K_MAXIMO = 2000
RRF_K = 60  # constante da fusão por posição recíproca (Cormack, Clarke e Büttcher, 2009)

# Catálogo de modelos avaliados (§7). Revisão e SHA-256 fixos: o instalador recusa arquivos diferentes.
# Os valores são preenchidos a partir das fontes oficiais (Hugging Face) e conferidos na avaliação.
_E5 = {"repositorio": "intfloat/multilingual-e5-small", "revisao": "614241f622f53c4eeff9890bdc4f31cfecc418b3", "licenca": "MIT",
       "url_licenca": "https://huggingface.co/intfloat/multilingual-e5-small", "dimensao": 384, "max_tokens": 512,
       "prefixo_consulta": "query: ", "prefixo_passagem": "passage: ", "token_pad": "<pad>", "pooling": "media"}
_MINILM = {"repositorio": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "revisao": "e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
           "licenca": "Apache-2.0", "url_licenca": "https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
           "dimensao": 384, "max_tokens": 128, "prefixo_consulta": "", "prefixo_passagem": "", "token_pad": "<pad>", "pooling": "media"}
_TOK_E5 = {"origem": "tokenizer.json", "bytes": 17082730, "sha256": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"}
_TOK_MINILM = {"origem": "tokenizer.json", "bytes": 9081518, "sha256": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"}
CATALOGO: dict[str, dict] = {
    "multilingual-e5-small": {**_E5, "nome": "multilingual-e5-small (ONNX, precisão completa)", "arquivos": {
        "model.onnx": {"origem": "onnx/model.onnx", "bytes": 470268510, "sha256": "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665"},
        "tokenizer.json": _TOK_E5}},
    # Escolhido na avaliação da 006-C (DECISIONS E66): mesma qualidade prática, ~45% menos memória e mais rápido
    "multilingual-e5-small-qint8": {**_E5, "nome": "multilingual-e5-small (ONNX quantizado int8)", "recomendado": True, "arquivos": {
        "model.onnx": {"origem": "onnx/model_qint8_avx512_vnni.onnx", "bytes": 118346824,
                       "sha256": "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88"},
        "tokenizer.json": _TOK_E5}},
    "paraphrase-multilingual-minilm-l12-v2": {**_MINILM, "nome": "paraphrase-multilingual-MiniLM-L12-v2 (ONNX, precisão completa)", "arquivos": {
        "model.onnx": {"origem": "onnx/model.onnx", "bytes": 470301610, "sha256": "10f7a088420252b26caf819236ca2c9d2987afd0fc06fec7553b542a5655a05a"},
        "tokenizer.json": _TOK_MINILM}},
    "paraphrase-multilingual-minilm-l12-v2-quint8": {**_MINILM, "nome": "paraphrase-multilingual-MiniLM-L12-v2 (ONNX quantizado uint8, AVX2)", "arquivos": {
        "model.onnx": {"origem": "onnx/model_quint8_avx2.onnx", "bytes": 118453870,
                       "sha256": "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f"},
        "tokenizer.json": _TOK_MINILM}},
}


def configuracao(cfg: Configuracao) -> dict:
    return {**PADROES, **(cfg.extras.get("semantica") or {})}


def salvar_configuracao(cfg: Configuracao, **mudancas) -> dict:
    atual = configuracao(cfg)
    atual.update({k: v for k, v in mudancas.items() if k in PADROES})
    cfg.extras["semantica"] = atual
    cfg.salvar()
    return atual


def dependencias() -> tuple[bool, str | None]:
    try:
        import numpy  # noqa: F401 (verifica se o extra opcional está instalado)
        import onnxruntime  # noqa: F401 (verifica se o extra opcional está instalado)
        import tokenizers  # noqa: F401 (verifica se o extra opcional está instalado)
    except ImportError as exc:
        return False, f"dependências opcionais não instaladas ({exc.name})"
    return True, None


def pasta_modelos(cfg: Configuracao) -> Path:
    return cfg.raiz / "modelos"


def pasta_modelo(cfg: Configuracao, modelo: str | None) -> Path | None:
    env = os.environ.get("EPISTEME_MODELO_SEMANTICO")
    if env:
        return Path(env)
    return pasta_modelos(cfg) / modelo if modelo else None


def ler_manifesto(pasta: Path | None) -> dict | None:
    if pasta is None:
        return None
    try:
        return json.loads((pasta / ARQUIVO_MANIFESTO).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def problemas_instalacao(pasta: Path, man: dict) -> list[str]:
    """Conferência proporcional de uma instalação: cada arquivo do manifesto existe e tem o tamanho
    registrado. Só ``stat`` (o SHA-256 integral foi conferido na instalação e não é recalculado a cada
    consulta da interface)."""
    out = []
    for nome, a in (man.get("arquivos") or {}).items():
        arq = pasta / (a.get("destino") or nome)
        try:
            tam = arq.stat().st_size
        except OSError:
            out.append(f"arquivo ausente: {nome}")
            continue
        if a.get("bytes") is not None and tam != int(a["bytes"]):
            out.append(f"tamanho diferente do instalado: {nome} ({tam} de {a['bytes']} bytes)")
    return out


def modelos_instalados(cfg: Configuracao, incluir_incompletos: bool = False) -> list[dict]:
    """Modelos com manifesto na pasta de modelos (ou o indicado em EPISTEME_MODELO_SEMANTICO).
    Por padrão só os completos; com ``incluir_incompletos`` vêm também os de instalação incompleta,
    com ``completo`` = False e a lista de ``problemas``."""
    out = []
    env = os.environ.get("EPISTEME_MODELO_SEMANTICO")
    base = pasta_modelos(cfg)
    pastas = [Path(env)] if env else (sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")) if base.exists() else [])
    for p in pastas:
        m = ler_manifesto(p)
        if m:
            prob = problemas_instalacao(p, m)
            if prob and not incluir_incompletos:
                continue
            out.append({**m, "pasta": str(p), "completo": not prob, "problemas": prob})
    return out


def situacao_modelo(cfg: Configuracao, conf: dict, dependencias_ok: bool) -> dict:
    """Distingue modelos instalados, modelo selecionado e recurso ativado (PROMPT 007 §3).
    ``situacao``: sem_dependencias | nenhum_instalado | instalacao_incompleta | nao_selecionado |
    selecionado_ausente | pronto (o modelo a usar está definido e completo)."""
    todos = modelos_instalados(cfg, incluir_incompletos=True)
    completos = [m for m in todos if m["completo"]]
    sel = conf.get("modelo")
    env = os.environ.get("EPISTEME_MODELO_SEMANTICO")
    resumo = [{"id": m["id"], "nome": m.get("nome") or m["id"], "completo": m["completo"], "problemas": m["problemas"]} for m in todos]
    d = {"instalados": resumo, "selecionado": sel, "a_usar": None, "por_variavel_de_ambiente": bool(env)}
    if not dependencias_ok:
        d.update(situacao="sem_dependencias", mensagem="dependências opcionais não instaladas")
    elif not todos:
        d.update(situacao="nenhum_instalado", mensagem="nenhum modelo instalado")
    elif not completos:
        prob = "; ".join(f"{m['id']}: {', '.join(m['problemas'])}" for m in todos)
        d.update(situacao="instalacao_incompleta", mensagem=f"instalação incompleta ({prob}); execute de novo o procedimento de ativação")
    elif env:
        d.update(situacao="pronto", a_usar=completos[0]["id"], mensagem=None)
    elif sel:
        m = next((x for x in todos if x["id"] == sel), None)
        if m is None:
            d.update(situacao="selecionado_ausente", mensagem=f"o modelo selecionado ({sel}) não está mais instalado; escolha outro")
        elif not m["completo"]:
            d.update(situacao="instalacao_incompleta", mensagem=f"instalação incompleta do modelo selecionado ({', '.join(m['problemas'])})")
        else:
            d.update(situacao="pronto", a_usar=sel, mensagem=None)
    elif len(completos) == 1:
        # um único modelo válido: é ele que será usado (a seleção é gravada ao ativar)
        d.update(situacao="pronto", a_usar=completos[0]["id"], mensagem=None)
    else:
        d.update(situacao="nao_selecionado", mensagem="há mais de um modelo instalado; escolha qual usar")
    return d


# ----------------------------------------------------------------------------- segmentação
_PALAVRA = re.compile(r"\S+")
_FIM_FRASE = re.compile(r"[.!?;:…][\"'”»)\]]*$")


@dataclass
class Segmento:
    ordem: int
    pag_ini: int
    ini: int
    pag_fim: int
    fim: int
    texto: str

    @property
    def resumo(self) -> str:
        return resumo_texto(self.texto)


def resumo_texto(t: str) -> str:
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


def _janelas(palavras: list[re.Match], conf: dict) -> list[tuple[int, int]]:
    n = len(palavras)
    out = []
    inicio = 0
    while inicio < n:
        fim = min(inicio + conf["palavras_alvo"], n)
        while fim < n and fim - inicio < conf["palavras_max"] and not _FIM_FRASE.search(palavras[fim - 1].group()):
            fim += 1
        out.append((inicio, fim))
        if fim >= n:
            break
        inicio = max(fim - conf["sobreposicao"], inicio + 1)
    return out


def segmentar(paginas: list[tuple[int, str]], conf: dict | None = None) -> tuple[list[Segmento], list[int]]:
    """Segmentos de um documento a partir de (número da página, texto). Devolve também as páginas
    sem texto suficiente (que NÃO recebem vetor)."""
    conf = conf or SEGMENTACAO
    segs: list[Segmento] = []
    sem_texto: list[int] = []
    anterior: tuple[int, str, list[re.Match]] | None = None
    for numero, texto in paginas:
        texto = texto or ""
        palavras = list(_PALAVRA.finditer(texto))
        if len(palavras) < conf["minimo_palavras"]:
            sem_texto.append(numero)
            anterior = None
            continue
        # ponte: a frase do fim da página anterior continua nesta página
        if anterior is not None:
            n_ant, t_ant, p_ant = anterior
            if not _FIM_FRASE.search(p_ant[-1].group()):
                k = conf["ponte_palavras"]
                a = p_ant[max(0, len(p_ant) - k)].start()
                b = palavras[min(k, len(palavras)) - 1].end()
                segs.append(Segmento(len(segs), n_ant, a, numero, b, t_ant[a:] + "\n" + texto[:b]))
        for i, j in _janelas(palavras, conf):
            a, b = palavras[i].start(), palavras[j - 1].end()
            segs.append(Segmento(len(segs), numero, a, numero, b, texto[a:b]))
        anterior = (numero, texto, palavras)
    return segs, sem_texto


def texto_segmento(textos: dict[int, str], pag_ini: int, ini: int, pag_fim: int, fim: int) -> str | None:
    """Recorta o segmento do texto ATUAL das páginas (None se a página não existir mais)."""
    if pag_ini == pag_fim:
        t = textos.get(pag_ini)
        return None if t is None else t[ini:fim]
    a, b = textos.get(pag_ini), textos.get(pag_fim)
    if a is None or b is None:
        return None
    return a[ini:] + "\n" + b[:fim]


# ----------------------------------------------------------------------------- modelo (ONNX)
class Codificador:
    """Modelo de embeddings local (ONNX Runtime na CPU) e seu tokenizador."""

    def __init__(self, pasta: Path, threads: int = 4):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        self.manifesto = ler_manifesto(pasta)
        if not self.manifesto:
            raise ErroEpisteme("Modelo semântico sem manifesto de instalação. Reinstale o modelo.")
        m = self.manifesto
        self.dimensao = int(m["dimensao"])
        self.tok = Tokenizer.from_file(str(pasta / m["arquivos"]["tokenizer.json"]["destino"]))
        self.tok.enable_truncation(max_length=int(m["max_tokens"]))
        pad = self.tok.token_to_id(m.get("token_pad", "<pad>"))
        self.tok.enable_padding(pad_id=pad if pad is not None else 0, pad_token=m.get("token_pad", "<pad>"))
        so = ort.SessionOptions()
        so.intra_op_num_threads = int(threads)
        so.inter_op_num_threads = 1
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        so.log_severity_level = 3
        self.sessao = ort.InferenceSession(str(pasta / m["arquivos"]["model.onnx"]["destino"]), so, providers=["CPUExecutionProvider"])
        self.entradas = {i.name for i in self.sessao.get_inputs()}
        self.threads = threads

    @property
    def identificacao(self) -> dict:
        m = self.manifesto
        return {"modelo": m["id"], "repositorio": m.get("repositorio"), "revisao": m.get("revisao"), "dimensao": self.dimensao}

    def codificar(self, textos: list[str], tipo: str):
        """Vetores normalizados (float32), um por texto. ``tipo``: "consulta" ou "passagem"."""
        np = self.np
        prefixo = self.manifesto.get("prefixo_consulta" if tipo == "consulta" else "prefixo_passagem") or ""
        enc = self.tok.encode_batch([prefixo + t for t in textos])
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.entradas:
            feed["token_type_ids"] = np.zeros_like(ids)
        saida = self.sessao.run(None, feed)[0]
        m = mask[..., None].astype(np.float32)
        v = (saida * m).sum(axis=1) / np.maximum(m.sum(axis=1), 1e-9)
        v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
        return v.astype(np.float32)


ARQUIVO_REFERENCIA = Path(__file__).with_name("referencia_semantica.json")


def autoverificar(cod) -> dict:
    """Compara os vetores do modelo carregado NESTE processador com vetores de referência fp32 de
    frases sintéticas fixas (006-D, E77). Detecta variante quantizada que funcione mal no processador
    (por exemplo, saturação de inteiros) antes de indexar. Verificação técnica, não de qualidade."""
    try:
        ref = json.loads(ARQUIVO_REFERENCIA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"executada": False, "motivo": "arquivo de referência ausente"}
    m = getattr(cod, "manifesto", None) or {}
    vetores = ref["referencias"].get(f"{m.get('repositorio')}@{m.get('revisao')}")
    if not vetores:
        return {"executada": False, "motivo": "modelo sem vetores de referência"}
    import numpy as np

    obtidos = [cod.codificar([s["texto"]], s["tipo"])[0] for s in ref["sondas"]]
    cos = []
    for a, b in zip(obtidos, vetores, strict=True):
        b = np.asarray(b, dtype=np.float32)
        cos.append(float(np.dot(a, b) / max(float(np.linalg.norm(a) * np.linalg.norm(b)), 1e-12)))
    minimo = round(min(cos), 4)
    return {"executada": True, "cosseno_minimo": minimo, "limiar": ref["limiar_cosseno_minimo"], "sondas": len(cos),
            "aprovada": minimo >= ref["limiar_cosseno_minimo"]}


class ErroModelo(ErroEpisteme):
    """Falha do processo do modelo (não de um documento): a indexação para e espera o pesquisador."""

    status = 409


class CodificadorProcesso:
    """Mesma interface do ``Codificador``, com o modelo num processo auxiliar encerrável (E76)."""

    def __init__(self, pasta: Path, threads: int = 4, classe: str | None = None):
        import subprocess
        import sys

        from episteme.semantica_processo import _ler

        self._ler = _ler
        self.manifesto = ler_manifesto(pasta)
        if not self.manifesto:
            raise ErroEpisteme("Modelo semântico sem manifesto de instalação. Reinstale o modelo.")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        cmd = [sys.executable, "-m", "episteme.semantica_processo", str(pasta), str(int(threads))] + ([classe] if classe else [])
        self._proc = subprocess.Popen(cmd,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
        self._trava = threading.Lock()
        cab = self._receber()
        if not cab.get("ok"):
            self.encerrar()
            raise ErroModelo(f"O modelo semântico não pôde ser carregado: {cab.get('erro')}")
        self.dimensao = int(cab["dimensao"])
        self.identificacao = cab["identificacao"]
        self.autoverificacao = cab.get("autoverificacao") or {}
        self.threads = threads

    @property
    def pid(self) -> int:
        return self._proc.pid

    def _receber(self) -> dict:
        try:
            cab = self._ler(self._proc.stdout)
        except (OSError, ValueError):
            cab = None
        if cab is None:
            codigo = self._proc.poll()
            if codigo is None:
                try:
                    codigo = self._proc.wait(5)
                except Exception:
                    codigo = "desconhecido"
            raise ErroModelo(f"O processo do modelo semântico foi encerrado inesperadamente (código {codigo}). "
                             "A busca lexical e o restante do Episteme continuam funcionando.")
        return cab

    def codificar(self, textos: list[str], tipo: str):
        import struct

        import numpy as np

        with self._trava:
            if self._proc.poll() is not None:
                raise ErroModelo(f"O processo do modelo semântico não está em execução (código {self._proc.returncode}).")
            dados = json.dumps({"textos": list(textos), "tipo": tipo}, ensure_ascii=False).encode("utf-8")
            try:
                self._proc.stdin.write(struct.pack("<I", len(dados)) + dados)
                self._proc.stdin.flush()
            except OSError as exc:
                raise ErroModelo(f"O processo do modelo semântico não respondeu ({exc}).") from exc
            cab = self._receber()
            if not cab.get("ok"):
                raise ErroEpisteme(f"O modelo semântico recusou o lote: {cab.get('erro')}")
            n, d = int(cab["n"]), int(cab["d"])
            bruto = self._proc.stdout.read(n * d * 4)
            if len(bruto) < n * d * 4:
                self._receber()  # levanta ErroModelo com o código de saída
            return np.frombuffer(bruto, dtype="<f4").reshape(n, d).copy()

    def encerrar(self) -> None:
        import struct

        p = self._proc
        if p.poll() is None:
            try:
                dados = json.dumps({"comando": "encerrar"}).encode()
                p.stdin.write(struct.pack("<I", len(dados)) + dados)
                p.stdin.flush()
                p.wait(5)
            except Exception:
                p.kill()
                p.wait(5)
        for f in (p.stdin, p.stdout):
            try:
                f.close()
            except Exception:
                pass

    def __del__(self):
        try:
            self.encerrar()
        except Exception:
            pass


# ----------------------------------------------------------------------------- índice vetorial
class _Linhas(list):
    def fetchone(self):
        return self[0] if self else None

    def fetchall(self):
        return list(self)


class _ConexaoSegura:
    """Conexão SQLite compartilhada entre a thread de indexação e as requisições: cada operação
    roda sob a mesma trava (reentrante) do índice e devolve as linhas já lidas."""

    def __init__(self, con: sqlite3.Connection, trava: threading.RLock):
        self._con = con
        self._trava = trava

    def execute(self, sql: str, params=()) -> _Linhas:
        with self._trava:
            return _Linhas(self._con.execute(sql, params).fetchall())

    def executemany(self, sql: str, seq) -> None:
        with self._trava:
            self._con.executemany(sql, seq)

    def executescript(self, sql: str) -> None:
        with self._trava:
            self._con.executescript(sql)

    def close(self) -> None:
        with self._trava:
            self._con.close()


class IndiceVetorial:
    """Vetores int8 em arquivo plano + metadados em SQLite, por modelo. Reconstruível."""

    def __init__(self, pasta: Path, modelo: str, dimensao: int, revisao: str | None):
        import numpy as np

        self.np = np
        self.pasta = pasta
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.arq_vetores = pasta / "vetores.i8"
        self.dimensao = dimensao
        self._trava = threading.RLock()
        self._cache = None
        self.con = _ConexaoSegura(sqlite3.connect(pasta / "indice.db", check_same_thread=False, isolation_level=None), self._trava)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript("""
            CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT);
            CREATE TABLE IF NOT EXISTS documento (documento_id TEXT PRIMARY KEY, impressao TEXT, estado TEXT,
                segmentos_total INTEGER DEFAULT 0, segmentos_gravados INTEGER DEFAULT 0, paginas_sem_texto INTEGER DEFAULT 0,
                erro TEXT, atualizado_em REAL);
            CREATE TABLE IF NOT EXISTS segmento (linha INTEGER PRIMARY KEY, documento_id TEXT NOT NULL, ordem INTEGER,
                pag_ini INTEGER, ini INTEGER, pag_fim INTEGER, fim INTEGER, resumo TEXT, ativo INTEGER DEFAULT 1);
            CREATE INDEX IF NOT EXISTS ix_segmento_doc ON segmento(documento_id, ativo);
            CREATE TABLE IF NOT EXISTS fila (documento_id TEXT PRIMARY KEY, pedido_em REAL);
        """)
        meta = self.meta()
        if not meta:
            self._set_meta(modelo=modelo, dimensao=str(dimensao), revisao=revisao or "", segmentacao=json.dumps(SEGMENTACAO),
                           criado_em=str(time.time()), formato="int8-v1")
        elif meta.get("modelo") != modelo or int(meta.get("dimensao", 0)) != dimensao:
            raise ErroEpisteme("O índice semântico foi criado com outro modelo ou dimensão. Reconstrua o índice.")
        self._conferir_arquivo()

    def meta(self) -> dict:
        return dict(self.con.execute("SELECT chave, valor FROM meta").fetchall())

    def _set_meta(self, **kv) -> None:
        for k, v in kv.items():
            self.con.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, str(v)))

    @property
    def compativel(self) -> bool:
        m = self.meta()
        return m.get("segmentacao") == json.dumps(SEGMENTACAO)

    def linhas_arquivo(self) -> int:
        return self.arq_vetores.stat().st_size // self.dimensao if self.arq_vetores.exists() else 0

    def _conferir_arquivo(self) -> None:
        """Recuperação após interrupção: segmentos registrados além do fim do arquivo (gravação
        interrompida) são descartados e o documento volta à fila do ponto em que estava."""
        n = self.linhas_arquivo()
        docs = [r[0] for r in self.con.execute("SELECT DISTINCT documento_id FROM segmento WHERE linha >= ?", (n,))]
        if docs:
            self.con.execute("DELETE FROM segmento WHERE linha >= ?", (n,))
            for d in docs:
                g = self.con.execute("SELECT COUNT(*) FROM segmento WHERE documento_id = ? AND ativo = 1", (d,)).fetchone()[0]
                self.con.execute("UPDATE documento SET estado = 'pendente', segmentos_gravados = ? WHERE documento_id = ?", (g, d))
                self.con.execute("INSERT OR IGNORE INTO fila VALUES (?, ?)", (d, time.time()))
        self.con.execute("UPDATE documento SET estado = 'pendente' WHERE estado = 'processando'")

    def fechar(self) -> None:
        with self._trava:
            self.con.close()

    # ---- escrita
    def acrescentar(self, documento_id: str, segs: list[Segmento], vetores) -> None:
        np = self.np
        q = np.clip(np.rint(vetores * 127.0), -127, 127).astype(np.int8)
        with self._trava:
            inicio = self.linhas_arquivo()
            with open(self.arq_vetores, "ab") as f:
                f.write(q.tobytes())
                f.flush()
                os.fsync(f.fileno())
            self.con.execute("BEGIN")
            self.con.executemany(
                "INSERT INTO segmento (linha, documento_id, ordem, pag_ini, ini, pag_fim, fim, resumo, ativo) VALUES (?,?,?,?,?,?,?,?,1)",
                [(inicio + i, documento_id, sg.ordem, sg.pag_ini, sg.ini, sg.pag_fim, sg.fim, sg.resumo) for i, sg in enumerate(segs)])
            self.con.execute("UPDATE documento SET segmentos_gravados = segmentos_gravados + ?, atualizado_em = ? WHERE documento_id = ?",
                             (len(segs), time.time(), documento_id))
            self.con.execute("COMMIT")
            self._cache = None

    def desativar_documento(self, documento_id: str) -> None:
        with self._trava:
            self.con.execute("UPDATE segmento SET ativo = 0 WHERE documento_id = ?", (documento_id,))
            self.con.execute("DELETE FROM documento WHERE documento_id = ?", (documento_id,))
            self._cache = None

    # ---- leitura
    def _mapa(self):
        """Linhas ativas e o documento de cada uma (cache em memória: ~12 bytes por segmento)."""
        np = self.np
        with self._trava:
            if self._cache is None:
                docs: dict[str, int] = {}
                linhas, idx = [], []
                for linha, did in self.con.execute(
                        "SELECT s.linha, s.documento_id FROM segmento s JOIN documento d ON d.documento_id = s.documento_id "
                        "WHERE s.ativo = 1 AND d.estado = 'concluido' ORDER BY s.linha"):
                    linhas.append(linha)
                    idx.append(docs.setdefault(did, len(docs)))
                self._cache = (np.array(linhas, dtype=np.int64), np.array(idx, dtype=np.int32), docs)
            return self._cache

    def buscar(self, consulta, escopo_ids: list[str], k: int) -> list[tuple[int, float]]:
        """Os ``k`` segmentos mais próximos (linha, similaridade de cosseno aproximada), em ordem
        decrescente; empate desfeito pela linha (reprodutível)."""
        np = self.np
        linhas, idx, docs = self._mapa()
        if not len(linhas):
            return []
        alvo = np.array([docs[d] for d in escopo_ids if d in docs], dtype=np.int32)
        if not len(alvo):
            return []
        sel = linhas[np.isin(idx, alvo)] if len(alvo) < len(docs) else linhas
        mm = np.memmap(self.arq_vetores, dtype=np.int8, mode="r").reshape(-1, self.dimensao)
        q = consulta.astype(np.float32) / 127.0
        melhores_l, melhores_s = np.empty(0, np.int64), np.empty(0, np.float32)
        bloco = 32768
        for i in range(0, len(sel), bloco):
            ls = sel[i:i + bloco]
            sc = mm[ls].astype(np.float32) @ q
            if len(sc) > k:
                p = np.argpartition(-sc, k - 1)[:k]
                ls, sc = ls[p], sc[p]
            melhores_l = np.concatenate([melhores_l, ls])
            melhores_s = np.concatenate([melhores_s, sc])
            if len(melhores_s) > 4 * k:
                p = np.argpartition(-melhores_s, k - 1)[:k]
                melhores_l, melhores_s = melhores_l[p], melhores_s[p]
        ordem = np.lexsort((melhores_l, -np.round(melhores_s, 6)))[:k]
        del mm
        return [(int(melhores_l[j]), float(melhores_s[j])) for j in ordem]

    def segmentos(self, linhas: list[int]) -> dict[int, tuple]:
        out = {}
        for i in range(0, len(linhas), 900):
            lote = linhas[i:i + 900]
            q = ",".join("?" * len(lote))
            for r in self.con.execute(f"SELECT linha, documento_id, pag_ini, ini, pag_fim, fim, resumo FROM segmento WHERE linha IN ({q})", lote):
                out[r[0]] = r[1:]
        return out

    def estados(self, ids: list[str] | None = None) -> dict[str, str]:
        if ids is None:
            return dict(self.con.execute("SELECT documento_id, estado FROM documento").fetchall())
        out = {}
        for i in range(0, len(ids), 900):
            lote = ids[i:i + 900]
            out.update(self.con.execute(f"SELECT documento_id, estado FROM documento WHERE documento_id IN ({','.join('?' * len(lote))})",
                                        lote).fetchall())
        return out

    def estatisticas(self) -> dict:
        c = self.con
        por = dict(c.execute("SELECT estado, COUNT(*) FROM documento GROUP BY estado").fetchall())
        seg = c.execute("SELECT COALESCE(SUM(ativo), 0), COUNT(*) FROM segmento").fetchone()
        tam_v = self.arq_vetores.stat().st_size if self.arq_vetores.exists() else 0
        tam_db = sum(p.stat().st_size for p in self.pasta.glob("indice.db*"))
        return {"documentos": por, "segmentos_ativos": int(seg[0]), "segmentos_inativos": int(seg[1] - seg[0]),
                "fila": c.execute("SELECT COUNT(*) FROM fila").fetchone()[0], "bytes_vetores": tam_v, "bytes_metadados": tam_db,
                "bytes_por_segmento": round((tam_v + tam_db) / seg[1], 1) if seg[1] else None,
                "segmentacao": json.loads(self.meta().get("segmentacao") or "{}"), "compativel": self.compativel}


# ----------------------------------------------------------------------------- serviço
class ServicoSemantico:
    """Estado da busca semântica no aplicativo (contexto ``ctx`` dos mecanismos)."""

    def __init__(self, cfg: Configuracao, engine: Engine, prioridade=None, ocupado_externo: Callable[[], str | None] | None = None,
                 fabrica_codificador: Callable[[Path, int], Any] | None = None):
        self.cfg = cfg
        self.engine = engine
        self.prioridade = prioridade
        self.ocupado_externo = ocupado_externo or (lambda: None)
        self.fabrica = fabrica_codificador or CodificadorProcesso
        self._fabrica_injetada = fabrica_codificador is not None  # testes: codificador determinístico
        self._cod = None
        self._cod_chave = None
        self._ultimo_uso = 0.0
        self._indice: IndiceVetorial | None = None
        self._trava = threading.RLock()
        self._evento = threading.Event()
        self._parar = threading.Event()
        self._thread: threading.Thread | None = None
        self.atual: dict | None = None
        self.aguardando: str | None = None
        self.falha_modelo: str | None = None  # falha do processo do modelo ou autoverificação reprovada
        self.autoverificacao: dict | None = None

    # ---- configuração e disponibilidade
    @property
    def conf(self) -> dict:
        return configuracao(self.cfg)

    def manifesto(self) -> dict | None:
        """Manifesto do modelo EM USO: o selecionado (ou o indicado pela variável de ambiente), desde que
        a instalação esteja completa. Sem seleção gravada, nenhum (a seleção é gravada ao ativar)."""
        c = self.conf
        pasta = pasta_modelo(self.cfg, c.get("modelo"))
        if pasta is None and c.get("ativa"):
            # ativada sem seleção gravada (ex.: ativada pela variável de ambiente na v0.4.0): com um único
            # modelo válido instalado, é ele o usado; com vários, o pesquisador precisa escolher
            sit = situacao_modelo(self.cfg, c, True)
            if sit["situacao"] == "pronto" and sit["a_usar"]:
                pasta = pasta_modelos(self.cfg) / sit["a_usar"]
        man = ler_manifesto(pasta)
        if man and pasta is not None and problemas_instalacao(pasta, man):
            return None
        return man

    def pasta_em_uso(self) -> Path | None:
        c = self.conf
        pasta = pasta_modelo(self.cfg, c.get("modelo"))
        if pasta is None and self.manifesto():
            pasta = pasta_modelos(self.cfg) / self.manifesto()["id"]
        return pasta

    def situacao_modelo(self) -> dict:
        return situacao_modelo(self.cfg, self.conf, self.dependencias()[0] or self._fabrica_injetada)

    def disponibilidade(self) -> tuple[bool, str | None]:
        c = self.conf
        if not c["ativa"]:
            return False, "busca semântica desativada nas Configurações"
        ok, motivo = self.dependencias()
        if not ok:
            return False, motivo
        if not self.manifesto():
            sit = self.situacao_modelo()
            return False, sit.get("mensagem") or "nenhum modelo local instalado"
        if self.falha_modelo:
            return False, self.falha_modelo
        try:
            ix = self.indice()
        except ErroEpisteme as exc:
            return False, exc.mensagem
        if not ix.estados() or "concluido" not in set(ix.estados().values()):
            return False, "nenhum documento indexado semanticamente ainda"
        return True, None

    def dependencias(self) -> tuple[bool, str | None]:
        return (True, None) if self._fabrica_injetada else dependencias()

    def perfil(self) -> dict:
        return PERFIS.get(self.conf.get("perfil") or "equilibrado", PERFIS["equilibrado"])

    def indice(self) -> IndiceVetorial:
        with self._trava:
            man = self.manifesto()
            if not man:
                raise ErroEpisteme("Nenhum modelo semântico instalado.")
            if self._indice is None or self._indice.meta().get("modelo") != man["id"]:
                if self._indice is not None:
                    self._indice.fechar()
                self._indice = IndiceVetorial(self.cfg.pasta_dados / "indices" / "semantico" / man["id"], man["id"],
                                              int(man["dimensao"]), man.get("revisao"))
            return self._indice

    def codificador(self):
        with self._trava:
            pasta = self.pasta_em_uso()
            chave = (str(pasta), self.perfil()["threads"])
            proc = getattr(self._cod, "_proc", None)
            if proc is not None and proc.poll() is not None:
                self.descarregar()  # processo do modelo terminou: será recriado nesta tentativa
            if self._cod is None or self._cod_chave != chave:
                self.descarregar()
                try:
                    cod = self.fabrica(pasta, self.perfil()["threads"])
                except ErroModelo as exc:
                    self.falha_modelo = exc.mensagem
                    raise
                verif = getattr(cod, "autoverificacao", None)
                self.autoverificacao = verif
                if verif and verif.get("executada") and not verif.get("aprovada"):
                    _encerrar(cod)
                    self.falha_modelo = (f"o modelo produziu vetores divergentes da referência neste processador (cosseno mínimo "
                                         f"{verif['cosseno_minimo']}, limiar {verif['limiar']}); nada foi indexado. Instale a variante "
                                         "de precisão completa (ativar-semantica -Modelo multilingual-e5-small) e escolha-a nas Configurações")
                    raise ErroModelo(self.falha_modelo)
                self._cod = cod
                self._cod_chave = chave
            self._ultimo_uso = time.monotonic()
            return self._cod

    def modelo_carregado(self) -> bool:
        return self._cod is not None

    def descarregar(self) -> bool:
        with self._trava:
            tinha = self._cod is not None
            if tinha:
                _encerrar(self._cod)  # processo auxiliar: a memória do modelo volta inteira ao sistema
            self._cod = None
            self._cod_chave = None
        if tinha:
            import gc

            gc.collect()
        return tinha

    def _talvez_descarregar(self) -> None:
        minutos = self.conf.get("descarregar_minutos") or 0
        if self._cod is not None and minutos > 0 and self.atual is None and time.monotonic() - self._ultimo_uso > minutos * 60:
            self.descarregar()

    # ---- fila de indexação
    def enfileirar(self, ids: list[str]) -> int:
        ix = self.indice()
        agora = time.time()
        with ix._trava:
            ix.con.execute("BEGIN")
            ix.con.executemany("INSERT OR IGNORE INTO fila VALUES (?, ?)", [(d, agora) for d in ids])
            ix.con.execute("COMMIT")
        self._evento.set()
        return ix.con.execute("SELECT COUNT(*) FROM fila").fetchone()[0]

    def pausar(self) -> None:
        self.indice()._set_meta(pausado="1")

    def limpar_falha(self) -> None:
        self.falha_modelo = None

    def retomar(self) -> None:
        self.limpar_falha()
        self.indice()._set_meta(pausado="0")
        self._evento.set()

    def pausado(self) -> bool:
        try:
            return self.indice().meta().get("pausado") == "1"
        except ErroEpisteme:
            return False

    def cancelar(self) -> int:
        """Esvazia a fila. O que já foi indexado permanece; o documento em andamento para no próximo lote."""
        ix = self.indice()
        n = ix.con.execute("SELECT COUNT(*) FROM fila").fetchone()[0]
        ix.con.execute("DELETE FROM fila")
        return n

    def reconstruir(self) -> None:
        """Apaga o índice semântico do modelo atual (só a camada de recuperação) para recriá-lo."""
        with self._trava:
            ix = self.indice()
            pasta = ix.pasta
            ix.fechar()
            self._indice = None
            for p in pasta.iterdir():
                p.unlink()

    # ---- trabalho em segundo plano
    def iniciar(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._parar.clear()
        self._thread = threading.Thread(target=self._laco, name="episteme-semantica", daemon=True)
        self._thread.start()

    def parar(self, espera: float = 10.0) -> None:
        self._parar.set()
        self._evento.set()
        if self._thread:
            self._thread.join(espera)
        self.descarregar()
        with self._trava:
            if self._indice is not None:
                self._indice.fechar()
                self._indice = None

    def notificar(self) -> None:
        self._evento.set()

    def _laco(self) -> None:
        while not self._parar.is_set():
            trabalhou = False
            try:
                trabalhou = self.processar_proximo()
            except Exception:
                log.exception("falha na indexação semântica")
            self._talvez_descarregar()
            if not trabalhou:
                self._evento.wait(5.0)
                self._evento.clear()

    def processar_pendentes(self) -> int:
        n = 0
        while self.processar_proximo():
            n += 1
        return n

    def _motivo_espera(self) -> str | None:
        c = self.conf
        if not c["ativa"] or not self.manifesto():
            return "inativa"
        if self.falha_modelo:
            return "falha do modelo"
        if self.pausado():
            return "pausada"
        if not c.get("permitir_simultaneo"):
            m = self.ocupado_externo()
            if m:
                return m
        return None

    def processar_proximo(self) -> bool:
        espera = self._motivo_espera()
        self.aguardando = espera
        if espera:
            return False
        ix = self.indice()
        linha = ix.con.execute("SELECT documento_id FROM fila ORDER BY pedido_em, documento_id LIMIT 1").fetchone()
        if not linha:
            return False
        did = linha[0]
        try:
            self._indexar_documento(ix, did)
        except _Interrompido:
            return False
        except ErroModelo as exc:
            # falha do modelo, não do documento: ele volta a "pendente" e a indexação espera o pesquisador
            self.falha_modelo = exc.mensagem
            ix.con.execute("UPDATE documento SET estado = 'pendente' WHERE documento_id = ? AND estado = 'processando'", (did,))
            log.error("indexação semântica parada: %s", exc.mensagem)
            return False
        except Exception as exc:
            log.exception("documento %s: falha na indexação semântica", did)
            ix.con.execute("INSERT OR REPLACE INTO documento (documento_id, estado, erro, atualizado_em) VALUES (?, 'erro', ?, ?)",
                           (did, str(exc)[:500], time.time()))
            ix.con.execute("DELETE FROM fila WHERE documento_id = ?", (did,))
        finally:
            self.atual = None
        return True

    def _indexar_documento(self, ix: IndiceVetorial, did: str) -> None:
        from episteme.servicos.investigacao import (
            impressoes_documentos,
        )

        with Session(self.engine) as s:
            estado_txt = s.execute(text("SELECT estado FROM indexacao WHERE documento_id = :d"), {"d": did}).scalar()
            if estado_txt is None:
                ix.con.execute("DELETE FROM fila WHERE documento_id = ?", (did,))
                return
            if estado_txt != "concluido":
                # o texto ainda não está pronto: o documento vai para o fim da fila
                ix.con.execute("UPDATE fila SET pedido_em = ? WHERE documento_id = ?", (time.time(), did))
                raise _Interrompido
            impressao = impressoes_documentos(s, [did]).get(did)
            paginas = [(n, t) for n, t in s.execute(text("SELECT numero, texto FROM pagina WHERE documento_id = :d ORDER BY numero"), {"d": did})]
        reg = ix.con.execute("SELECT impressao, estado, segmentos_gravados FROM documento WHERE documento_id = ?", (did,)).fetchone()
        if reg and reg[0] == impressao and reg[1] == "concluido":
            ix.con.execute("DELETE FROM fila WHERE documento_id = ?", (did,))
            return
        if reg and reg[0] != impressao:
            ix.desativar_documento(did)  # texto mudou (reindexação/OCR): vetores antigos deixam de valer
            reg = None
        segs, sem_texto = segmentar(paginas)
        gravados = reg[2] if reg else 0
        if not reg:
            ix.con.execute("INSERT OR REPLACE INTO documento (documento_id, impressao, estado, segmentos_total, segmentos_gravados, "
                           "paginas_sem_texto, atualizado_em) VALUES (?, ?, 'processando', ?, 0, ?, ?)",
                           (did, impressao, len(segs), len(sem_texto), time.time()))
        else:
            ix.con.execute("UPDATE documento SET estado = 'processando', segmentos_total = ?, paginas_sem_texto = ? WHERE documento_id = ?",
                           (len(segs), len(sem_texto), did))
        perfil = self.perfil()
        self.atual = {"documento_id": did, "segmentos_total": len(segs), "segmentos_gravados": gravados}
        cod = self.codificador() if gravados < len(segs) else None
        for i in range(gravados, len(segs), perfil["lote"]):
            if self._parar.is_set() or self.pausado() or self._motivo_espera():
                ix.con.execute("UPDATE documento SET estado = 'pendente' WHERE documento_id = ?", (did,))
                raise _Interrompido
            if not ix.con.execute("SELECT 1 FROM fila WHERE documento_id = ?", (did,)).fetchone():  # cancelado
                ix.con.execute("UPDATE documento SET estado = 'pendente' WHERE documento_id = ?", (did,))
                raise _Interrompido
            if self.prioridade is not None:
                self.prioridade.aguardar(self._parar)
            lote = segs[i:i + perfil["lote"]]
            vet = cod.codificar([sg.texto for sg in lote], "passagem")
            self._ultimo_uso = time.monotonic()
            ix.acrescentar(did, lote, vet)
            self.atual["segmentos_gravados"] = i + len(lote)
            if perfil["pausa_lote_s"]:
                time.sleep(perfil["pausa_lote_s"])
        ix.con.execute("UPDATE documento SET estado = 'concluido', erro = NULL, atualizado_em = ? WHERE documento_id = ?", (time.time(), did))
        ix.con.execute("DELETE FROM fila WHERE documento_id = ?", (did,))
        with ix._trava:
            ix._cache = None

    # ---- consulta
    def buscar(self, s: Session, consulta: str, escopo_ids: list[str], k: int) -> tuple[list[PaginaEncontrada], dict]:
        """Os k trechos mais próximos, agregados por página (o melhor trecho de cada página)."""
        ix = self.indice()
        try:
            q = self.codificador().codificar([consulta], "consulta")[0]
        except ErroModelo as exc:
            self.falha_modelo = exc.mensagem
            raise
        acertos = ix.buscar(q, escopo_ids, k)
        meta = ix.segmentos([lin for lin, _ in acertos])
        paginas_necessarias = {(m[0], m[1]) for m in meta.values()} | {(m[0], m[3]) for m in meta.values()}
        textos: dict[tuple[str, int], tuple] = {}
        chaves = [[d, p] for d, p in paginas_necessarias]
        for i in range(0, len(chaves), 400):
            for ln in s.execute(text(
                    "SELECT p.id, p.documento_id, p.numero, p.texto, p.rotulo, p.origem, p.estado FROM pagina p "
                    "JOIN json_each(:k) j ON p.documento_id = json_extract(j.value, '$[0]') AND p.numero = json_extract(j.value, '$[1]')"),
                    {"k": json.dumps(chaves[i:i + 400])}).all():
                textos[(ln.documento_id, ln.numero)] = ln
        vistas: dict[tuple[str, int], PaginaEncontrada] = {}
        divergentes = 0
        for lin, sc in acertos:
            m = meta.get(lin)
            if not m:
                continue
            did, pi, ini, pf, fim, resumo = m
            pg = textos.get((did, pi))
            tf = textos.get((did, pf))
            tr = texto_segmento({pi: pg.texto if pg else None, pf: tf.texto if tf else None}, pi, ini, pf, fim) if pg else None
            if tr is None or resumo_texto(tr) != resumo:
                divergentes += 1  # o texto da página mudou desde a indexação: trecho não é mostrado
                continue
            if (did, pi) in vistas:
                continue
            seg = {"inicio": ini, "fim": fim if pi == pf else len(pg.texto or ""), "pagina_fim": pf, "fim_na_pagina_final": fim, "linha": lin,
                   "similaridade": round(sc, 4)}
            vistas[(did, pi)] = PaginaEncontrada(did, pi, round(sc, 6), pg.rotulo, pg.origem, pg.estado, pg.id, trecho=tr, segmento=seg,
                                                 origens=["semantico"])
        estados = ix.estados(escopo_ids)
        cob = {"documentos_no_escopo": len(escopo_ids), "documentos_indexados": sum(1 for d in escopo_ids if estados.get(d) == "concluido"),
               "trechos_divergentes_ignorados": divergentes, "k": k, "trechos_recuperados": len(acertos)}
        return list(vistas.values()), cob

    # ---- estado para a interface
    def estado(self) -> dict:
        c = self.conf
        ok_dep, motivo_dep = self.dependencias()
        man = self.manifesto()
        d = {"configuracao": c, "dependencias": ok_dep, "motivo_dependencias": motivo_dep, "modelo": man,
             "modelos_instalados": modelos_instalados(self.cfg), "perfis": PERFIS, "modelo_carregado": self.modelo_carregado(),
             "atual": self.atual, "aguardando": self.aguardando, "pausado": False, "indice": None,
             "falha_modelo": self.falha_modelo, "autoverificacao": self.autoverificacao,
             "processo_modelo": getattr(self._cod, "pid", None), "selecao_modelo": self.situacao_modelo()}
        disp, motivo = self.disponibilidade()
        d["disponivel"], d["motivo"] = disp, motivo
        if man:
            try:
                ix = self.indice()
                d["indice"] = ix.estatisticas()
                d["pausado"] = self.pausado()
                d["erros"] = [{"documento_id": a, "erro": b} for a, b in ix.con.execute(
                    "SELECT documento_id, erro FROM documento WHERE estado = 'erro' LIMIT 50")]
            except ErroEpisteme as exc:
                d["erro_indice"] = exc.mensagem
        return d


class _Interrompido(Exception):
    pass


def _encerrar(cod) -> None:
    fim = getattr(cod, "encerrar", None)
    if fim:
        try:
            fim()
        except Exception:
            log.exception("falha ao encerrar o processo do modelo")


# ----------------------------------------------------------------------------- mecanismos
def _servico(ctx) -> ServicoSemantico | None:
    return ctx if isinstance(ctx, ServicoSemantico) else None


class MecanismoSemantico:
    nome = "semantico"
    rotulo = "Semântico (modelo local de embeddings, trechos mais próximos da consulta)"

    def disponibilidade(self, ctx: Any) -> tuple[bool, str | None]:
        sv = _servico(ctx)
        return sv.disponibilidade() if sv else (False, "recurso opcional não carregado")

    def preparar(self, expressao: str, ctx: Any, parametros: dict) -> ConsultaPreparada:
        sv = _servico(ctx)
        consulta = (parametros.get("consulta_semantica") or expressao or "").strip()
        if not consulta:
            raise ErroEpisteme("Escreva a consulta em linguagem natural.")
        return ConsultaPreparada(consulta, [], None, _parametros_execucao(sv, consulta, parametros, "semantico"))

    def executar(self, s: Session, consulta: ConsultaPreparada, escopo_ids: list[str], ctx: Any) -> RespostaMecanismo:
        sv = _servico(ctx)
        k = consulta.parametros["k"]
        pags, cob = sv.buscar(s, consulta.parametros["consulta_semantica"], escopo_ids, k) if escopo_ids else ([], {})
        consulta.parametros["cobertura_semantica"] = cob
        return RespostaMecanismo(consulta.expressao, [], pags,
                                 limite_operacional=f"a busca semântica devolve os {k} trechos mais próximos da consulta, agrupados por página")


class MecanismoHibrido:
    nome = "hibrido"
    rotulo = "Híbrido (lexical + semântico, fusão por posição recíproca)"

    def disponibilidade(self, ctx: Any) -> tuple[bool, str | None]:
        return MecanismoSemantico().disponibilidade(ctx)

    def preparar(self, expressao: str, ctx: Any, parametros: dict) -> ConsultaPreparada:
        sv = _servico(ctx)
        c = analisar(expressao)
        consulta = (parametros.get("consulta_semantica") or "").strip() or consulta_de_expressao(expressao)
        return ConsultaPreparada(c.expressao, c.itens, c.expressao, _parametros_execucao(sv, consulta, parametros, "hibrido"))

    def executar(self, s: Session, consulta: ConsultaPreparada, escopo_ids: list[str], ctx: Any) -> RespostaMecanismo:
        sv = _servico(ctx)
        lex = recuperacao.MecanismoLexical().executar(s, consulta, escopo_ids, None).paginas
        k = consulta.parametros["k"]
        sem, cob = sv.buscar(s, consulta.parametros["consulta_semantica"], escopo_ids, k) if escopo_ids else ([], {})
        consulta.parametros["cobertura_semantica"] = cob
        return RespostaMecanismo(consulta.expressao, consulta.itens, fundir_rrf(lex, sem),
                                 limite_operacional=f"parte semântica limitada aos {k} trechos mais próximos; parte lexical completa")


def consulta_de_expressao(expressao: str) -> str:
    """Texto da consulta semântica derivado da expressão booleana: termos e frases, sem operadores."""
    try:
        itens = analisar(expressao).itens
    except ErroEpisteme:
        itens = []
    # termos negados (NOT) não entram nos itens; o asterisco de prefixo é retirado
    return " ".join(" ".join(i.get("palavras") or []) for i in itens).strip() or expressao


def fundir_rrf(lex: list[PaginaEncontrada], sem: list[PaginaEncontrada], k: int = RRF_K) -> list[PaginaEncontrada]:
    """Fusão por posição recíproca: soma de 1/(k + posição) de cada lista em que a página aparece.
    Sem duplicatas (a página aparece uma vez). Empates: documento e página (reprodutível)."""
    pont: dict[tuple[str, int], float] = {}
    base: dict[tuple[str, int], PaginaEncontrada] = {}
    origens: dict[tuple[str, int], list[str]] = {}
    for nome, lista in (("lexical", lex), ("semantico", sem)):
        for pos, p in enumerate(lista, start=1):
            ch = (p.documento_id, p.pagina)
            pont[ch] = pont.get(ch, 0.0) + 1.0 / (k + pos)
            origens.setdefault(ch, []).append(nome)
            if ch not in base or (p.trecho is not None and base[ch].trecho is None):
                base[ch] = p
    out = []
    for ch in sorted(pont, key=lambda c: (-round(pont[c], 12), c[0], c[1])):
        p = base[ch]
        out.append(PaginaEncontrada(p.documento_id, p.pagina, round(pont[ch], 8), p.rotulo, p.origem_texto, p.estado_pagina, p.pagina_id,
                                    trecho=p.trecho, segmento=p.segmento, origens=origens[ch]))
    return out


def _processador() -> str:
    import platform

    return f"{platform.machine()} · {platform.processor() or 'não identificado'}"[:120]


def _parametros_execucao(sv: ServicoSemantico | None, consulta: str, parametros: dict, nome: str) -> dict:
    k = parametros.get("k") or K_PADRAO
    if not isinstance(k, int) or not 1 <= k <= K_MAXIMO:
        raise ErroEpisteme(f"k deve estar entre 1 e {K_MAXIMO}.")
    man = sv.manifesto() if sv else {}
    p = {"mecanismo": nome, "consulta_semantica": consulta, "k": k, "modelo": (man or {}).get("id"),
         "repositorio": (man or {}).get("repositorio"), "revisao_modelo": (man or {}).get("revisao"),
         "dimensao": (man or {}).get("dimensao"), "segmentacao": SEGMENTACAO, "quantizacao": "int8",
         "similaridade": "cosseno (vetores normalizados)", "perfil": sv.conf.get("perfil") if sv else None,
         # 006-D: os vetores variam levemente entre processadores (instruções diferentes); registra-se onde a execução ocorreu
         "processador": _processador()}
    if nome == "hibrido":
        p["fusao"] = {"metodo": "RRF", "k": RRF_K, "empate": "documento, página"}
    return p


recuperacao.registrar(MecanismoSemantico())
recuperacao.registrar(MecanismoHibrido())
