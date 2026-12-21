"""Rotas de "Desempenho e busca semântica" (PROMPT 006-C, §12).

Nada aqui baixa modelos: a instalação é feita pelo pesquisador fora do aplicativo
(``python -m episteme.instalar_modelo``), com procedência e SHA-256 conferidos. Estas rotas só
ativam/desativam o recurso, escolhem o perfil e controlam a fila de indexação.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from episteme.config import Configuracao
from episteme.servicos import auditoria, semantica
from episteme.servicos import investigacao as inv
from episteme.servicos.erros import ErroEpisteme


class ConfiguracaoSemantica(BaseModel):
    ativa: bool | None = None
    modelo: str | None = Field(default=None, max_length=120)
    perfil: str | None = Field(default=None, pattern="^(economico|equilibrado|alto)$")
    descarregar_minutos: int | None = Field(default=None, ge=0, le=240)
    permitir_simultaneo: bool | None = None


class EscopoIndexacao(BaseModel):
    tipo: str = Field(pattern="^(documentos|projeto|colecao|biblioteca)$")
    ids: list[str] = Field(default_factory=list, max_length=10000)
    incluir_subcolecoes: bool = True


def resolver_ids(s: Session, e: EscopoIndexacao) -> list[str]:
    base = "SELECT d.id FROM documento d WHERE d.arquivo_sha256 IS NOT NULL"
    if e.tipo == "biblioteca":
        return [r[0] for r in s.execute(text(base + " ORDER BY d.id"))]
    if not e.ids:
        raise ErroEpisteme("Selecione ao menos um item para indexar.")
    if e.tipo == "documentos":
        sql = base + " AND d.id IN (SELECT value FROM json_each(:ids))"
        ids = e.ids
    elif e.tipo == "projeto":
        sql = base + " AND d.id IN (SELECT documento_id FROM projeto_documento WHERE projeto_id IN (SELECT value FROM json_each(:ids)))"
        ids = e.ids
    else:
        ids = inv._subcolecoes(s, e.ids) if e.incluir_subcolecoes else e.ids
        sql = base + " AND d.id IN (SELECT documento_id FROM colecao_documento WHERE colecao_id IN (SELECT value FROM json_each(:ids)))"
    return [r[0] for r in s.execute(text(sql + " ORDER BY d.id"), {"ids": json.dumps(ids)})]


def registrar(app: FastAPI, cfg: Configuracao, sessao: Callable, sv: semantica.ServicoSemantico) -> None:
    def _estado(s: Session) -> dict:
        d = sv.estado()
        total = s.execute(text("SELECT COUNT(*) FROM documento WHERE arquivo_sha256 IS NOT NULL")).scalar() or 0
        d["documentos_biblioteca"] = total
        d["requisitos"] = {
            "dependencias": "onnxruntime 1.31, tokenizers 0.23 e numpy 2.4 (extra opcional 'semantica', cerca de 60 MB instalados)",
            "rede": "nenhuma depois da instalação; a busca e a indexação funcionam sem internet",
            "gpu": "não usa GPU",
        }
        return d

    @app.get("/api/semantica")
    def estado_semantica(s: Session = Depends(sessao)):
        return _estado(s)

    @app.put("/api/semantica/configuracao")
    def configurar_semantica(dados: ConfiguracaoSemantica, s: Session = Depends(sessao)):
        mud = {k: v for k, v in dados.model_dump().items() if k in dados.model_fields_set}
        if mud.get("ativa"):
            ok, motivo = sv.dependencias()
            if not ok:
                raise ErroEpisteme(f"Não é possível ativar: {motivo}. Siga o procedimento de ativação do README.")
            sit = sv.situacao_modelo() if not mud.get("modelo") else None
            if mud.get("modelo"):
                pass  # escolha explícita: conferida abaixo
            elif sit["situacao"] == "pronto":
                if not sv.conf.get("modelo") and not sit["por_variavel_de_ambiente"]:
                    mud["modelo"] = sit["a_usar"]  # único modelo válido: a seleção fica gravada
            elif sit["situacao"] == "nenhum_instalado":
                raise ErroEpisteme("Não é possível ativar: nenhum modelo local instalado. Siga o procedimento de ativação do README.")
            else:
                raise ErroEpisteme(f"Não é possível ativar: {sit['mensagem']}.")
        if mud.get("modelo"):
            m = next((x for x in semantica.modelos_instalados(cfg, incluir_incompletos=True) if x["id"] == mud["modelo"]), None)
            if m is None:
                raise ErroEpisteme("Modelo não instalado.")
            if not m["completo"]:
                raise ErroEpisteme(f"Instalação incompleta do modelo {m['id']}: {', '.join(m['problemas'])}. Execute de novo o procedimento de ativação.")
        perfil_antes = sv.conf.get("perfil")
        semantica.salvar_configuracao(cfg, **mud)
        if "perfil" in mud and mud["perfil"] != perfil_antes:
            sv.descarregar()  # o número de núcleos vale a partir da próxima carga do modelo
        if mud.get("ativa") is False or "modelo" in mud:
            sv.descarregar()
        if {"ativa", "modelo", "perfil"} & set(mud):
            sv.limpar_falha()  # nova tentativa explícita do pesquisador
        auditoria.registrar(s, "semantica_configurada", "configuracao", "semantica", json.dumps(mud, ensure_ascii=False))
        s.commit()
        sv.notificar()
        return _estado(s)

    @app.post("/api/semantica/indexar")
    def indexar_semantica(dados: EscopoIndexacao, s: Session = Depends(sessao)):
        if not sv.conf.get("ativa"):
            raise ErroEpisteme("Ative a busca semântica antes de indexar.")
        ids = resolver_ids(s, dados)
        fila = sv.enfileirar(ids)
        auditoria.registrar(s, "semantica_indexacao_pedida", "configuracao", "semantica", f"{dados.tipo}: {len(ids)} documento(s)")
        s.commit()
        return {"enfileirados": len(ids), "fila": fila, **_estado(s)}

    @app.post("/api/semantica/pausar")
    def pausar_semantica(s: Session = Depends(sessao)):
        sv.pausar()
        return _estado(s)

    @app.post("/api/semantica/retomar")
    def retomar_semantica(s: Session = Depends(sessao)):
        sv.retomar()
        return _estado(s)

    @app.post("/api/semantica/cancelar")
    def cancelar_semantica(s: Session = Depends(sessao)):
        n = sv.cancelar()
        return {"removidos_da_fila": n, **_estado(s)}

    @app.post("/api/semantica/descarregar")
    def descarregar_modelo(s: Session = Depends(sessao)):
        sv.descarregar()
        return _estado(s)

    @app.post("/api/semantica/reconstruir")
    def reconstruir_indice(s: Session = Depends(sessao)):
        """Apaga apenas o índice semântico (camada de recuperação). Documentos, textos, registros
        científicos e execuções históricas não são tocados."""
        sv.reconstruir()
        auditoria.registrar(s, "semantica_indice_apagado", "configuracao", "semantica", "índice semântico apagado para reconstrução")
        s.commit()
        return _estado(s)
