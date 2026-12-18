// Formulário de fonte documental: documento da biblioteca, página física, trecho e página
// editorial opcional (confirmada pelo pesquisador para o trecho).
import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { ROTULOS_VERIFICACAO, type Anotacao, type Destaque, type Documento, type Fonte, type FonteEntrada } from "../tipos";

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

type ModoFonte = "nova" | "registrada" | "destaque";

/** Componente único de seleção de fontes (006-A), usado em fichamentos, matrizes, conceitos e
 *  argumentos: informar uma fonte nova, reaproveitar uma fonte já registrada (cópia vinculada, com
 *  documento, trecho, páginas física e editorial, origem do texto e conferências preservados) ou
 *  partir de um destaque/anotação do documento. */
export function SeletorFonte({ documentoInicial, aoEnviar, rotulo = "Adicionar fonte", exigirTrecho = false }: {
  documentoInicial?: string | null; aoEnviar: (f: FonteEntrada) => Promise<void> | void; rotulo?: string; exigirTrecho?: boolean;
}) {
  const { projetoAtivoId } = useEpisteme();
  const [modo, setModo] = useState<ModoFonte>("nova");
  const [doc, setDoc] = useState(documentoInicial ?? "");
  const [pagina, setPagina] = useState("");
  const [trecho, setTrecho] = useState("");
  const [editorial, setEditorial] = useState("");
  const [busca, setBusca] = useState("");
  const [registradas, setRegistradas] = useState<Fonte[] | null>(null);
  const [destaques, setDestaques] = useState<{ id: string; pagina: number; trecho: string; destaque_id?: string | null; anotacao?: string }[] | null>(null);
  const [escolhida, setEscolhida] = useState<string | null>(null);
  useEffect(() => {
    if (modo !== "registrada") return;
    const p = new URLSearchParams();
    if (doc) p.set("documento_id", doc);
    if (busca.trim()) p.set("q", busca.trim());
    const t = setTimeout(() => { api.get<{ fontes: Fonte[] }>(`/api/fontes?${p}`).then((r) => setRegistradas(r.fontes)).catch(() => setRegistradas([])); }, 200);
    return () => clearTimeout(t);
  }, [modo, doc, busca]);
  useEffect(() => {
    if (modo !== "destaque" || !doc) { setDestaques(null); return; }
    const consultas = [api.get<Destaque[]>(`/api/documentos/${doc}/destaques`), api.get<Anotacao[]>(`/api/documentos/${doc}/anotacoes`)];
    if (projetoAtivoId) consultas.push(api.get<Destaque[]>(`/api/documentos/${doc}/destaques?projeto_id=${projetoAtivoId}`),
      api.get<Anotacao[]>(`/api/documentos/${doc}/anotacoes?projeto_id=${projetoAtivoId}`));
    Promise.all(consultas).then((rs) => {
      const hs = rs.filter((_, i) => i % 2 === 0).flat() as Destaque[];
      const ans = rs.filter((_, i) => i % 2 === 1).flat() as Anotacao[];
      setDestaques([
        ...hs.map((h) => ({ id: `h:${h.id}`, pagina: h.pagina, trecho: h.trecho, destaque_id: h.id })),
        ...ans.filter((a) => a.destaque_id || a.pagina).map((a) => {
          const h = hs.find((x) => x.id === a.destaque_id);
          return { id: `a:${a.id}`, pagina: (h?.pagina ?? a.pagina) as number, trecho: h?.trecho ?? "", destaque_id: a.destaque_id, anotacao: a.texto };
        }),
      ]);
    }).catch(() => setDestaques([]));
  }, [modo, doc, projetoAtivoId]);
  const limpar = () => { setTrecho(""); setPagina(""); setEditorial(""); setEscolhida(null); };
  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    if (modo === "registrada") {
      if (!escolhida) return;
      await aoEnviar({ reutilizar_fonte_id: escolhida });
    } else if (modo === "destaque") {
      const d = destaques?.find((x) => x.id === escolhida);
      if (!d) return;
      await aoEnviar(d.destaque_id ? { destaque_id: d.destaque_id } : { documento_id: doc, pagina: d.pagina, trecho: "" });
    } else {
      if (!doc) return;
      await aoEnviar({ documento_id: doc, pagina: parseInt(pagina, 10) || null, trecho: trecho.trim(), pagina_editorial: editorial.trim() || null });
    }
    limpar();
  };
  const fonteSel = registradas?.find((f) => f.id === escolhida);
  const podeEnviar = modo === "registrada" ? !!escolhida && (!exigirTrecho || !!fonteSel?.trecho)
    : modo === "destaque" ? !!escolhida && (!exigirTrecho || !!destaques?.find((x) => x.id === escolhida)?.trecho)
      : !!doc && (!exigirTrecho || !!trecho.trim());
  return (
    <form className="seletor-fonte" onSubmit={enviar}>
      <div className="abas pequenas" role="tablist" aria-label="Origem da fonte">
        {([["nova", "Nova fonte"], ["registrada", "Fonte já registrada"], ["destaque", "Destaque ou anotação"]] as [ModoFonte, string][]).map(([v, r]) => (
          <button key={v} type="button" role="tab" aria-selected={modo === v} className={`aba${modo === v ? " ativa" : ""}`} onClick={() => { setModo(v); setEscolhida(null); }}>{r}</button>
        ))}
      </div>
      <label className="campo">Documento
        <SeletorDocumento valor={doc} aoMudar={(v) => { setDoc(v); setEscolhida(null); }} rotuloVazio={modo === "registrada" ? "(todos os documentos)" : "Escolha o documento"} />
      </label>
      {modo === "nova" && (
        <>
          <div className="linha-campos">
            <label className="campo">Página física<input type="number" min={1} value={pagina} onChange={(e) => setPagina(e.target.value)} /></label>
            <label className="campo">Página editorial (opcional)<input value={editorial} onChange={(e) => setEditorial(e.target.value)} placeholder="ex.: 108" /></label>
          </div>
          <label className="campo">Trecho do documento{exigirTrecho ? " (obrigatório)" : ""}
            <textarea rows={4} placeholder="Copie do visualizador para que a conferência automática possa localizar o trecho" value={trecho} onChange={(e) => setTrecho(e.target.value)} />
          </label>
        </>
      )}
      {modo === "registrada" && (
        <>
          <input type="search" placeholder="Procurar no trecho" value={busca} onChange={(e) => setBusca(e.target.value)} aria-label="Procurar fonte registrada pelo trecho" />
          <ul className="lista-fontes" role="listbox" aria-label="Fontes registradas">
            {registradas === null ? <li className="subtitulo">Carregando…</li> : registradas.length === 0 ? <li className="subtitulo">Nenhuma fonte registrada{doc ? " neste documento" : ""}.</li> :
              registradas.map((f) => (
                <li key={f.id} role="option" aria-selected={escolhida === f.id} tabIndex={0} onClick={() => setEscolhida(f.id)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setEscolhida(f.id); } }}>
                  <div className="linha-chips">
                    <strong className="titulo-quebra">{f.documento_titulo ?? "Documento"}</strong>
                    <span className="chip">pág. física {f.pagina ?? "—"}</span>
                    {f.pagina_editorial && <span className="chip">pág. editorial {f.pagina_editorial}</span>}
                    <span className="chip">{ROTULOS_VERIFICACAO[f.verificacao] ?? f.verificacao}</span>
                    {f.conferido_em && <span className="chip sucesso">conferido</span>}
                  </div>
                  {f.trecho ? <div className="trecho">{f.trecho}</div> : <div className="subtitulo">(sem trecho: só documento e página)</div>}
                  {!!f.usos?.length && <div className="subtitulo">Usada em: {f.usos.slice(0, 3).map((u) => `${u.modulo} “${u.titulo}”`).join("; ")}{f.usos.length > 3 ? "…" : ""}</div>}
                </li>
              ))}
          </ul>
          <p className="subtitulo">Reaproveitar cria uma cópia vinculada à fonte escolhida; corrigir uma depois não altera a outra.</p>
        </>
      )}
      {modo === "destaque" && (
        !doc ? <p className="subtitulo">Escolha o documento para ver seus destaques e anotações.</p> : (
          <ul className="lista-fontes" role="listbox" aria-label="Destaques e anotações">
            {destaques === null ? <li className="subtitulo">Carregando…</li> : destaques.length === 0 ? <li className="subtitulo">Nenhum destaque ou anotação neste documento.</li> :
              destaques.map((d) => (
                <li key={d.id} role="option" aria-selected={escolhida === d.id} tabIndex={0} onClick={() => setEscolhida(d.id)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setEscolhida(d.id); } }}>
                  <div className="linha-chips"><span className="chip">{d.anotacao !== undefined ? "anotação" : "destaque"}</span><span className="chip">pág. física {d.pagina}</span></div>
                  {d.trecho && <div className="trecho">{d.trecho}</div>}
                  {d.anotacao && <div className="subtitulo">Anotação do pesquisador: {d.anotacao}</div>}
                </li>
              ))}
          </ul>
        )
      )}
      <div className="grupo-botoes"><button className="botao primario" type="submit" disabled={!podeEnviar}>{rotulo}</button></div>
    </form>
  );
}
