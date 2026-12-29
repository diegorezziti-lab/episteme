
"""Corpus SINTÉTICO de validação da busca semântica (PROMPT 006-C, §16).

Textos escritos para este teste, em estilo acadêmico, sem autores, obras ou dados reais. Não são
fontes bibliográficas e não sustentam nenhuma afirmação científica: servem apenas para comparar
mecanismos de recuperação contra um gabarito definido ANTES da execução.

Situações cobertas: sinônimos e termos próximos (esgotamento × burnout; enfrentamento × coping),
tradução (consulta em inglês, texto em português e vice-versa), mesmos termos em outros contextos
(estresse mecânico, fadiga de materiais, cuidado com viaturas), negação (estudo sem associação) e
documentos sem relação com o tema.
"""

from __future__ import annotations

DOCUMENTOS: dict[str, dict] = {
    "D01": {"titulo": "Estresse ocupacional em policiais militares", "paginas": [
        "As fontes de estresse ocupacional na atividade policial militar incluem escalas extensas, exposição frequente ao risco de "
        "morte, cobrança hierárquica rígida e contato diário com situações de violência. O policiamento ostensivo exige vigilância "
        "contínua e decisões rápidas, o que mantém o organismo em estado de alerta durante grande parte do turno.",
        "Entre as consequências para a saúde mental dos policiais descrevem-se ansiedade persistente, insônia, irritabilidade e "
        "sofrimento psíquico que muitas vezes não é verbalizado. A demora em procurar ajuda especializada agrava o quadro e "
        "aumenta o risco de afastamentos prolongados.",
    ]},
    "D02": {"titulo": "Occupational stress among police officers", "paginas": [
        "Police officers face specific stressors during patrol duty, such as rotating shift work, unpredictable calls, exposure to "
        "violent incidents and organizational pressure from supervisors. Administrative demands and lack of recognition are often "
        "reported as stressful as the operational risks themselves.",
        "Reported outcomes include depressive symptoms, post-traumatic stress symptoms and impaired mental health among officers "
        "with longer exposure to critical incidents. Early identification and access to confidential care are recommended.",
    ]},
    "D03": {"titulo": "Esgotamento profissional em agentes de segurança pública", "paginas": [
        "O esgotamento profissional caracteriza-se por exaustão emocional, despersonalização no trato com o público e sensação de "
        "baixa realização pessoal. Agentes de segurança pública submetidos a jornadas longas relatam cansaço que não melhora com o "
        "descanso e distanciamento afetivo em relação às vítimas atendidas.",
        "Para avaliar a síndrome de burnout utilizam-se inventários padronizados que medem exaustão, cinismo e eficácia profissional. "
        "A interpretação dos escores deve considerar normas locais e o contexto institucional em que o instrumento foi aplicado.",
    ]},
    "D04": {"titulo": "Coping strategies in law enforcement", "paginas": [
        "Coping strategies among law enforcement personnel can be problem-focused, aiming to change the stressful situation, or "
        "emotion-focused, aiming to regulate the emotional response. Seeking social support from colleagues and family is "
        "associated with better adjustment after critical events.",
        "Maladaptive coping, such as excessive alcohol use, emotional suppression and social withdrawal, is associated with worse "
        "mental health outcomes and should be addressed by prevention programs.",
    ]},
    "D05": {"titulo": "Estratégias de enfrentamento entre agentes de segurança", "paginas": [
        "As estratégias de enfrentamento focadas no problema envolvem planejar ações, buscar informações e reorganizar a rotina diante "
        "das exigências do serviço. Já o enfrentamento focado na emoção procura reduzir o desconforto, por exemplo com relaxamento "
        "ou busca de apoio afetivo.",
        "O suporte entre pares, em que colegas treinados oferecem escuta após ocorrências graves, foi descrito como recurso valioso "
        "de enfrentamento, desde que preserve o sigilo e não substitua o atendimento profissional quando necessário.",
    ]},
    "D06": {"titulo": "Psicodinâmica do trabalho e sofrimento", "paginas": [
        "Na perspectiva da psicodinâmica do trabalho, o sofrimento surge do confronto entre o trabalhador e a organização do trabalho. "
        "Quando não há espaço para deliberação coletiva, os trabalhadores constroem defesas coletivas que permitem continuar "
        "trabalhando, mas podem ocultar o sofrimento e impedir a transformação das condições.",
        "A distância entre o trabalho prescrito e o trabalho real exige inteligência prática e mobilização subjetiva. O reconhecimento "
        "pelos pares e pela hierarquia transforma o sofrimento em prazer e sentido, enquanto a falta de reconhecimento favorece o adoecimento.",
    ]},
    "D07": {"titulo": "Produção do cuidado em saúde mental institucional", "paginas": [
        "A produção do cuidado em saúde mental envolve acolhimento, escuta qualificada e construção de vínculo entre profissional e "
        "usuário. O cuidado não se reduz ao procedimento técnico: depende da relação estabelecida e da corresponsabilização pelo "
        "projeto terapêutico.",
        "A articulação com a rede de atenção psicossocial permite encaminhamentos responsáveis e continuidade do acompanhamento. "
        "Serviços institucionais precisam definir fluxos claros para que o trabalhador não se perca entre setores.",
    ]},
    "D08": {"titulo": "Institutional mental health programs for first responders", "paginas": [
        "Employee assistance programs for first responders offer confidential counseling, but stigma remains a major barrier to "
        "help-seeking. Officers fear that disclosing psychological difficulties may affect promotions or lead to removal of their firearm.",
        "Evaluations of peer support programs suggest improvements in perceived support and earlier referral to professional care, "
        "although methodological limitations prevent strong conclusions about effectiveness.",
    ]},
    "D09": {"titulo": "Avaliação psicológica no ingresso em instituições policiais", "paginas": [
        "A avaliação psicológica de candidatos ao ingresso nas instituições policiais combina testes psicológicos, entrevista e análise "
        "de requisitos do cargo. O processo deve descrever previamente o perfil exigido e garantir ao candidato o direito à "
        "informação sobre o resultado.",
        "A qualidade da avaliação depende da validade e da fidedignidade dos instrumentos, da padronização da aplicação e da existência "
        "de normas adequadas à população avaliada. Instrumentos sem estudos de validade não devem fundamentar decisões.",
    ]},
    "D10": {"titulo": "Psychological assessment: validity and reliability", "paginas": [
        "Psychometric properties of tests include reliability, estimated by internal consistency and test-retest coefficients, and "
        "validity, supported by evidence based on content, internal structure and relations to other variables.",
        "Test norms must represent the population in which the instrument is used. Fairness requires examining whether scores have "
        "the same meaning across groups defined by gender, age or region.",
    ]},
    "D11": {"titulo": "Suicídio e prevenção em forças policiais", "paginas": [
        "Entre os fatores de risco para o suicídio em forças policiais citam-se acesso facilitado à arma de fogo, conflitos "
        "familiares, uso abusivo de álcool e sofrimento psíquico prolongado. A ideação suicida frequentemente não é comunicada aos "
        "superiores por receio de punição.",
        "Programas de prevenção incluem capacitação de gestores para reconhecer sinais de alerta, protocolos de encaminhamento e "
        "ações de posvenção junto às equipes após uma perda.",
    ]},
    "D12": {"titulo": "Afastamentos por transtornos mentais", "paginas": [
        "Os afastamentos do trabalho por transtornos mentais representam parcela crescente das licenças médicas concedidas. "
        "Transtornos de ansiedade e episódios depressivos aparecem entre os diagnósticos mais frequentes, com impacto relevante no "
        "absenteísmo das equipes.",
        "O retorno ao trabalho exige planejamento, avaliação da capacidade laboral e, quando necessário, readaptação de função, "
        "evitando que o servidor retorne sem acompanhamento às mesmas condições que contribuíram para o adoecimento.",
    ]},
    "D13": {"titulo": "Tempo de serviço e sintomas de estresse: estudo transversal", "paginas": [
        "Não foi observada associação estatisticamente significativa entre o tempo de serviço e os sintomas de estresse na amostra "
        "estudada. Os resultados não permitem afirmar que policiais mais antigos apresentem mais ou menos estresse do que os recém-ingressos.",
        "Entre as limitações destacam-se o delineamento transversal, a amostra de conveniência e o uso de medidas de autorrelato, "
        "que impedem inferências causais.",
    ]},
    "D14": {"titulo": "Estresse mecânico em estruturas metálicas", "paginas": [
        "O estresse mecânico em vigas de aço resulta de cargas repetidas que provocam tensão e fadiga do material. A fadiga de "
        "materiais leva à formação de microfissuras que se propagam até a ruptura da estrutura.",
        "A corrosão reduz a seção resistente das peças e acelera a falha. Inspeções periódicas e pintura de proteção prolongam a vida útil.",
    ]},
    "D15": {"titulo": "Cuidados na manutenção de viaturas policiais", "paginas": [
        "O cuidado com a frota policial inclui verificação diária de pneus, freios, nível de óleo e iluminação das viaturas. A "
        "manutenção preventiva reduz panes durante o patrulhamento e o custo de reparos.",
        "Registros de quilometragem e de revisões permitem planejar a substituição de peças e a renovação da frota.",
    ]},
    "D16": {"titulo": "Police procedures for traffic enforcement", "paginas": [
        "Traffic enforcement procedures describe how police officers conduct traffic stops, use speed radar devices and document "
        "violations. Officers must position the patrol vehicle safely and communicate clearly with drivers.",
    ]},
    "D17": {"titulo": "Receitas tradicionais do interior paulista", "paginas": [
        "O virado à paulista combina feijão, farinha de mandioca, couve refogada, ovo frito e bisteca. A receita tradicional pede "
        "torresmo crocante e banana empanada como acompanhamento.",
    ]},
    "D18": {"titulo": "Soil erosion in agricultural areas", "paginas": [
        "Soil erosion in agricultural areas is accelerated by removal of vegetation cover and intensive tillage. Contour planting "
        "and terracing reduce runoff and the loss of fertile topsoil.",
    ]},
    "D19": {"titulo": "História da arquitetura colonial", "paginas": [
        "A arquitetura colonial utilizava taipa de pilão, adobe e madeira. As igrejas barrocas concentravam a ornamentação no altar-mor "
        "e na fachada voltada para o largo.",
    ]},
    "D20": {"titulo": "Work psychodynamics: suffering and defense", "paginas": [
        "From a work psychodynamics standpoint, suffering at work emerges from the gap between prescribed tasks and the real activity. "
        "Workers build collective defensive strategies that protect them from suffering but may hinder changes in the organization of work.",
    ]},
    "D21": {"titulo": "Sleep and shift work in police officers", "paginas": [
        "Night shifts and rotating schedules cause sleep deprivation and chronic fatigue among police officers. Fatigue impairs "
        "attention, increases the risk of accidents and is associated with occupational stress and mood symptoms.",
    ]},
    "D22": {"titulo": "Saúde mental de professores da rede pública", "paginas": [
        "A saúde mental de professores da rede pública é afetada por turmas numerosas, violência escolar e desvalorização da carreira. "
        "Relatos de esgotamento e ansiedade são frequentes entre docentes com dupla jornada.",
    ]},
    # 007 (§6.2): páginas que NÃO são corpo do texto, com os mesmos termos das consultas (distratores).
    # Listas de linhas: cada entrada fica em sua própria linha, como em um PDF real. Nenhuma é relevante.
    "D23": {"titulo": "Dissertação sintética: elementos pré-textuais e referências", "paginas": [
        ["Dados Internacionais de Catalogação na Publicação (CIP)", "Autor Sintético",
         "Saúde mental de policiais militares: estresse ocupacional e prevenção do suicídio / Autor Sintético. 2024.",
         "1. Saúde mental. 2. Estresse ocupacional. 3. Policiais militares. 4. Burnout.", "ISBN 000-00-00000-00-0"],
        ["SUMÁRIO", "1 INTRODUÇÃO: SAÚDE MENTAL DE POLICIAIS ........ 11", "2 ESTRESSE OCUPACIONAL NA ATIVIDADE POLICIAL ........ 19",
         "3 SÍNDROME DE BURNOUT E ESTRATÉGIAS DE ENFRENTAMENTO ........ 27", "4 PREVENÇÃO DO SUICÍDIO ........ 35",
         "5 AVALIAÇÃO PSICOLÓGICA E PROGRAMAS DE APOIO ........ 43", "REFERÊNCIAS ........ 51"],
        ["REFERÊNCIAS", "AUTORA, A. Saúde mental de policiais militares. Cidade: Editora Sintética, 2019.",
         "AUTOR, B. Estresse ocupacional na atividade policial. Revista Sintética, v. 1, p. 1-10, 2020.",
         "SOBRENOME, C. Burnout e esgotamento profissional em agentes de segurança. Cidade: Editora, 2018.",
         "TERCEIRO, D. Coping: estratégias de enfrentamento do estresse. Cidade: Editora, 2017.",
         "QUARTO, E. Prevenção do suicídio entre policiais. Revista Sintética, v. 2, p. 5-9, 2021."],
        ["QUINTO, F. Avaliação psicológica de candidatos: validade e fidedignidade dos testes psicológicos. Cidade: Editora, 2016.",
         "SEXTO, G. Programas institucionais de apoio psicológico aos policiais. Cidade: Editora, 2022.",
         "SETIMO, H. Afastamento do trabalho por transtornos mentais. Revista Sintética, v. 3, p. 11-20, 2015.",
         "OITAVO, I. Sofrimento psíquico e psicodinâmica do trabalho. Cidade: Editora, 2014.",
         "NONO, J. Fadiga e privação de sono em turnos noturnos. Revista Sintética, v. 4, p. 2-8, 2023."],
    ]},
    # 008 (§6.1): página MISTA (texto + início das referências) e continuação de referências quebradas
    # em linhas (estilo autor-data em duas colunas); página sobre bombeiros para o operador NOT.
    "D24": {"titulo": "Revisão sintética de intervenções psicológicas para policiais", "paginas": [
        ["Intervenções psicológicas breves para policiais, como treino de manejo do estresse e atenção plena,",
         "mostraram redução moderada de sintomas de estresse e de esgotamento em comparação com grupos de espera.",
         "Os efeitos foram menores em estudos com acompanhamento longo e grupos de controle ativos."],
        ["A qualidade metodológica das intervenções psicológicas avaliadas ainda é limitada e heterogênea,",
         "o que recomenda cautela na adoção institucional e ensaios com acompanhamento de pelo menos um ano.",
         "Programas contínuos parecem preferíveis a ações pontuais após ocorrências críticas.",
         "REFERÊNCIAS",
         "Primeira, A. B., & Segunda, C. (2018). Intervenções psicológicas para policiais: ensaio sintético.",
         "Revista Sintética de Psicologia, 9, 759-770. https://doi.org/10.0000/sintetico.2018.001",
         "Terceira, D. E., Quarta, F., & Quinta, G. (2016). Atenção plena e estresse em policiais:"],
        ["estudo de viabilidade com agentes de segurança. Revista Sintética, 264, 104-115.",
         "Sexta, H. T., Setima, I. W., & Oitava, P. W. (2014). Manejo do estresse em policiais e",
         "recrutas: metanálise sintética. Jornal Sintético de Criminologia, 10, 487-513.",
         "doi:10.0000/sintetico.2014.002",
         "Nona, J. M., & Decima, K. M. (2017). Estresse policial e desfechos de saúde mental.",
         "Revisão Sintética de Saúde Pública, 38, 45-60. https://doi.org/10.0000/sintetico.2017.003"],
    ]},
    "D25": {"titulo": "Saúde mental de bombeiros e policiais em ocorrências", "paginas": [
        "A saúde mental de bombeiros e de policiais que atendem ocorrências com vítimas é afetada pela exposição repetida a "
        "cenas traumáticas, com relatos de insônia e lembranças intrusivas nos dias seguintes ao atendimento.",
    ]},
}

