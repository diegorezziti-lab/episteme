// Roteamento mínimo por hash (#/biblioteca, #/projetos/<id>, #/documentos/<id>?pagina=3&busca=x, #/busca?q=...).
import { useEffect, useState } from "react";

export type Rota =
  | { nome: "visao-geral" }
  | { nome: "projetos"; novo?: boolean }
  | { nome: "projeto"; id: string }
  | { nome: "biblioteca" }
  | { nome: "documento"; id: string; pagina?: number; busca?: string }
  | { nome: "busca"; q: string; escopo?: string; docs?: string[]; agrupar?: boolean; ordem?: string; grupos?: string; mecanismo?: string; k?: number }
  | { nome: "configuracoes" }
  | { nome: "fichamentos"; id?: string }
  | { nome: "evidencias"; aba: "matrizes" | "conceitos" | "argumentos"; id?: string }
  | { nome: "revisao"; documento?: string }
  | { nome: "investigacoes"; id?: string; aba?: string };

export function lerRota(hash: string): Rota {
  const bruto = hash.replace(/^#\/?/, "");
  const [caminho, consulta = ""] = bruto.split("?");
  const params = new URLSearchParams(consulta);
  const partes = caminho.split("/").filter(Boolean);
  switch (partes[0]) {
    case "projetos":
      if (partes[1] === "novo") return { nome: "projetos", novo: true };
      return partes[1] ? { nome: "projeto", id: decodeURIComponent(partes[1]) } : { nome: "projetos" };
    case "biblioteca":
      return { nome: "biblioteca" };
    case "documentos": {
      if (!partes[1]) return { nome: "biblioteca" };
      const pagina = parseInt(params.get("pagina") ?? "", 10);
      return {
        nome: "documento",
        id: decodeURIComponent(partes[1]),
        pagina: Number.isFinite(pagina) && pagina > 0 ? pagina : undefined,
        busca: params.get("busca") ?? undefined,
      };
    }
    case "busca":
      return {
        nome: "busca",
        q: params.get("q") ?? "",
        escopo: params.get("escopo") ?? undefined,
        docs: params.get("docs")?.split(",").filter(Boolean),
        agrupar: params.get("agrupar") === "1",
        ordem: params.get("ordem") ?? undefined,
        grupos: params.get("grupos") ?? undefined,
        mecanismo: params.get("mecanismo") ?? undefined,
        k: params.get("k") ? Number(params.get("k")) : undefined,
      };
    case "configuracoes":
      return { nome: "configuracoes" };
    case "fichamentos":
      return { nome: "fichamentos", id: partes[1] ? decodeURIComponent(partes[1]) : undefined };
    case "evidencias": {
      const aba = partes[1] === "conceitos" || partes[1] === "argumentos" ? partes[1] : "matrizes";
      return { nome: "evidencias", aba, id: aba === "matrizes" && partes[2] ? decodeURIComponent(partes[2]) : undefined };
    }
    case "revisao":
      return { nome: "revisao", documento: params.get("documento") ?? undefined };
    case "investigacoes":
      return { nome: "investigacoes", id: partes[1] ? decodeURIComponent(partes[1]) : undefined, aba: partes[2] };
    default:
      return { nome: "visao-geral" };
  }
}

export function irPara(caminho: string) {
  window.location.hash = caminho;
}

export function linkDocumento(id: string, pagina?: number, busca?: string): string {
  const p = new URLSearchParams();
  if (pagina) p.set("pagina", String(pagina));
  if (busca) p.set("busca", busca);
  const q = p.toString();
  return `#/documentos/${encodeURIComponent(id)}${q ? `?${q}` : ""}`;
}

export function linkBusca(q: string, escopo?: string, docs?: string[], opcoes?: { agrupar?: boolean; ordem?: string; grupos?: string; mecanismo?: string; k?: number }): string {
  const p = new URLSearchParams({ q });
  if (escopo) p.set("escopo", escopo);
  if (docs?.length) p.set("docs", docs.join(","));
  if (opcoes?.agrupar) p.set("agrupar", "1");
  if (opcoes?.ordem && opcoes.ordem !== "relevancia") p.set("ordem", opcoes.ordem);
  if (opcoes?.grupos && opcoes.grupos !== "relevancia") p.set("grupos", opcoes.grupos);
  if (opcoes?.mecanismo && opcoes.mecanismo !== "lexical") p.set("mecanismo", opcoes.mecanismo);
  if (opcoes?.k && opcoes.mecanismo && opcoes.mecanismo !== "lexical") p.set("k", String(opcoes.k));
  return `#/busca?${p.toString()}`;
}

export function useRota(): Rota {
  const [rota, setRota] = useState<Rota>(() => lerRota(window.location.hash));
  useEffect(() => {
    const ouvir = () => setRota(lerRota(window.location.hash));
    window.addEventListener("hashchange", ouvir);
    return () => window.removeEventListener("hashchange", ouvir);
  }, []);
  return rota;
}
