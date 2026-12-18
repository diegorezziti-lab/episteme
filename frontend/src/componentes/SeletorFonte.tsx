// Formulário de fonte documental: documento da biblioteca, página física, trecho e página
// editorial opcional (confirmada pelo pesquisador para o trecho).
import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import type { Documento, FonteEntrada } from "../tipos";

let cacheDocs: { id: string; nome: string; paginas: number | null }[] | null = null;

export function useDocumentosResumo() {
  const [docs, setDocs] = useState(cacheDocs ?? []);
  useEffect(() => {
    api.get<Documento[]>("/api/documentos?ordem=titulo").then((ds) => {
      cacheDocs = ds.map((d) => ({ id: d.id, nome: d.nome_exibicao ?? d.metadados.titulo ?? d.nome_original ?? d.id, paginas: d.num_paginas }));
      setDocs(cacheDocs);
    }).catch(() => undefined);
  }, []);
  return docs;
}

export function SeletorDocumento({ valor, aoMudar, id, rotuloVazio = "(sem documento)" }: { valor: string; aoMudar: (v: string) => void; id?: string; rotuloVazio?: string }) {
  const docs = useDocumentosResumo();
  return (
    <select id={id} className="entrada" value={valor} onChange={(e) => aoMudar(e.target.value)}>
      <option value="">{rotuloVazio}</option>
      {docs.map((d) => <option key={d.id} value={d.id} title={d.nome}>{d.nome.length > 90 ? d.nome.slice(0, 89) + "…" : d.nome}</option>)}
    </select>
  );
}

export function SeletorFonte({ documentoInicial, aoEnviar, rotulo = "Adicionar fonte", exigirTrecho = false }: {
  documentoInicial?: string | null; aoEnviar: (f: FonteEntrada) => Promise<void> | void; rotulo?: string; exigirTrecho?: boolean;
}) {
  const [doc, setDoc] = useState(documentoInicial ?? "");
  const [pagina, setPagina] = useState("");
  const [trecho, setTrecho] = useState("");
  const [editorial, setEditorial] = useState("");
  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    if (!doc) return;
    await aoEnviar({ documento_id: doc, pagina: parseInt(pagina, 10) || null, trecho: trecho.trim(), pagina_editorial: editorial.trim() || null });
    setTrecho(""); setPagina(""); setEditorial("");
  };
  return (
    <form className="seletor-fonte" onSubmit={enviar}>
      <SeletorDocumento valor={doc} aoMudar={setDoc} rotuloVazio="Escolha o documento" />
      <div className="grupo-botoes">
        <input aria-label="Página física" type="number" min={1} placeholder="Pág. física" value={pagina} onChange={(e) => setPagina(e.target.value)} style={{ width: 110 }} />
        <input aria-label="Página editorial (opcional)" placeholder="Pág. editorial (opcional)" value={editorial} onChange={(e) => setEditorial(e.target.value)} style={{ width: 190 }} />
      </div>
      <textarea aria-label="Trecho do documento" rows={2} placeholder="Trecho do documento (copie do visualizador para conferência automática)" value={trecho} onChange={(e) => setTrecho(e.target.value)} />
      <button className="botao" type="submit" disabled={!doc || (exigirTrecho && !trecho.trim())}>{rotulo}</button>
    </form>
  );
}
