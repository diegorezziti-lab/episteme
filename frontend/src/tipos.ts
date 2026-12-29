export interface Projeto {
  id: string;
  titulo: string;
  tipo: string;
  descricao: string | null;
  nome_curto: string | null;
  arquivado: boolean;
  criado_em: string;
  atualizado_em: string;
  num_notas: number;
  num_documentos: number;
}

export interface Nota {
  id: string;
  projeto_id: string;
  titulo: string;
  corpo: string;
  criado_em: string;
  atualizado_em: string;
}

export interface Metadados {
  titulo: string | null;
  autores: string[] | null;
  ano: string | null;
  tipo_documento: string | null;
  edicao: string | null;
  idioma: string | null;
  doi: string | null;
  isbn: string | null;
  periodico: string | null;
  volume: string | null;
  numero: string | null;
  paginas: string | null;
  editora: string | null;
  local_publicacao: string | null;
  url: string | null;
  emissor: string | null;
  numero_norma: string | null;
  data_publicacao: string | null;
  vigencia: string | null;
  observacoes: string | null;
  versao_documental?: string | null;
  issn?: string | null;
  data_disponibilizacao?: string | null;
  outros_identificadores?: string | null;
  numero_paginas?: string | null;
  organizadores?: string[] | null;
  editores?: string[] | null;
  versao?: number | null;
  origem?: string | null;
  editado_em?: string | null;
}

export interface Documento {
  id: string;
  criado_em: string;
  nome_original: string | null;
  sha256: string | null;
  tamanho: number | null;
  num_paginas: number | null;
  metadados: Metadados;
  projetos: string[];
  colecoes: string[];
  etiquetas: string[];
  indexacao: Indexacao | null;
  campos_faltantes: string[];
  sugestoes_pendentes: number;
  possiveis_duplicatas: string[];
  pesquisabilidade?: Pesquisabilidade | null;
  nome_exibicao?: string | null;
  titulo_provisorio?: boolean;
  alertas?: string[];
}

export interface Pesquisabilidade {
  estado: "aguardando" | "indexando" | "pesquisavel" | "parcial" | "requer_ocr" | "interrompida" | "falha" | "sem_arquivo";
  rotulo: string;
  total_paginas: number | null;
  paginas_processadas: number;
  paginas_pesquisaveis: number;
  paginas_sem_texto: number;
  paginas_ocr: number;
}

export interface Indexacao {
  estado: "pendente" | "processando" | "concluido" | "erro" | "cancelado";
  paginas_processadas: number;
  total_paginas: number | null;
  paginas_sem_texto: number;
  paginas_problema: number;
  mensagem: string | null;
  extrator: string | null;
}

export interface ResumoIndexacao {
  pendentes: number;
  processando: number;
  concluidos: number;
  erros: number;
  cancelados: number;
  atual: { documento_id: string; paginas_processadas: number; total_paginas: number | null; titulo?: string | null } | null;
  pausado?: boolean;
  fila?: { documento_id: string; estado: string; paginas_processadas: number; total_paginas: number | null; mensagem: string | null; titulo?: string | null }[];
  variantes_pendentes?: number;
}

export interface Sugestao {
  id: string;
  documento_id: string;
  campo: string;
  valor: string | string[];
  origem: "info_pdf" | "texto_pdf" | "heuristica_idioma" | string;
  detalhe: string | null;
  estado: "pendente" | "aceita" | "rejeitada";
}

export interface Agrupador {
  id: string;
  nome: string;
  cor?: string;
  pai_id?: string | null;
  num_documentos: number;
}

export interface LocalEditorial {
  inicio: string | null;
  fim: string | null;
  origem: "destaque" | "paginacao_confirmada" | "ambigua" | "sem_numero" | "desconhecida";
  sugestao: { inicio: string; motivo: string } | null;
  rotulo_declarado?: string | null;
}

export interface PaginaEditorialInfo {
  pagina_fisica: number;
  rotulo_declarado: string | null;
  inicio: string | null;
  fim: string | null;
  sem_numero: boolean;
  origem: "pesquisador" | "declarada_arquivo" | "nao_identificada";
  confirmada: boolean;
}

