// Roteamento mínimo por hash (#/biblioteca, #/projetos/<id>, #/documentos/<id>).
import { useEffect, useState } from "react";

export type Rota =
  | { nome: "visao-geral" }
  | { nome: "projetos"; novo?: boolean }
  | { nome: "projeto"; id: string }
  | { nome: "biblioteca" }
  | { nome: "documento"; id: string }
  | { nome: "configuracoes" };

export function lerRota(hash: string): Rota {
  const partes = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  switch (partes[0]) {
    case "projetos":
      if (partes[1] === "novo") return { nome: "projetos", novo: true };
      return partes[1] ? { nome: "projeto", id: decodeURIComponent(partes[1]) } : { nome: "projetos" };
    case "biblioteca":
      return { nome: "biblioteca" };
    case "documentos":
      return partes[1] ? { nome: "documento", id: decodeURIComponent(partes[1]) } : { nome: "biblioteca" };
    case "configuracoes":
      return { nome: "configuracoes" };
    default:
      return { nome: "visao-geral" };
  }
}

export function irPara(caminho: string) {
  window.location.hash = caminho;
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
