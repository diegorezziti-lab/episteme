// Revisão centralizada de metadados (BIB-014): documentos incompletos ou com sugestões, alertas
// e possíveis duplicatas; comparação lado a lado do valor aprovado com cada sugestão (e sua
// origem); aprovar ou rejeitar; troca rápida entre documentos; acesso ao original.
// Para autores, mostra a classe de comparação (BIB-013) sem alterar a forma original.
import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, ExternalLink, FileCheck2 } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import type { Documento, Sugestao } from "../tipos";

interface ItemRevisao {
  id: string; nome_exibicao: string | null; titulo_provisorio: boolean; nome_original: string | null; campos_faltantes: string[];
  sugestoes_pendentes: number; alertas: string[]; possiveis_duplicatas: string[]; tipo_documento: string | null; autores: string[] | null; ano: string | null;
}

const ORIGENS: Record<string, string> = {
  info_pdf: "propriedades do PDF", texto_pdf: "texto do PDF", heuristica_idioma: "heurística de idioma", crossref: "Crossref (consulta explícita)",
};
const CAMPOS: Record<string, string> = {
  titulo: "Título", autores: "Autores", ano: "Ano", tipo_documento: "Tipo", doi: "DOI", isbn: "ISBN", issn: "ISSN", periodico: "Periódico",
  volume: "Volume", numero: "Número", paginas: "Páginas (intervalo)", numero_paginas: "Total de páginas", editora: "Editora",
  local_publicacao: "Local", idioma: "Idioma", url: "URL", edicao: "Edição",
};

function texto(v: unknown): string {
  if (v == null || v === "") return "—";
  return Array.isArray(v) ? v.join("; ") : String(v);
}

