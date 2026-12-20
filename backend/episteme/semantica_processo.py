"""Processo auxiliar do modelo de embeddings (006-D, DECISIONS E76).

O modelo (ONNX Runtime + tokenizador) roda num processo Python separado, iniciado sob demanda pelo
Episteme e encerrado ao "liberar memória", ao desativar a busca semântica ou ao fechar o programa.
Motivos (medidos na 006-C/006-D): ao encerrar o processo, toda a memória do modelo volta ao sistema
(no mesmo processo, ~0,4 GB ficavam retidos pelo alocador); uma falha do modelo (instrução não
suportada pelo processador, falta de memória) encerra só este processo, nunca o Episteme; e a
inferência deixa de disputar o interpretador com a busca lexical.

Protocolo (stdin/stdout binários; nada de rede): cada mensagem é um cabeçalho JSON precedido do
tamanho (4 bytes, little-endian) e, nas respostas de vetores, seguido de N×D float32.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path


def _ler(fluxo) -> dict | None:
    cab = fluxo.read(4)
    if len(cab) < 4:
        return None
    (n,) = struct.unpack("<I", cab)
    return json.loads(fluxo.read(n).decode("utf-8"))


def _escrever(fluxo, cabecalho: dict, carga: bytes = b"") -> None:
    dados = json.dumps(cabecalho, ensure_ascii=False).encode("utf-8")
    fluxo.write(struct.pack("<I", len(dados)) + dados + carga)
    fluxo.flush()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    entrada, saida = sys.stdin.buffer, sys.stdout.buffer
    # Nada além do protocolo pode ir para a saída padrão
    sys.stdout = sys.stderr
    try:
        from episteme.servicos.semantica import Codificador, autoverificar

        classe = Codificador
        if len(argv) > 2:  # só os testes automatizados indicam outra classe (codificador determinístico)
            import importlib

            modulo, nome = argv[2].split(":")
            classe = getattr(importlib.import_module(modulo), nome)
        cod = classe(Path(argv[0]), int(argv[1]))
        verif = autoverificar(cod)
    except Exception as exc:  # o Episteme mostra a mensagem e continua funcionando
        _escrever(saida, {"ok": False, "erro": f"{type(exc).__name__}: {exc}"})
        return 1
    _escrever(saida, {"ok": True, "identificacao": getattr(cod, "identificacao", {}), "dimensao": int(cod.dimensao),
                      "autoverificacao": verif})
    while True:
        pedido = _ler(entrada)
        if pedido is None or pedido.get("comando") == "encerrar":
            return 0
        try:
            v = cod.codificar(list(pedido["textos"]), pedido["tipo"])
            _escrever(saida, {"ok": True, "n": int(v.shape[0]), "d": int(v.shape[1])}, v.astype("<f4").tobytes())
        except Exception as exc:
            _escrever(saida, {"ok": False, "erro": f"{type(exc).__name__}: {exc}"})


if __name__ == "__main__":
    raise SystemExit(main())
