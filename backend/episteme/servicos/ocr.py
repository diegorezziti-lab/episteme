"""OCR local sob demanda (BIB-009), com o Tesseract instalado pelo pesquisador.

Princípios:
- O Episteme NÃO baixa o Tesseract nem idiomas. Ele só detecta uma instalação existente
  (caminho configurado, PATH ou pastas padrão do Windows) e informa o que falta.
- O OCR nunca é necessário para iniciar o programa e nunca roda sozinho sobre a biblioteca:
  só por ação do pesquisador, documento a documento.
- O PDF original não é alterado. Cada página é renderizada em memória (pypdfium2), gravada
  como imagem PGM temporária e entregue ao Tesseract num subprocesso local (sem rede).
- O texto reconhecido é guardado à parte (``pagina_ocr``) com ferramenta, versão, idioma,
  parâmetros e confiança média por palavra (indicador, não garantia).
"""

from __future__ import annotations

import csv
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path

import pypdfium2 as pdfium

from episteme.servicos.extracao import TRAVA_PDFIUM

IDIOMAS_SUPORTADOS = {"por": "Português", "eng": "Inglês"}
DPI_PADRAO = 300
PSM_PADRAO = 3  # segmentação automática de página
TEMPO_MAX_PAGINA = 180  # segundos
LIMITE_THREADS = "2"  # OMP_THREAD_LIMIT: deixa núcleos livres para o Word e o navegador

_CANDIDATOS_WINDOWS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)

_cache: dict[str, Diagnostico] = {}
_trava_cache = threading.Lock()


@dataclass
class Diagnostico:
    disponivel: bool
    caminho: str | None = None
    versao: str | None = None
    idiomas: list[str] = field(default_factory=list)
    faltam: list[str] = field(default_factory=list)
    mensagem: str | None = None

    def como_dict(self) -> dict:
        return {
            "disponivel": self.disponivel,
            "caminho": self.caminho,
            "versao": self.versao,
            "idiomas": self.idiomas,
            "idiomas_suportados": IDIOMAS_SUPORTADOS,
            "faltam": self.faltam,
            "mensagem": self.mensagem,
        }


def _flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def _ambiente() -> dict:
    env = dict(os.environ)
    env["OMP_THREAD_LIMIT"] = LIMITE_THREADS
    return env


def localizar(caminho_configurado: str | None = None) -> str | None:
    candidatos: list[str] = []
    if caminho_configurado:
        candidatos.append(caminho_configurado)
    if achado := shutil.which("tesseract"):
        candidatos.append(achado)
    if sys.platform == "win32":
        candidatos.extend(_CANDIDATOS_WINDOWS)
        if local := os.environ.get("LOCALAPPDATA"):
            candidatos.append(str(Path(local) / "Programs" / "Tesseract-OCR" / "tesseract.exe"))
    for c in candidatos:
        p = Path(c)
        if p.is_file():
            return str(p)
    return None


def diagnosticar(caminho_configurado: str | None = None, renovar: bool = False) -> Diagnostico:
    """Detecta o Tesseract e os idiomas instalados. Não instala nem baixa nada."""
    chave = caminho_configurado or ""
    with _trava_cache:
        if not renovar and chave in _cache:
            return _cache[chave]
    exe = localizar(caminho_configurado)
    if exe is None:
        d = Diagnostico(
            False,
            faltam=["tesseract"],
            mensagem="Tesseract não encontrado. O OCR é opcional: instale-o se quiser reconhecer páginas digitalizadas.",
        )
    else:
        try:
            v = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20,
                               creationflags=_flags(), env=_ambiente())
            primeira = (v.stdout or v.stderr).strip().splitlines()
            versao = primeira[0].strip() if primeira else None
            ll = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=20,
                                creationflags=_flags(), env=_ambiente())
            linhas = (ll.stdout or ll.stderr).strip().splitlines()
            idiomas = sorted({x.strip() for x in linhas[1:] if x.strip() and " " not in x.strip()})
            faltam = [i for i in IDIOMAS_SUPORTADOS if i not in idiomas]
            d = Diagnostico(
                bool(set(idiomas) & set(IDIOMAS_SUPORTADOS)), exe, versao, idiomas, faltam,
                None if not faltam else "Idioma(s) ausente(s) na instalação do Tesseract: " + ", ".join(faltam) + ".",
            )
        except (OSError, subprocess.SubprocessError) as exc:
            d = Diagnostico(False, exe, mensagem=f"O Tesseract foi encontrado, mas não respondeu ({type(exc).__name__}).")
    with _trava_cache:
        _cache[chave] = d
    return d