# Consultas com gabarito definido previamente: (documento, página física) relevantes.
# "lexical": expressão booleana que um pesquisador escreveria com as palavras da própria consulta.
CONSULTAS: list[dict] = [
    {"id": "Q01", "consulta": "saúde mental de policiais", "lexical": '"saúde mental" AND (policial OR policiais)',
     "relevantes": [("D01", 2), ("D02", 2), ("D11", 1), ("D12", 1), ("D08", 1)], "situacao": "conceito central"},
    {"id": "Q02", "consulta": "estresse ocupacional na atividade policial", "lexical": "estresse AND (policial OR policiais)",
     "relevantes": [("D01", 1), ("D02", 1), ("D21", 1), ("D13", 1)], "situacao": "conceito central, PT e EN no corpus"},
    {"id": "Q03", "consulta": "occupational stress in police work", "lexical": "stress AND police",
     "relevantes": [("D01", 1), ("D02", 1), ("D21", 1), ("D13", 1)], "situacao": "tradução (consulta em inglês)"},
    {"id": "Q04", "consulta": "síndrome de burnout em agentes de segurança", "lexical": "burnout",
     "relevantes": [("D03", 1), ("D03", 2)], "situacao": "sinônimo (esgotamento profissional)"},
    {"id": "Q05", "consulta": "coping strategies", "lexical": "coping",
     "relevantes": [("D04", 1), ("D04", 2), ("D05", 1), ("D05", 2)], "situacao": "tradução e termo próximo (enfrentamento)"},
    {"id": "Q06", "consulta": "estratégias de enfrentamento do estresse", "lexical": "enfrentamento AND estresse",
     "relevantes": [("D04", 1), ("D04", 2), ("D05", 1), ("D05", 2)], "situacao": "termo próximo (coping)"},
    {"id": "Q07", "consulta": "psicodinâmica do trabalho, sofrimento e defesas coletivas", "lexical": 'psicodinâmica OR "defesas coletivas"',
     "relevantes": [("D06", 1), ("D06", 2), ("D20", 1)], "situacao": "conceito teórico, PT e EN"},
    {"id": "Q08", "consulta": "produção do cuidado e acolhimento em saúde mental", "lexical": '"produção do cuidado" OR acolhimento',
     "relevantes": [("D07", 1), ("D07", 2)], "situacao": "mesmo termo em outro contexto (cuidado com viaturas)"},
    {"id": "Q09", "consulta": "programas institucionais de apoio psicológico aos policiais", "lexical": "programa* AND (psicológico OR psicológicas)",
     "relevantes": [("D08", 1), ("D08", 2), ("D11", 2), ("D07", 2)], "situacao": "práticas institucionais, PT e EN"},
    {"id": "Q10", "consulta": "avaliação psicológica de candidatos ao ingresso", "lexical": '"avaliação psicológica"',
     "relevantes": [("D09", 1), ("D09", 2)], "situacao": "conceito central"},
    {"id": "Q11", "consulta": "validade e fidedignidade dos testes psicológicos", "lexical": "validade AND fidedignidade",
     "relevantes": [("D09", 2), ("D10", 1), ("D10", 2)], "situacao": "tradução (reliability)"},
    {"id": "Q12", "consulta": "prevenção do suicídio", "lexical": "suicídio AND prevenção",
     "relevantes": [("D11", 1), ("D11", 2)], "situacao": "conceito central"},
    {"id": "Q13", "consulta": "afastamento do trabalho por transtorno mental", "lexical": 'afastamento* AND "transtornos mentais"',
     "relevantes": [("D12", 1), ("D12", 2)], "situacao": "variação de número (transtorno/transtornos)"},
    {"id": "Q14", "consulta": "associação entre tempo de serviço e estresse", "lexical": '"tempo de serviço" AND estresse',
     "relevantes": [("D13", 1)], "situacao": "negação (o estudo NÃO encontrou associação)"},
    {"id": "Q15", "consulta": "fadiga e privação de sono em turnos noturnos", "lexical": "fadiga OR sono",
     "relevantes": [("D21", 1)], "situacao": "mesmo termo em outro contexto (fadiga de materiais)"},
    {"id": "Q16", "consulta": "estigma na busca de ajuda psicológica", "lexical": "estigma",
     "relevantes": [("D08", 1)], "situacao": "tradução (stigma, help-seeking)"},
    {"id": "Q17", "consulta": "sofrimento psíquico", "lexical": '"sofrimento psíquico"',
     "relevantes": [("D01", 2), ("D06", 1), ("D11", 1)], "situacao": "conceito próximo (sofrimento no trabalho)"},
    {"id": "Q18", "consulta": "erosão do solo agrícola", "lexical": "erosão",
     "relevantes": [("D18", 1)], "situacao": "documento sem relação com o tema, em inglês"},
    # 008 (§6): página mista, booleana com NOT, ambígua
    {"id": "Q19", "consulta": "intervenções psicológicas para redução do estresse em policiais", "lexical": "intervenções AND policiais",
     "relevantes": [("D24", 1), ("D24", 2)], "situacao": "página mista (corpo + início das referências) e continuação de referências"},
    {"id": "Q20", "consulta": "saúde mental de policiais, exceto bombeiros", "lexical": '"saúde mental" AND (policial OR policiais) NOT bombeiros',
     "relevantes": [("D01", 2), ("D02", 2), ("D11", 1), ("D12", 1), ("D08", 1)], "situacao": "booleana com NOT (D25 menciona bombeiros)"},
    {"id": "Q21", "consulta": "estresse e fadiga", "lexical": "estresse AND fadiga",
     "relevantes": [("D21", 1)], "situacao": "ambígua (fadiga humana × fadiga de materiais em D14)"},
    # 007 (§6.3): controles negativos (assunto ausente do corpus; gabarito vazio)
    {"id": "N01", "consulta": "Fotossíntese e desenvolvimento radicular de plantas tropicais", "lexical": "fotossíntese OR radicular",
     "relevantes": [], "situacao": "controle negativo (assunto ausente)"},
    {"id": "N02", "consulta": "mecânica quântica de partículas subatômicas", "lexical": "quântica OR subatômicas",
     "relevantes": [], "situacao": "controle negativo (assunto ausente)"},
    {"id": "N03", "consulta": "estratégias de marketing digital para pequenas empresas", "lexical": "marketing",
     "relevantes": [], "situacao": "controle negativo (assunto ausente, palavras comuns: estratégias, pequenas)"},
]


def linhas(paragrafo: str, largura: int = 88) -> list[str]:
    import textwrap

    return textwrap.wrap(paragrafo, largura)