export interface Paginacao {
  total: number;
  contagem: Record<string, number>;
  paginas: PaginaEditorialInfo[];
}

export interface IndexacaoDetalhe {
  estado: string;
  situacao: string;
  mensagem: string | null;
  total_paginas: number | null;
  paginas_processadas: number;
  paginas_pesquisaveis: number;
  paginas_sem_texto: number[];
  paginas_com_problema: number[];
  paginas_nao_processadas: number;
  hifenizacoes_presumidas: number;
  hifenizacoes_ambiguas: number;
  extrator: string | null;
  motivos: string[];
}

export interface CorDestaque { cor: string; significado: string }

export interface Destaque {
  id: string;
  projeto_id: string | null;
  documento_id: string;
  pagina: number;
  cor: string;
  trecho: string;
  retangulos: number[][];
  criado_em: string;
  pagina_editorial_inicio?: string | null;
  pagina_editorial_fim?: string | null;
  origem_destaque_id?: string | null;
  local_editorial?: LocalEditorial;
}

export interface Anotacao {
  id: string;
  projeto_id: string | null;
  documento_id: string;
  destaque_id: string | null;
  pagina: number | null;
  texto: string;
  criado_em: string;
  atualizado_em: string;
  origem_anotacao_id?: string | null;
  origem?: { existe: boolean; criado_em?: string; texto_original_atual_difere?: boolean };
}

export interface Segmento { texto: string; realce: boolean }

export interface TipoPagina { tipo: "referencias" | "pre_textual" | "corpo"; motivo: string | null }
export interface DiagnosticoRecuperacao {
  composicao?: { so_lexical: number; so_semantico: number; ambos: number };
  similaridade?: { paginas: number; maxima: number; mediana: number; minima: number };
  termos_consulta?: { paginas_semanticas: number; com_algum_termo: number; com_termo_discriminativo?: number; paginas_biblioteca?: number;
    por_termo: { termo: string; paginas: number; paginas_biblioteca?: number; idf?: number | null; discriminativo?: boolean }[] };
  aviso_termos?: string;
}
export interface FiltrosRecuperacao { ignorar_funcionais?: boolean; ocultar_tipos?: string[]; exigir_termo?: boolean; termos_discriminativos?: boolean; similaridade_minima?: number }
export interface Filtragem { filtros?: FiltrosRecuperacao; descricao?: string[]; antes: number; depois: number; ocultadas: Record<string, number>; ocultar_tipos?: string[]; termos_discriminativos?: string[]; aviso_discriminativos?: string }
export interface PalavrasFuncionais {
  consulta: string; ignoradas: string[]; aplicado: boolean; motivo: string | null;
  /** 008: removidas | preservadas_sintaxe | nenhuma (ausente em registros anteriores) */
  situacao?: "removidas" | "preservadas_sintaxe" | "nenhuma"; preservadas?: { palavra: string; motivo: string }[];
}

export interface ResultadoBusca {
  tipo_pagina?: TipoPagina;
  por_termo?: { texto: string; tipo: string; ocorrencias: number }[] | null;
  documento_id: string;
  titulo: string | null;
  pagina: number;
  rotulo: string | null;
  origem_texto: string;
  estado_pagina: string;
  trecho: Segmento[];
  ocorrencias: number | null;
  sequencia_exata?: number | null;
  pagina_editorial?: { inicio: string | null; fim: string | null; origem: string; confirmada: boolean } | null;
  somente_variante?: boolean;
  // 006-D: busca semântica/híbrida na tela Busca
  trecho_semantico?: boolean;
  origens?: string[];
  similaridade?: number | null;
  continua_na_pagina?: number | null;
  posicao?: number;
}

export interface ItemBusca { tipo: "expressao" | "palavra"; texto: string; palavras: string[]; prefixo: boolean }

export interface GrupoBusca {
  documento_id: string;
  titulo: string | null;
  paginas_encontradas: number;
  ocorrencias: number | null;
  paginas: ResultadoBusca[];
}

