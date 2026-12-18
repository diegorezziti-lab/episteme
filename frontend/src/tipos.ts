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
  atual: { documento_id: string; paginas_processadas: number; total_paginas: number | null } | null;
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

export interface ResultadoBusca {
  documento_id: string;
  titulo: string | null;
  pagina: number;
  rotulo: string | null;
  origem_texto: string;
  estado_pagina: string;
  trecho: Segmento[];
  ocorrencias: number | null;
  sequencia_exata?: number | null;
}

export interface ItemBusca { tipo: "expressao" | "palavra"; texto: string; palavras: string[]; prefixo: boolean }

export interface GrupoBusca {
  documento_id: string;
  titulo: string | null;
  paginas_encontradas: number;
  ocorrencias: number;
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
  modo: "exata" | "palavras" | "misto";
  itens: ItemBusca[];
  termos: string[];
  total: number;
  total_paginas: number;
  total_documentos: number;
  total_ocorrencias: number;
  contagem_parcial: boolean;
  agrupado: boolean;
  resultados: ResultadoBusca[];
  grupos?: GrupoBusca[];
  cobertura: Cobertura;
}

export const ROTULOS_CAMPO: Record<string, string> = {
  titulo: "Título", autores: "Autores", ano: "Ano", tipo_documento: "Tipo", idioma: "Idioma",
  doi: "DOI", isbn: "ISBN", editora: "Editora", periodico: "Periódico", volume: "Volume",
  numero: "Número", paginas: "Páginas (editoriais)", data_publicacao: "Data de publicação",
  data_disponibilizacao: "Disponibilização em repositório", versao_documental: "Versão documental",
  issn: "ISSN", outros_identificadores: "Outros identificadores",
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
