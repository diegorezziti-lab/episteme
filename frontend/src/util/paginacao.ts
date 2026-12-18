// Apresentação da localização editorial (INT-001). Nunca infere: só mostra o que foi registrado
// pelo pesquisador ou declarado no arquivo, e diz quando a página editorial é desconhecida.
import type { LocalEditorial } from "../tipos";

export function intervalo(inicio: string | null | undefined, fim: string | null | undefined): string {
  if (!inicio) return "";
  return fim && fim !== inicio ? `p. ${inicio}–${fim}` : `p. ${inicio}`;
}

export function rotuloLocalEditorial(le: LocalEditorial | undefined): { texto: string; confiavel: boolean } {
  if (!le) return { texto: "página editorial não identificada", confiavel: false };
  switch (le.origem) {
    case "destaque":
      return { texto: `${intervalo(le.inicio, le.fim)} (registrada neste destaque)`, confiavel: true };
    case "paginacao_confirmada":
      return { texto: `${intervalo(le.inicio, null)} (paginação do documento)`, confiavel: true };
    case "ambigua":
      return { texto: `ambígua: a página física contém ${intervalo(le.inicio, le.fim)}`, confiavel: false };
    case "sem_numero":
      return { texto: "página sem número editorial", confiavel: true };
    default:
      return { texto: "página editorial não identificada", confiavel: false };
  }
}

export const ROTULOS_ORIGEM_PAGINACAO: Record<string, string> = {
  pesquisador: "Registrada pelo pesquisador",
  declarada_arquivo: "Declarada no arquivo (rótulo do PDF)",
  nao_identificada: "Não identificada",
};
