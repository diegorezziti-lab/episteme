"""Calcula o contraste WCAG 2.x dos pares de cores dos temas (lê frontend/src/estilos/tokens.css).

Uso: python scripts/verificar_contraste.py  >  docs/CONTRASTE.md
"""
import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "src" / "estilos" / "tokens.css"

PARES = [  # (texto/primeiro plano, fundo, mínimo exigido, uso)
    ("--cor-texto", "--cor-fundo", 4.5, "texto principal"),
    ("--cor-texto", "--cor-superficie", 4.5, "texto em cartões e painéis"),
    ("--cor-texto-suave", "--cor-fundo", 4.5, "texto secundário"),
    ("--cor-texto-suave", "--cor-superficie", 4.5, "texto secundário em painéis"),
    ("--cor-texto-suave", "--cor-superficie-2", 4.5, "cabeçalhos de tabela"),
    ("--cor-primaria-texto", "--cor-primaria", 4.5, "botão primário"),
    ("--cor-barra-texto", "--cor-barra", 4.5, "barra superior"),
    ("--cor-barra-suave", "--cor-barra", 4.5, "rótulos da barra superior"),
    ("--cor-acento-texto", "--cor-superficie", 4.5, "texto em bronze (etiquetas)"),
    ("--cor-secundaria", "--cor-fundo", 4.5, "links"),
    ("--cor-perigo", "--cor-perigo-fundo", 4.5, "mensagens de erro"),
    ("--cor-sucesso", "--cor-sucesso-fundo", 4.5, "mensagens de sucesso"),
    ("--cor-aviso", "--cor-aviso-fundo", 4.5, "mensagens de atenção"),
    ("--cor-perigo", "--cor-superficie", 4.5, "botão de exclusão"),
    ("--cor-foco", "--cor-fundo", 3.0, "contorno de foco (não-texto)"),
    ("--cor-foco", "--cor-superficie", 3.0, "contorno de foco em painéis (não-texto)"),
    ("--cor-acento", "--cor-barra", 3.0, "filete bronze sob a barra (não-texto)"),
]


def lum(hexa: str) -> float:
    hexa = hexa.lstrip("#")
    canais = [int(hexa[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def razao(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def temas(css: str) -> dict[str, dict[str, str]]:
    blocos = {}
    for seletor, corpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        nome = "escuro" if 'data-tema="escuro"' in seletor else "claro" if "--cor-fundo" in corpo else None
        if nome:
            blocos[nome] = dict(re.findall(r"(--cor-[\w-]+):\s*(#[0-9a-fA-F]{6})", corpo))
    return blocos


def main() -> int:
    t = temas(CSS.read_text(encoding="utf-8"))
    falhas = 0
    print("# Verificação de contraste (WCAG 2.x)\n")
    print("Gerado por `scripts/verificar_contraste.py` a partir de `frontend/src/estilos/tokens.css`.")
    print("Mínimos: 4,5:1 para texto normal (AA); 3:1 para elementos não-textuais.\n")
    for nome in ("claro", "escuro"):
        print(f"## Tema {nome}\n")
        print("| Uso | Primeiro plano | Fundo | Razão | Mínimo | Resultado |")
        print("|---|---|---|---|---|---|")
        for fg, bg, minimo, uso in PARES:
            a, b = t[nome][fg], t[nome][bg]
            r = razao(a, b)
            ok = r >= minimo
            falhas += not ok
            print(f"| {uso} | `{a}` | `{b}` | {r:.2f}:1 | {minimo}:1 | {'aprovado' if ok else 'REPROVADO'} |")
        print()
    print(f"Nota: bronze `#BBA47A` sobre marfim `#F4F2ED` = {razao('#BBA47A', '#F4F2ED'):.2f}:1, por isso não é usado como texto no tema claro.")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
