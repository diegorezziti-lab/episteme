// Revisão centralizada de metadados (BIB-014): documentos incompletos ou com sugestões, alertas
// e possíveis duplicatas; comparação lado a lado do valor aprovado com cada sugestão (e sua
// origem); aprovar ou rejeitar; troca rápida entre documentos; acesso ao original.
// Para autores, mostra a classe de comparação (BIB-013) sem alterar a forma original.
import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, ExternalLink, FileCheck2 } from "lucide-react";
import { ROTULOS_TIPO_DOCUMENTO } from "../tipos";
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
  local_publicacao: "Local", idioma: "Idioma", url: "URL", edicao: "Edição", organizadores: "Organizadores", editores: "Editores",
};
// Campos enviados ao gravar metadados (o servidor grava a versão inteira; os demais valores são mantidos).
const CHAVES_METADADO = [
  "titulo", "autores", "ano", "tipo_documento", "edicao", "idioma", "doi", "isbn", "periodico", "volume", "numero", "paginas", "editora",
  "local_publicacao", "url", "emissor", "numero_norma", "data_publicacao", "vigencia", "observacoes", "versao_documental", "issn",
  "data_disponibilizacao", "outros_identificadores", "numero_paginas", "organizadores", "editores",
] as const;
const LISTAS = new Set(["autores", "organizadores", "editores"]);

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
  const [selecionadas, setSelecionadas] = useState<Set<string>>(new Set());
  const [faltantes, setFaltantes] = useState<Record<string, string>>({});
  const [comparacoes, setComparacoes] = useState<Record<string, { classe: string; descricao: string; atual_sobrenome_primeiro: string[]; outra_sobrenome_primeiro: string[] }>>({});

  const carregarLista = useCallback(() => api.get<typeof dados>("/api/revisao-metadados").then(setDados).catch(avisarErro), [avisarErro]);
  useEffect(() => { void carregarLista(); }, [carregarLista]);

  const carregarDoc = useCallback(async (id: string) => {
    try {
      const [d, ss] = await Promise.all([api.get<Documento>(`/api/documentos/${id}`), api.get<Sugestao[]>(`/api/documentos/${id}/sugestoes`)]);
      setDoc(d); aoSelecionar(d);
      const pend = ss.filter((x) => x.estado === "pendente");
      setSugs(pend); setSelecionadas(new Set()); setFaltantes({});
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

  // 006-A §6: equivalência só é alertada quando os elementos são comparáveis. Para autores, a classe
  // de comparação decide (mesma pessoa em outra apresentação não é divergência).
  const divergeDe = (sg: Sugestao) => {
    const aprovado = doc?.metadados[sg.campo as keyof Documento["metadados"]];
    if (aprovado == null || aprovado === "" || (Array.isArray(aprovado) && aprovado.length === 0)) return false;
    const comp = comparacoes[sg.id];
    if (comp) return !(comp.classe === "identica" || comp.classe === "apresentacao");
    return texto(aprovado).trim().toLowerCase() !== texto(sg.valor).trim().toLowerCase();
  };

  const decidirLote = async (aceitar: boolean) => {
    if (!doc || selecionadas.size === 0) return;
    const ids = [...selecionadas];
    const temAprovado = (sg: Sugestao) => { const a = doc.metadados[sg.campo as keyof Documento["metadados"]]; return a != null && a !== "" && !(Array.isArray(a) && a.length === 0); };
    const substituir = aceitar && sugs.some((sg) => selecionadas.has(sg.id) && temAprovado(sg));
    try {
      await api.post(`/api/documentos/${doc.id}/sugestoes/lote`, { ids, aceitar, substituir });
      avisar(aceitar ? `${ids.length} sugestão(ões) aprovada(s).` : `${ids.length} sugestão(ões) rejeitada(s).`);
      await carregarDoc(doc.id);
      void carregarLista();
    } catch (e) { avisarErro(e); }
  };

  const salvarFaltantes = async () => {
    if (!doc) return;
    const corpo: Record<string, unknown> = {};
    for (const k of CHAVES_METADADO) corpo[k] = (doc.metadados as unknown as Record<string, unknown>)[k] ?? null;
    for (const [k, v] of Object.entries(faltantes)) {
      if (!v.trim()) continue;
      corpo[k] = LISTAS.has(k) ? v.split("\n").map((x) => x.trim()).filter(Boolean) : v.trim();
    }
    try {
      await api.put<Documento>(`/api/documentos/${doc.id}/metadados`, corpo);
      avisar("Campos gravados como metadados aprovados (nova versão; a anterior fica no histórico).");
      await carregarDoc(doc.id);
      void carregarLista();
    } catch (e) { avisarErro(e); }
  };

  return (
    <>
      <div className="cabecalho-pagina">
        <div className="cresce">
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
                <h2 className="cresce">{doc.nome_exibicao ?? doc.metadados.titulo ?? doc.nome_original}</h2>
                <a className="botao" href={linkDocumento(doc.id)}><ExternalLink aria-hidden size={14} /> Abrir o original</a>
              </div>
              {doc.titulo_provisorio && <div className="aviso atencao">Sem título aprovado: o nome do arquivo aparece só como nome provisório de exibição e nunca é usado como título.</div>}
              {(doc.alertas ?? []).map((a) => <div key={a} className="aviso atencao">{a}</div>)}
              {doc.campos_faltantes.length > 0 && (
                <div className="secao-compacta">
                  <h3>Campos essenciais ausentes ({doc.campos_faltantes.length})</h3>
                  <p className="subtitulo">Preencha conferindo no documento original. Nada é presumido; o nome do arquivo não é usado como título.</p>
                  <div className="linha-campos">
                    {doc.campos_faltantes.map((c) => (
                      <label key={c} className="campo">
                        <span>{CAMPOS[c] ?? c}</span>
                        {c === "tipo_documento" ? (
                          <select value={faltantes[c] ?? ""} onChange={(e) => setFaltantes((f) => ({ ...f, [c]: e.target.value }))}>
                            <option value="">(não informado)</option>
                            {Object.entries(ROTULOS_TIPO_DOCUMENTO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
                          </select>
                        ) : LISTAS.has(c) || c === "titulo" ? (
                          <textarea rows={2} value={faltantes[c] ?? ""} placeholder={LISTAS.has(c) ? "Um por linha: SOBRENOME, Nome" : undefined}
                            onChange={(e) => setFaltantes((f) => ({ ...f, [c]: e.target.value }))} />
                        ) : (
                          <input value={faltantes[c] ?? ""} onChange={(e) => setFaltantes((f) => ({ ...f, [c]: e.target.value }))} />
                        )}
                      </label>
                    ))}
                  </div>
                  <div className="acoes">
                    <button className="botao primario" disabled={!Object.values(faltantes).some((v) => v.trim())} onClick={() => void salvarFaltantes()}>Gravar campos preenchidos</button>
                  </div>
                </div>
              )}
              <h3>Sugestões pendentes ({sugs.length})</h3>
              {sugs.length === 0 ? <p className="subtitulo">Nenhuma sugestão pendente. Complete os campos no painel à direita, conferindo no documento.</p> : (
                <>
                <div className="grupo-botoes pequeno">
                  <label className="grupo-radio"><input type="checkbox" checked={selecionadas.size === sugs.length && sugs.length > 0}
                    onChange={(e) => setSelecionadas(e.target.checked ? new Set(sugs.map((x) => x.id)) : new Set())} /> Selecionar todas</label>
                  <button className="botao" disabled={selecionadas.size === 0} onClick={() => void decidirLote(true)}>Aprovar selecionadas ({selecionadas.size})</button>
                  <button className="botao discreto" disabled={selecionadas.size === 0} onClick={() => void decidirLote(false)}>Rejeitar selecionadas</button>
                </div>
                <table className="tabela comparacao">
                  <thead><tr><th aria-label="Selecionar" /><th>Campo</th><th>Aprovado</th><th>Sugerido</th><th>Origem</th><th /></tr></thead>
                  <tbody>{sugs.map((sg) => {
                    const aprovado = doc.metadados[sg.campo as keyof Documento["metadados"]];
                    const comp = comparacoes[sg.id];
                    const diverge = divergeDe(sg);
                    return (
                      <tr key={sg.id} className={diverge ? "divergente" : ""}>
                        <td><input type="checkbox" aria-label={`Selecionar sugestão de ${CAMPOS[sg.campo] ?? sg.campo}`} checked={selecionadas.has(sg.id)}
                          onChange={(e) => setSelecionadas((sel) => { const n = new Set(sel); if (e.target.checked) n.add(sg.id); else n.delete(sg.id); return n; })} /></td>
                        <td>{CAMPOS[sg.campo] ?? sg.campo}</td>
                        <td>{texto(aprovado)}{comp && comp.atual_sobrenome_primeiro.length > 0 && <div className="subtitulo">{comp.atual_sobrenome_primeiro.join("; ")}</div>}</td>
                        <td>{texto(sg.valor)}{comp && <div className="subtitulo">{comp.outra_sobrenome_primeiro.join("; ")}</div>}
                          {comp && <div><span className={`chip${comp.classe === "identica" || comp.classe === "apresentacao" ? "" : " atencao"}`} title={comp.descricao}>{comp.descricao}</span></div>}
                        </td>
                        <td><span className="chip">{ORIGENS[sg.origem] ?? sg.origem}</span>{sg.detalhe ? <div className="subtitulo">{sg.detalhe}</div> : null}</td>
                        <td className="grupo-botoes">
                          <button className="botao" onClick={() => void decidir(sg, true)} title={diverge ? "Substitui o valor aprovado (a versão anterior fica no histórico)" : "Aprovar"}>{diverge ? "Substituir" : "Aprovar"}</button>
                          <button className="botao discreto" onClick={() => void decidir(sg, false)}>Rejeitar</button>
                        </td>
                      </tr>
                    );
                  })}</tbody>
                </table>
                </>
              )}
              <p className="subtitulo">Sugestões não são metadados aprovados. Autores são exibidos também com o sobrenome primeiro (ABNT), sem alterar a forma original.</p>
            </>
          )}
        </section>
      </div>
    </>
  );
}
