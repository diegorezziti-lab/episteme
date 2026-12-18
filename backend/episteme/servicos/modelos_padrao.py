"""Modelos (templates) fornecidos pelo programa: seis modalidades de fichamento (PRD) e matrizes
de evidências (EVI-001). Modelos próprios do pesquisador ficam em ``modelo_registro``.

Os campos são sugestões de estrutura: nenhum é obrigatório e nenhum é preenchido automaticamente.
"""

from __future__ import annotations

ROTULOS_CAMPOS = {
    "autor_ano": "Autor/ano",
    "sintese": "Síntese autoral",
    "conceitos": "Conceitos",
    "observacoes_criticas": "Observações críticas",
    "contribuicao": "Contribuição",
    "limitacoes": "Limitações",
    "relacao_objetivos": "Relação com os objetivos da pesquisa",
    "observacoes": "Observações",
    "ideias_principais": "Ideias principais",
    "argumentos_centrais": "Argumentos centrais",
    "conclusoes": "Conclusões do autor",
    "pontos_fortes": "Pontos fortes",
    "objetivo": "Objetivo do estudo",
    "delineamento": "Delineamento",
    "participantes": "Participantes",
    "instrumentos": "Instrumentos",
    "procedimentos": "Procedimentos",
    "analise": "Análise dos dados",
    "resultados": "Resultados",
    "qualidade": "Avaliação metodológica (do pesquisador)",
    "tema": "Tema",
    "relacao_temas": "Relação entre temas",
    "palavras_chave": "Palavras-chave",
}

MODALIDADES = {
    "bibliografico": {
        "nome": "Fichamento bibliográfico",
        "descricao": "Visão geral da obra: referência, síntese e contribuição.",
        "campos": ["autor_ano", "palavras_chave", "sintese", "contribuicao", "relacao_objetivos", "observacoes"],
    },
    "conteudo": {
        "nome": "Fichamento de conteúdo",
        "descricao": "Ideias, argumentos e conceitos centrais do texto.",
        "campos": ["autor_ano", "ideias_principais", "argumentos_centrais", "conceitos", "conclusoes", "sintese"],
    },
    "citacoes": {
        "nome": "Fichamento de citações",
        "descricao": "Citações diretas localizadas, com comentário separado do texto do autor.",
        "campos": ["autor_ano", "observacoes"],
    },
    "critico": {
        "nome": "Fichamento crítico",
        "descricao": "Síntese e avaliação crítica do pesquisador.",
        "campos": ["autor_ano", "sintese", "pontos_fortes", "observacoes_criticas", "limitacoes", "contribuicao",
                   "relacao_objetivos"],
    },
    "metodologico": {
        "nome": "Fichamento metodológico",
        "descricao": "Delineamento, participantes, instrumentos e resultados (campos manuais; sem pontuação automática).",
        "campos": ["autor_ano", "objetivo", "delineamento", "participantes", "instrumentos", "procedimentos", "analise",
                   "resultados", "limitacoes", "qualidade"],
    },
    "tematico": {
        "nome": "Fichamento temático",
        "descricao": "Trechos e interpretações organizados por tema.",
        "campos": ["tema", "autor_ano", "sintese", "relacao_temas", "relacao_objetivos"],
    },
}

DELINEAMENTOS = [
    "Experimental", "Quase-experimental", "Transversal", "Longitudinal", "Caso-controle", "Coorte", "Qualitativo",
    "Métodos mistos", "Estudo de caso", "Revisão sistemática", "Revisão de escopo", "Revisão narrativa",
    "Documental", "Teórico", "Outro",
]
_ESTADO = {"id": "estado", "nome": "Estado de revisão", "tipo": "estado_revisao"}

