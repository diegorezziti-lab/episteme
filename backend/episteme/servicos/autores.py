"""Estruturação e comparação de autorias (BIB-013). Determinístico; nada é presumido.

- Um nome é estruturado em sobrenome e prenomes quando a forma permite: "Sobrenome, Prenomes"
  (forma ABNT/Crossref) ou "Prenomes Sobrenome". Sufixos de parentesco (Filho, Júnior, Neto,
  Sobrinho, Jr.) ficam com o sobrenome, como na ABNT (SILVA FILHO, João). Partículas (de, da,
  do, dos, das, e) ficam com os prenomes na forma direta, como recomenda a ABNT.
- Autoria institucional (Ministério, Universidade, Polícia Militar...) não é invertida.
- A comparação de duas listas classifica a diferença em vez de só apontar "divergência":
  ``identica``, ``apresentacao`` (mesmas pessoas, mesma ordem, forma diferente),
  ``ordem``, ``faltam_autores``, ``autores_extras``, ``autoria_diferente`` ou
  ``informacao_insuficiente`` (por exemplo, só iniciais de um lado: a equivalência não é presumida).
- O valor original nunca é alterado: a forma "Sobrenome, Prenomes" é só para exibição.
"""

from __future__ import annotations

import re
import unicodedata

SUFIXOS = {"filho", "filha", "junior", "júnior", "jr", "jr.", "neto", "neta", "sobrinho", "sobrinha", "segundo"}
PARTICULAS = {"de", "da", "do", "dos", "das", "e", "van", "von", "der", "del", "della", "di", "du", "la", "le"}
INSTITUCIONAIS = (
    "universidade", "university", "instituto", "institute", "ministério", "ministerio", "ministry", "secretaria",
    "polícia", "policia", "police", "departamento", "department", "associação", "associacao", "association",
    "organização", "organizacao", "organization", "organisation", "conselho", "council", "fundação", "fundacao",
    "foundation", "comissão", "comissao", "commission", "centro", "center", "centre", "governo", "government",
    "brasil", "world health", "escola", "school", "faculdade", "assembleia", "tribunal", "câmara", "camara",
    "sociedade", "society", "agência", "agencia", "agency", "comando", "corpo de bombeiros", "estado de",
)


def _dobrar(t: str) -> str:
    d = unicodedata.normalize("NFD", (t or "").casefold())
    return "".join(c for c in d if unicodedata.category(c) != "Mn")


def institucional(nome: str) -> bool:
    n = _dobrar(nome)
    return any(_dobrar(p) in n for p in INSTITUCIONAIS) or (len(nome) > 6 and nome.isupper() and " " not in nome)


def estruturar(nome: str) -> dict:
    original = re.sub(r"\s+", " ", (nome or "").strip())
    if not original:
        return {"original": original, "sobrenome": None, "prenomes": None, "institucional": False, "estruturado": False}
    if institucional(original):
        return {"original": original, "sobrenome": None, "prenomes": None, "institucional": True, "estruturado": False}
    if "," in original:
        sob, _, pre = original.partition(",")
        return {"original": original, "sobrenome": sob.strip() or None, "prenomes": pre.strip() or None,
                "institucional": False, "estruturado": bool(sob.strip())}
    partes = original.split(" ")
    if len(partes) == 1:
        return {"original": original, "sobrenome": original, "prenomes": None, "institucional": False, "estruturado": False}
    fim = len(partes) - 1
    sobrenome = [partes[fim]]
    if partes[fim].casefold().strip(".") in {s.strip(".") for s in SUFIXOS} and fim >= 2:
        sobrenome.insert(0, partes[fim - 1])
        fim -= 1
    prenomes = partes[:fim]
    return {"original": original, "sobrenome": " ".join(sobrenome), "prenomes": " ".join(prenomes) or None,
            "institucional": False, "estruturado": True}


def sobrenome_primeiro(nome: str) -> str:
    """Forma de exibição preferida pelo pesquisador: "Sobrenome, Prenomes" (sem alterar o dado)."""
    e = estruturar(nome)
    if e["institucional"] or not e["estruturado"] or not e["prenomes"]:
        return e["original"]
    return f"{e['sobrenome']}, {e['prenomes']}"