export interface Cobertura {
  documentos_no_escopo: number;
  documentos_indexados: number;
  nao_indexados: { documento_id: string; titulo: string | null; estado: string; paginas_processadas: number; total_paginas: number | null }[];
  paginas_sem_texto: number;
  paginas_com_problema: number;
}

export interface RespostaBusca {
  consulta: string;
  modo: "exata" | "palavras" | "misto" | "mecanismo";
  mecanismo?: "semantico" | "hibrido";
  rotulo_mecanismo?: string;
  aviso?: string;
  limite_operacional?: string | null;
  cobertura_semantica?: { documentos_no_escopo: number; documentos_indexados: number; trechos_divergentes_ignorados: number; k: number; trechos_recuperados: number } | null;
  parametros?: { k?: number; modelo?: string; revisao_modelo?: string; fusao?: { metodo: string; k: number } | null; consulta_semantica?: string; processador?: string };
  itens: ItemBusca[];
  termos: string[];
  total: number;
  total_paginas: number;
  total_documentos: number;
  total_ocorrencias: number | null;
  contagem_parcial: boolean;
  agrupado: boolean;
  resultados: ResultadoBusca[];
  grupos?: GrupoBusca[];
  cobertura: Cobertura;
  consulta_original?: string;
  consulta_lexical?: string | null;
  diagnostico?: DiagnosticoRecuperacao | null;
  filtragem?: Filtragem | null;
  palavras_funcionais?: PalavrasFuncionais | null;
  aviso_operadores?: string | null;
}

export const ROTULOS_CAMPO: Record<string, string> = {
  titulo: "Título", autores: "Autores", ano: "Ano", tipo_documento: "Tipo", idioma: "Idioma",
  doi: "DOI", isbn: "ISBN", editora: "Editora", periodico: "Periódico", volume: "Volume",
  numero: "Número", paginas: "Páginas (editoriais)", data_publicacao: "Data de publicação",
  data_disponibilizacao: "Disponibilização em repositório", versao_documental: "Versão documental",
  issn: "ISSN", outros_identificadores: "Outros identificadores",
  organizadores: "Organizadores", editores: "Editores",
};

export const ROTULOS_VERSAO_DOCUMENTAL: Record<string, string> = {
  versao_editorial: "Versão editorial (publicada)",
  manuscrito_aceito: "Manuscrito aceito (do autor)",
  manuscrito_autor: "Manuscrito do autor (submetido)",
  preprint: "Preprint",
  outra: "Outra",
};

export const ROTULOS_ORIGEM: Record<string, string> = {
  info_pdf: "Propriedades internas do PDF",
  texto_pdf: "Texto do próprio PDF",
  heuristica_idioma: "Estimativa automática de idioma",
  crossref: "Crossref (consulta externa por DOI)",
};

export const ROTULOS_INDEXACAO: Record<string, string> = {
  pendente: "Aguardando indexação",
  processando: "Indexando",
  concluido: "Pesquisável",
  erro: "Erro na indexação",
  cancelado: "Indexação interrompida",
  sem_registro: "Não indexado",
};

export const CORES_DESTAQUE = ["amarelo", "verde", "azul", "rosa"] as const;

export interface ResultadoImportacao {
  nome: string;
  status: "importado" | "duplicado" | "erro";
  documento_id: string | null;
  mensagem: string | null;
  num_paginas: number | null;
}

export interface Backup {
  nome: string;
  tamanho: number;
  modificado_em: string;
}

export interface EstadoSistema {
  versao: string;
  pasta_dados: string;
  pasta_sincronizada: boolean;
  revisao_esquema: string | null;
  fts5_disponivel: boolean;
  tema: Tema;
  ultimo_backup: Backup | null;
  reinicio_necessario: boolean;
  ia: { disponivel: boolean; motivo: string };
  tipos_projeto: string[];
  tipos_documento: string[];
  encerramento_disponivel: boolean;
}

export type Tema = "claro" | "escuro" | "automatico";

export const ROTULOS_TIPO_PROJETO: Record<string, string> = {
  mestrado_profissional: "Mestrado profissional",
  mestrado_academico: "Mestrado acadêmico",
  doutorado: "Doutorado",
  artigo: "Artigo",
  revisao: "Revisão de literatura",
  pesquisa_institucional: "Pesquisa institucional",
  relatorio: "Relatório",
  livre: "Livre",
};