MATRIZES = {
    "caracterizacao_estudos": {
        "nome": "Caracterização de estudos",
        "colunas": [
            {"id": "documento", "nome": "Documento", "tipo": "documento"},
            {"id": "autor_ano", "nome": "Autor/ano", "tipo": "texto"},
            {"id": "objetivo", "nome": "Objetivo", "tipo": "texto"},
            {"id": "delineamento", "nome": "Delineamento", "tipo": "selecao", "opcoes": DELINEAMENTOS},
            {"id": "participantes", "nome": "Participantes", "tipo": "texto"},
            {"id": "instrumentos", "nome": "Instrumentos", "tipo": "texto"},
            {"id": "metodo", "nome": "Método", "tipo": "texto"},
            {"id": "resultados", "nome": "Resultados", "tipo": "trecho"},
            {"id": "limitacoes", "nome": "Limitações", "tipo": "texto"},
            {"id": "qualidade", "nome": "Qualidade metodológica (avaliação do pesquisador)", "tipo": "texto"},
            _ESTADO,
        ],
    },
    "revisao_literatura": {
        "nome": "Matriz de revisão de literatura",
        "colunas": [
            {"id": "documento", "nome": "Documento", "tipo": "documento"},
            {"id": "autor_ano", "nome": "Autor/ano", "tipo": "texto"},
            {"id": "tema", "nome": "Tema", "tipo": "texto"},
            {"id": "achados", "nome": "Principais achados", "tipo": "trecho"},
            {"id": "contribuicao", "nome": "Contribuição", "tipo": "texto"},
            {"id": "lacunas", "nome": "Lacunas", "tipo": "texto"},
            {"id": "relacao", "nome": "Relação com a pesquisa", "tipo": "texto"},
            _ESTADO,
        ],
    },
    "conceitual": {
        "nome": "Matriz conceitual",
        "colunas": [
            {"id": "conceito", "nome": "Conceito", "tipo": "conceito"},
            {"id": "documento", "nome": "Documento", "tipo": "documento"},
            {"id": "autor_ano", "nome": "Autor/ano", "tipo": "texto"},
            {"id": "definicao", "nome": "Definição", "tipo": "trecho"},
            {"id": "referencial", "nome": "Referencial teórico", "tipo": "texto"},
            {"id": "relacoes", "nome": "Convergências e divergências", "tipo": "texto"},
            {"id": "observacoes", "nome": "Observações", "tipo": "texto"},
        ],
    },
    "argumentos": {
        "nome": "Matriz de argumentos",
        "colunas": [
            {"id": "argumento", "nome": "Argumento", "tipo": "texto"},
            {"id": "documento", "nome": "Documento", "tipo": "documento"},
            {"id": "evidencia", "nome": "Evidência", "tipo": "trecho"},
            {"id": "relacao", "nome": "Relação", "tipo": "selecao", "opcoes": ["Favorável", "Contrária", "Contextual", "Limitadora"]},
            {"id": "nota", "nome": "Nota autoral", "tipo": "texto"},
        ],
    },
    "documental": {
        "nome": "Matriz de evidências documentais",
        "colunas": [
            {"id": "documento", "nome": "Documento", "tipo": "documento"},
            {"id": "emissor", "nome": "Emissor/tipo", "tipo": "texto"},
            {"id": "data", "nome": "Data", "tipo": "data"},
            {"id": "dispositivo", "nome": "Dispositivo ou trecho", "tipo": "trecho"},
            {"id": "tema", "nome": "Tema", "tipo": "texto"},
            {"id": "interpretacao", "nome": "Interpretação do pesquisador", "tipo": "texto"},
            _ESTADO,
        ],
    },
    "livre": {
        "nome": "Modelo livre",
        "colunas": [
            {"id": "documento", "nome": "Documento", "tipo": "documento"},
            {"id": "observacao", "nome": "Observação", "tipo": "texto"},
        ],
    },
}

# EVI-007: campos de fichamento que alimentam colunas de mesmo sentido numa matriz
MAPA_FICHAMENTO_COLUNA = {
    "autor_ano": "autor_ano", "objetivo": "objetivo", "delineamento": "delineamento",
    "participantes": "participantes", "instrumentos": "instrumentos", "procedimentos": "metodo",
    "resultados": "resultados", "limitacoes": "limitacoes", "qualidade": "qualidade", "tema": "tema",
    "contribuicao": "contribuicao", "sintese": "observacao", "relacao_objetivos": "relacao",
}
