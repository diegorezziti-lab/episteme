export interface Projeto {
  id: string;
  titulo: string;
  tipo: string;
  descricao: string | null;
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
}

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