export const ROTULOS_TIPO_DOCUMENTO: Record<string, string> = {
  artigo: "Artigo",
  livro: "Livro",
  capitulo: "Capítulo de livro",
  tese_dissertacao: "Tese ou dissertação",
  norma: "Norma ou legislação",
  relatorio: "Relatório",
  documento_institucional: "Documento institucional",
  outro: "Outro",
};


// ---------------- v0.3.0 ----------------
export interface Fonte {
  id: string;
  documento_id: string | null;
  documento_titulo?: string | null;
  arquivo_sha256: string | null;
  pagina: number | null;
  pagina_editorial: string | null;
  pagina_editorial_origem: string;
  trecho: string;
  origem_texto: string;
  destaque_id: string | null;
  verificacao: string;
  verificacao_detalhe: string | null;
  verificado_em: string | null;
  conferido_em: string | null;
  conferencia_nota: string | null;
  conferencia_resultado?: "confere" | "diverge" | null;
  conferencia_justificativa?: string | null;
  conferencia_verificacao?: string | null;
  divergente?: boolean;
  versao?: number;
  origem_fonte_id?: string | null;
  nota?: string | null;
  integridade?: Integridade;
  usos?: { modulo: string; id: string; titulo: string; projeto_id: string | null }[];
  equivalentes?: number;
  formato_citacao?: "curta" | "longa" | null;
  formato?: { longa: boolean; criterio: "pesquisador" | "automatico" | "estimativa"; limitrofe: boolean; caracteres: number; descricao: string };
}
export interface Integridade { estado: "valida" | "bloqueada" | "nao_se_aplica"; motivos: string[]; exige_justificativa: boolean }

export interface FonteEntrada {
  reutilizar_fonte_id?: string | null;
  documento_id?: string | null;
  pagina?: number | null;
  trecho?: string;
  pagina_editorial?: string | null;
  destaque_id?: string | null;
}

export interface TrechoFichamento {
  id: string;
  ordem: number;
  tipo: string;
  rotulo_tipo: string;
  texto: string;
  autoral: boolean;
  fonte: Fonte | null;
  integridade?: Integridade;
  chamada?: { texto: string; pendencias: string[] };
}

export interface ResumoFichamento {
  id: string;
  titulo: string;
  modalidade: string;
  projeto_id: string | null;
  documento_id: string | null;
  documento_titulo: string | null;
  temas: string[];
  estado_revisao: string;
  versao: number;
  origem_fichamento_id: string | null;
  num_trechos: number;
  autor_ano: string | null;
  atualizado_em: string;
}

export interface Referencia { documento_id: string | null; texto: string; completa: boolean; pendencias: string[]; segmentos: { texto: string; negrito: boolean }[] }

export interface Fichamento extends ResumoFichamento {
  campos: Record<string, string>;
  referencia: Referencia | null;
  origem: { id: string; titulo: string | null; projeto_id: string | null; removido?: boolean } | null;
  trechos: TrechoFichamento[];
}

export interface ModeloFichamento { id: string; modalidade: string; nome: string; descricao?: string | null; sistema: boolean; campos: { id: string; nome: string }[] }

export interface ColunaMatriz { id: string; nome: string; tipo: string; opcoes?: string[]; largura?: number }

export interface CelulaMatriz {
  id: string;
  valor: string | number | null;
  natureza: "documental" | "autoral" | "metadado" | "nao_informada";
  observacao: string | null;
  versao: number;
  estado_preenchimento?: "preenchida" | "vazia" | "nao_informado" | "nao_aplicavel";
  fontes: Fonte[];
  sem_suporte_documental: boolean;
  coluna_removida: boolean;
  exibicao: string | null;
}

export interface Matriz {
  id: string;
  projeto_id: string;
  titulo: string;
  modelo: string | null;
  descricao: string | null;
  colunas: ColunaMatriz[];
  versao: number;
  origem_matriz_id: string | null;
  linhas: { id: string; ordem: number; documento_id: string | null; documento_titulo: string | null; fichamento_id: string | null; celulas: Record<string, CelulaMatriz> }[];
}