def rotacao_da_pagina(rotacoes: dict | None, numero: int) -> int:
    """Rotação de visualização escolhida pelo pesquisador para a página (graus, sentido horário)."""
    if not rotacoes:
        return 0
    return int((rotacoes.get("paginas") or {}).get(str(numero), rotacoes.get("documento") or 0)) % 360


def renderizar_pgm(caminho_pdf: Path, numero: int, dpi: int = DPI_PADRAO, rotacao: int = 0) -> bytes:
    """Renderiza a página física ``numero`` em tons de cinza e devolve a imagem PGM (P5).
    ``rotacao`` (0/90/180/270, horário) gira só a imagem enviada ao OCR; o PDF não muda."""
    with TRAVA_PDFIUM:
        pdf = pdfium.PdfDocument(str(caminho_pdf))
        try:
            pg = pdf[numero - 1]
            try:
                bmp = pg.render(scale=dpi / 72, grayscale=True, rotation=rotacao if rotacao in (90, 180, 270) else 0)
                w, h, stride = bmp.width, bmp.height, bmp.stride
                buf = bytes(bmp.buffer)
            finally:
                pg.close()
        finally:
            pdf.close()
    linhas = b"".join(buf[r * stride : r * stride + w] for r in range(h))
    return f"P5\n{w} {h}\n255\n".encode("ascii") + linhas


@dataclass
class ResultadoOcr:
    texto: str
    confianca_media: float | None
    palavras: int


def interpretar_tsv(tsv: str) -> ResultadoOcr:
    """Monta o texto a partir do TSV do Tesseract (bloco/parágrafo/linha/palavra) e calcula a
    confiança média das palavras reconhecidas (conf ≥ 0)."""
    leitor = csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    paragrafos: list[list[list[str]]] = []
    chave_par = chave_lin = None
    confs: list[float] = []
    for ln in leitor:
        if ln.get("level") != "5":
            continue
        palavra = (ln.get("text") or "").strip()
        if not palavra:
            continue
        try:
            conf = float(ln.get("conf") or -1)
        except ValueError:
            conf = -1
        if conf >= 0:
            confs.append(conf)
        par = (ln.get("page_num"), ln.get("block_num"), ln.get("par_num"))
        lin = par + (ln.get("line_num"),)
        if par != chave_par:
            paragrafos.append([])
            chave_par, chave_lin = par, None
        if lin != chave_lin:
            paragrafos[-1].append([])
            chave_lin = lin
        paragrafos[-1][-1].append(palavra)
    texto = "\n\n".join("\n".join(" ".join(l) for l in p) for p in paragrafos)
    media = round(sum(confs) / len(confs), 1) if confs else None
    return ResultadoOcr(texto, media, len(confs))


def reconhecer(exe: str, imagem_pgm: bytes, idioma: str, psm: int = PSM_PADRAO) -> ResultadoOcr:
    with tempfile.TemporaryDirectory(prefix="episteme-ocr-") as tmp:
        arq = Path(tmp) / "pagina.pgm"
        arq.write_bytes(imagem_pgm)
        r = subprocess.run(
            [exe, str(arq), "stdout", "-l", idioma, "--psm", str(psm), "tsv"],
            capture_output=True, timeout=TEMPO_MAX_PAGINA, creationflags=_flags(), env=_ambiente(),
        )
        if r.returncode != 0:
            erro = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError((erro[-1] if erro else f"código {r.returncode}")[:200])
        return interpretar_tsv(r.stdout.decode("utf-8", "replace"))


def validar_idioma(idioma: str) -> str:
    partes = [p for p in idioma.split("+") if p]
    if not partes or any(p not in IDIOMAS_SUPORTADOS for p in partes):
        raise ValueError("Idioma de OCR inválido. Use por, eng ou por+eng.")
    return "+".join(dict.fromkeys(partes))