export function RevisaoMetadados({ documentoInicial, aoSelecionar }: { documentoInicial?: string; aoSelecionar: (d: Documento | null) => void }) {
  const { avisar, avisarErro } = useEpisteme();
  const [dados, setDados] = useState<{ total_documentos: number; documentos: ItemRevisao[] } | null>(null);
  const [filtro, setFiltro] = useState<"todos" | "faltantes" | "sugestoes" | "alertas" | "duplicatas">("todos");
  const [atualId, setAtualId] = useState<string | null>(documentoInicial ?? null);
  const [doc, setDoc] = useState<Documento | null>(null);
  const [sugs, setSugs] = useState<Sugestao[]>([]);
  const [comparacoes, setComparacoes] = useState<Record<string, { classe: string; descricao: string; atual_sobrenome_primeiro: string[]; outra_sobrenome_primeiro: string[] }>>({});

  const carregarLista = useCallback(() => api.get<typeof dados>("/api/revisao-metadados").then(setDados).catch(avisarErro), [avisarErro]);
  useEffect(() => { void carregarLista(); }, [carregarLista]);

  const carregarDoc = useCallback(async (id: string) => {
    try {
      const [d, ss] = await Promise.all([api.get<Documento>(`/api/documentos/${id}`), api.get<Sugestao[]>(`/api/documentos/${id}/sugestoes`)]);
      setDoc(d); aoSelecionar(d);
      const pend = ss.filter((x) => x.estado === "pendente");
      setSugs(pend);
      const comp: typeof comparacoes = {};
      for (const sg of pend.filter((x) => x.campo === "autores" && Array.isArray(x.valor))) {
        comp[sg.id] = await api.post(`/api/autores/comparar`, { atual: d.metadados.autores ?? [], outra: sg.valor });
      }
      setComparacoes(comp);
    } catch (e) { avisarErro(e); }
  }, [aoSelecionar, avisarErro]);
  useEffect(() => { if (atualId) void carregarDoc(atualId); }, [atualId, carregarDoc]);

  const lista = (dados?.documentos ?? []).filter((d) =>
    filtro === "todos" ? true : filtro === "faltantes" ? d.campos_faltantes.length > 0 : filtro === "sugestoes" ? d.sugestoes_pendentes > 0
      : filtro === "alertas" ? d.alertas.length > 0 : d.possiveis_duplicatas.length > 0);
  const idx = lista.findIndex((d) => d.id === atualId);
  const ir = (delta: number) => { const n = lista[idx + delta]; if (n) setAtualId(n.id); };

  const decidir = async (sg: Sugestao, aceitar: boolean) => {
    try {
      const aprovado = doc?.metadados[sg.campo as keyof Documento["metadados"]];
      const substituir = aceitar && aprovado != null && aprovado !== "" && !(Array.isArray(aprovado) && aprovado.length === 0);
      await api.post(`/api/sugestoes/${sg.id}/decidir`, { aceitar, substituir });
      avisar(aceitar ? `${CAMPOS[sg.campo] ?? sg.campo}: sugestão aprovada.` : "Sugestão rejeitada.");
      if (atualId) await carregarDoc(atualId);
      void carregarLista();
    } catch (e) { avisarErro(e); }
  };

  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Revisão de metadados</h1>
          <div className="subtitulo">
            {dados ? `${dados.documentos.length} de ${dados.total_documentos} documentos pedem revisão.` : "Carregando…"} Referências ABNT usam só metadados aprovados.
          </div>
        </div>
      </div>
      <div className="filtros">
        {([["todos", "Todos"], ["faltantes", "Campos ausentes"], ["sugestoes", "Com sugestões"], ["alertas", "Com alertas"], ["duplicatas", "Possíveis duplicatas"]] as const).map(([v, r]) => (
          <button key={v} className={`botao${filtro === v ? " primario" : ""}`} onClick={() => setFiltro(v)}>{r}</button>
        ))}
      </div>
      <div className="duas-colunas revisao">
        <section className="cartao lista-revisao">
          {lista.length === 0 && <div className="estado-vazio"><FileCheck2 aria-hidden /><p>Nada para revisar com este filtro.</p></div>}
          <ul className="lista-selecao">
            {lista.map((d) => (
              <li key={d.id}>
                <button className={`botao discreto${d.id === atualId ? " ativo" : ""}`} onClick={() => setAtualId(d.id)}>
                  <span className="texto-truncado">{d.nome_exibicao ?? d.nome_original}{d.titulo_provisorio && <em> (nome provisório)</em>}</span>
                  <span className="linha-chips">
                    {d.campos_faltantes.length > 0 && <span className="chip atencao">{d.campos_faltantes.length} ausente(s)</span>}
                    {d.sugestoes_pendentes > 0 && <span className="chip acento">{d.sugestoes_pendentes} sugestão(ões)</span>}
                    {d.alertas.length > 0 && <span className="chip atencao">alerta</span>}
                    {d.possiveis_duplicatas.length > 0 && <span className="chip">duplicata?</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
        <section className="cartao">
          {!doc ? <p className="subtitulo">Escolha um documento. O formulário completo de metadados abre no painel à direita.</p> : (
            <>
              <div className="grupo-botoes">
                <button className="botao-icone" aria-label="Documento anterior" disabled={idx <= 0} onClick={() => ir(-1)}><ChevronLeft aria-hidden size={16} /></button>
                <button className="botao-icone" aria-label="Próximo documento" disabled={idx < 0 || idx >= lista.length - 1} onClick={() => ir(1)}><ChevronRight aria-hidden size={16} /></button>
                <h2 style={{ flex: 1 }}>{doc.nome_exibicao ?? doc.metadados.titulo ?? doc.nome_original}</h2>
                <a className="botao" href={linkDocumento(doc.id)}><ExternalLink aria-hidden size={14} /> Abrir o original</a>
              </div>
              {doc.titulo_provisorio && <div className="aviso atencao">Sem título aprovado: o nome do arquivo aparece só como nome provisório de exibição e nunca é usado como título.</div>}
              {(doc.alertas ?? []).map((a) => <div key={a} className="aviso atencao">{a}</div>)}
              {doc.campos_faltantes.length > 0 && <p>Campos essenciais ausentes: {doc.campos_faltantes.map((c) => CAMPOS[c] ?? c).join(", ")}.</p>}
              <h3>Sugestões pendentes ({sugs.length})</h3>
              {sugs.length === 0 ? <p className="subtitulo">Nenhuma sugestão pendente. Complete os campos no painel à direita, conferindo no documento.</p> : (
                <table className="tabela comparacao">
                  <thead><tr><th>Campo</th><th>Aprovado</th><th>Sugerido</th><th>Origem</th><th /></tr></thead>
                  <tbody>{sugs.map((sg) => {
                    const aprovado = doc.metadados[sg.campo as keyof Documento["metadados"]];
                    const comp = comparacoes[sg.id];
                    const diverge = aprovado != null && aprovado !== "" && texto(aprovado) !== texto(sg.valor);
                    return (
                      <tr key={sg.id} className={diverge ? "divergente" : ""}>
                        <td>{CAMPOS[sg.campo] ?? sg.campo}</td>
                        <td>{texto(aprovado)}{comp && comp.atual_sobrenome_primeiro.length > 0 && <div className="subtitulo">{comp.atual_sobrenome_primeiro.join("; ")}</div>}</td>
                        <td>{texto(sg.valor)}{comp && <div className="subtitulo">{comp.outra_sobrenome_primeiro.join("; ")}</div>}
                          {comp && <div><span className={`chip${comp.classe === "identica" || comp.classe === "apresentacao" ? "" : " atencao"}`} title={comp.descricao}>{comp.descricao}</span></div>}
                        </td>
                        <td>{ORIGENS[sg.origem] ?? sg.origem}{sg.detalhe ? <div className="subtitulo">{sg.detalhe}</div> : null}</td>
                        <td className="grupo-botoes">
                          <button className="botao" onClick={() => void decidir(sg, true)} title={diverge ? "Substitui o valor aprovado (a versão anterior fica no histórico)" : "Aprovar"}>{diverge ? "Substituir" : "Aprovar"}</button>
                          <button className="botao discreto" onClick={() => void decidir(sg, false)}>Rejeitar</button>
                        </td>
                      </tr>
                    );
                  })}</tbody>
                </table>
              )}
              <p className="subtitulo">Sugestões não são metadados aprovados. Autores são exibidos também com o sobrenome primeiro (ABNT), sem alterar a forma original.</p>
            </>
          )}
        </section>
      </div>
    </>
  );
}