def abnt(nome: str) -> str:
    """Forma de referência ABNT: SOBRENOME, Prenomes. Institucional: nome por extenso em maiúsculas."""
    e = estruturar(nome)
    if e["institucional"]:
        return e["original"].upper()
    if not e["estruturado"] or not e["sobrenome"]:
        return e["original"]
    return f"{e['sobrenome'].upper()}, {e['prenomes']}" if e["prenomes"] else e["sobrenome"].upper()


def _iniciais(prenomes: str | None) -> list[str]:
    return [p[0] for p in re.split(r"[\s.\-]+", _dobrar(prenomes or "")) if p and p not in PARTICULAS]


def _so_iniciais(prenomes: str | None) -> bool:
    partes = [p for p in re.split(r"[\s]+", (prenomes or "").strip()) if p]
    return bool(partes) and all(len(p.strip(".")) <= 2 for p in partes)


def comparar_pessoas(a: str, b: str) -> str:
    """'igual', 'apresentacao', 'compativel_iniciais' ou 'diferente'."""
    if a.strip() == b.strip():
        return "igual"
    ea, eb = estruturar(a), estruturar(b)
    if ea["institucional"] or eb["institucional"]:
        return "apresentacao" if _dobrar(a) == _dobrar(b) else "diferente"
    if not ea["sobrenome"] or not eb["sobrenome"] or _dobrar(ea["sobrenome"]) != _dobrar(eb["sobrenome"]):
        return "diferente"
    pa, pb = ea["prenomes"], eb["prenomes"]
    if not pa or not pb:
        return "compativel_iniciais"
    if re.sub(r"[\W_]", "", _dobrar(pa)) == re.sub(r"[\W_]", "", _dobrar(pb)):
        return "apresentacao"
    ia, ib = _iniciais(pa), _iniciais(pb)
    if (_so_iniciais(pa) or _so_iniciais(pb)) and ia and ib and (ia[: len(ib)] == ib or ib[: len(ia)] == ia):
        return "compativel_iniciais"
    return "diferente"


CLASSES = {
    "identica": "Idêntica",
    "apresentacao": "Mesmas pessoas e ordem; só a forma de apresentação difere",
    "ordem": "Mesmas pessoas em outra ordem",
    "faltam_autores": "Faltam autores numa das listas",
    "autores_extras": "Há autores a mais numa das listas",
    "autoria_diferente": "Autoria diferente",
    "informacao_insuficiente": "Informação insuficiente para afirmar equivalência (ex.: só iniciais)",
}


def comparar_listas(atual: list[str] | None, outra: list[str] | None) -> dict:
    """Compara a lista ``atual`` (aprovada ou do arquivo) com ``outra`` (ex.: Crossref)."""
    a, b = list(atual or []), list(outra or [])
    if not a or not b:
        classe = "informacao_insuficiente"
        return {"classe": classe, "descricao": CLASSES[classe], "pares": []}
    if a == b:
        return {"classe": "identica", "descricao": CLASSES["identica"], "pares": []}
    pares = []
    usados: set[int] = set()
    for i, x in enumerate(a):
        melhor, rel = None, "diferente"
        for j, y in enumerate(b):
            if j in usados:
                continue
            r = comparar_pessoas(x, y)
            if r in ("igual", "apresentacao"):
                melhor, rel = j, r
                break
            if r == "compativel_iniciais" and melhor is None:
                melhor, rel = j, r
        if melhor is not None:
            usados.add(melhor)
        pares.append({"atual": x, "outra": b[melhor] if melhor is not None else None, "posicao_outra": melhor, "relacao": rel})
    casados = [p for p in pares if p["posicao_outra"] is not None]
    if any(p["relacao"] == "compativel_iniciais" for p in casados):
        classe = "informacao_insuficiente"
    elif len(casados) == len(a) == len(b):
        mesma_ordem = all(p["posicao_outra"] == i for i, p in enumerate(pares))
        classe = "apresentacao" if mesma_ordem else "ordem"
    elif len(casados) == len(a) and len(b) > len(a):
        classe = "faltam_autores"
    elif len(casados) == len(b) and len(a) > len(b):
        classe = "autores_extras"
    else:
        classe = "autoria_diferente"
    return {"classe": classe, "descricao": CLASSES[classe], "pares": pares}