export interface Definicao { id: string; texto: string; natureza: string; autor: string | null; ano: string | null; referencial: string | null; observacoes: string | null; fonte: Fonte | null; integridade?: Integridade }
export interface Conceito { id: string; projeto_id: string; nome: string; observacoes: string | null; versao: number; origem_conceito_id: string | null; definicoes: Definicao[]; relacoes: { id: string; origem_id: string; destino_id: string; tipo: string; nota: string | null }[] }
export interface Argumento {
  id: string; projeto_id: string; enunciado: string; observacoes: string | null; versao: number; origem_argumento_id: string | null;
  evidencias: Record<string, { id: string; relacao: string; nota: string | null; fonte: Fonte | null; integridade?: Integridade }[]>;
  contagens: Record<string, number>;
  aviso_contagem: string;
  notas: { id: string; tipo: string; texto: string; criado_em: string }[];
}

export const ROTULOS_MODALIDADE: Record<string, string> = {
  bibliografico: "Bibliográfico", conteudo: "De conteúdo", citacoes: "De citações", critico: "Crítico",
  metodologico: "Metodológico", tematico: "Temático",
};
export const ROTULOS_TRECHO: Record<string, string> = {
  citacao_direta: "Citação direta", parafrase: "Paráfrase", sintese: "Síntese", interpretacao: "Interpretação",
  comentario_critico: "Comentário crítico", hipotese: "Hipótese", questao: "Questão",
};
export const ROTULOS_ESTADO_REVISAO: Record<string, string> = { rascunho: "Rascunho", em_revisao: "Em revisão", revisado: "Revisado" };
export const ROTULOS_VERIFICACAO: Record<string, string> = {
  nao_verificada: "Não verificada", localizada: "Localizada no texto extraído", localizada_normalizada: "Localizada após normalização",
  ambigua: "Correspondência ambígua", ocr: "Texto de OCR", nao_localizada: "Não localizada",
};
export const ROTULOS_EDITORIAL: Record<string, string> = {
  pesquisador_trecho: "confirmada para este trecho", paginacao_confirmada: "paginação confirmada", sem_numero: "sem numeração editorial",
  ambigua: "página dupla: não confirmada", declarada_arquivo: "rótulo do PDF, não conferido", nao_identificada: "não identificada",
  pesquisador: "paginação confirmada",
};
export const ROTULOS_NATUREZA: Record<string, string> = { documental: "Documental", autoral: "Autoral (pesquisador)", metadado: "Metadados aprovados", nao_informada: "Não informada" };
export const ROTULOS_PREENCHIMENTO: Record<string, string> = { preenchida: "Preenchida", vazia: "Vazia (ainda não trabalhada)", nao_informado: "Não informado pela fonte", nao_aplicavel: "Não se aplica" };

// ---------------- Investigação (006-B) ----------------
export interface ValidacaoExpressao { valida: boolean; erro: string | null; posicao: number | null; expressao_fts?: string | null; interpretacao?: string | null; termos?: string[]; aviso_operadores?: string | null; funcionais?: string[] }
export interface EscopoInvestigacao {
  base: "biblioteca" | "projeto"; colecoes: string[]; incluir_subcolecoes: boolean; etiquetas: string[]; documentos: string[];
  tipos: string[]; ano_inicio: string | null; ano_fim: string | null;
}
export interface ExecucaoBusca {
  id: string; investigacao_id: string; estrategia_id: string | null; estrategia_nome: string; estrategia_versao: number;
  expressao: string; expressao_fts: string; mecanismo: string; escopo_texto: string | null; escopo: Record<string, unknown>;
  documentos_no_escopo: number | null; total_paginas: number; total_documentos: number; resultados_guardados: number; truncada: boolean;
  cobertura: Cobertura | null; aviso_cobertura: string | null; corpus: { assinatura: string; documentos: number; paginas_indexadas: number } | null;
  versao_episteme: string | null; revisao_esquema: string | null; duracao_ms: number | null; criado_em: string; reexecucao_de: string | null;
  registro?: { titulo: string; campos: { rotulo: string; valor: string }[] }[];
  corpus_mudou?: boolean;
  paginas_acessiveis?: number; instantaneo_parcial?: boolean; parametros?: ParametrosExecucao;
}
export interface ParametrosExecucao {
  mecanismo?: string; consulta_semantica?: string; k?: number; modelo?: string | null; repositorio?: string | null; revisao_modelo?: string | null;
  dimensao?: number | null; quantizacao?: string; similaridade?: string; perfil?: string | null; limite_operacional?: string;
  fusao?: { metodo: string; k: number; empate: string };
  cobertura_semantica?: { documentos_no_escopo: number; documentos_indexados: number; trechos_divergentes_ignorados: number; k: number; trechos_recuperados: number };
  filtros?: FiltrosRecuperacao; filtragem?: Filtragem; palavras_funcionais?: PalavrasFuncionais; diagnostico?: DiagnosticoRecuperacao;
}
export interface EstrategiaBusca {
  id: string; investigacao_id: string; nome: string; expressao: string; termos: Record<string, string[]>; escopo: EscopoInvestigacao;
  escopo_texto: string; notas: string | null; versao: number; validacao: ValidacaoExpressao; ultima_execucao: ExecucaoBusca | null;
  mecanismo: "lexical" | "semantico" | "hibrido"; parametros: { consulta_semantica?: string; k?: number; filtros?: FiltrosRecuperacao };
}
export interface Investigacao {
  id: string; projeto_id: string; titulo: string; modelo: string; modelo_nome: string; questao: string | null; objetivo: string | null;
  problema: string | null; hipoteses: string | null; conceitos_centrais: string[]; referenciais: string[];
  observacoes_metodologicas: string | null; protocolo: Record<string, string>; campos_protocolo: { id: string; nome: string }[];
  estado: string; rotulo_estado: string; arquivada: boolean; versao: number; origem_investigacao_id: string | null;
  criado_em: string; atualizado_em: string; estrategias?: EstrategiaBusca[]; num_execucoes?: number; num_estrategias?: number; aviso_modelo?: string;
}
export interface ClassificacaoInv { classe: string; rotulo: string; justificativa: string | null; nota: string | null; registrada: boolean; versao?: number }
export interface ResultadoInv {
  tipo_pagina?: TipoPagina;
  id: string | null; execucao_id: string; instantaneo?: boolean; texto_igual_ao_da_execucao?: boolean | null;
  preservado_apos_execucao?: boolean; preservado_em?: string | null; trecho_recuperado_agora?: boolean; comparacao_texto?: "página" | "documento" | null;
  posicao_na_execucao?: number | null; aviso_trecho?: string;
  recuperacao?: { origens: string[]; segmento: { inicio: number; fim: number; pagina_fim: number; similaridade?: number } | null } | null; ordem: number; documento_id: string; titulo: string | null; arquivo_sha256: string | null; pagina: number;
  pagina_editorial: { inicio?: string | null; fim?: string | null; origem?: string; confirmada?: boolean } | null;
  origem_texto: string | null; estado_pagina: string | null; pontuacao: number | null; ocorrencias: number | null;
  trecho: Segmento[]; contexto: Segmento[] | null; trecho_sugerido: string | null; classificacao: ClassificacaoInv;
}
export interface CatalogoInvestigacao {
  modelos: { id: string; nome: string; campos: string[] }[]; campos_protocolo: Record<string, string>; listas_termos: Record<string, string>;
  aviso_modelo: string; estados: Record<string, string>; classes: Record<string, string>; tipos_nota: Record<string, string>;
  mecanismos: { nome: string; rotulo: string; disponivel: boolean; motivo: string | null }[]; aviso_contagens: string;
}
export interface VinculoInv {
  id: string; tipo: string; registro_id: string; resultado_id: string | null; execucao_id: string | null; estrategia_id: string | null;
  documento_id: string | null; pagina: number | null; nota: string | null; criado_em: string; registro: Record<string, string | null> | null;
}
export interface NotaInv { id: string; tipo: string; rotulo: string; texto: string; resolvida: boolean; criado_em: string }
