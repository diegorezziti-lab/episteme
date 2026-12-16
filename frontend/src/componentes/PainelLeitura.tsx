// Painel lateral do visualizador: busca no documento, sumário do PDF e destaques/anotações.
import { useEffect, useState, type FormEvent } from "react";
import { ChevronDown, ChevronUp, MessageSquarePlus, Trash2 } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { Trecho } from "../paginas/Busca";
import { CORES_DESTAQUE, type Anotacao, type Destaque, type Segmento } from "../tipos";

export type AbaLeitura = "busca" | "sumario" | "destaques";

export interface ResultadoBuscaDoc {
  consulta?: string;
  termos: string[];
  total: number;
  indexado: boolean;
  paginas: { pagina: number; rotulo: string | null; trecho: Segmento[] }[];
}

interface ItemSumario { titulo: string; nivel: number; pagina: number | null }

export function PainelLeitura(props: {
  aba: AbaLeitura; aoMudarAba: (a: AbaLeitura) => void; documentoId: string; pagina: number; irPagina: (n: number) => void;
  busca: ResultadoBuscaDoc | null; aoBuscar: (q: string) => Promise<void>; aoLimparBusca: () => void; buscaInicial?: string;
  ocorrencias: number; ocorrenciaAtual: number; aoNavegar: (d: 1 | -1) => void;
  destaques: Destaque[]; anotacoes: Anotacao[]; destaqueSelecionado: string | null;
  aoSelecionarDestaque: (h: Destaque) => void; aoMudarMarcacoes: () => Promise<void>; projetoId: string | null;
}) {
  const { aba, aoMudarAba } = props;
  return (
    <aside className="painel-leitura" aria-label="Painel de leitura">
      <div className="abas" role="tablist">
        {([["busca", "Buscar"], ["sumario", "Sumário"], ["destaques", `Destaques (${props.destaques.length})`]] as const).map(([v, r]) => (
          <button key={v} role="tab" aria-selected={aba === v} className={`aba${aba === v ? " ativa" : ""}`} onClick={() => aoMudarAba(v)}>{r}</button>
        ))}
      </div>
      <div className="conteudo-aba">
        {aba === "busca" && <AbaBusca {...props} />}
        {aba === "sumario" && <AbaSumario documentoId={props.documentoId} irPagina={props.irPagina} pagina={props.pagina} />}
        {aba === "destaques" && <AbaDestaques {...props} />}
      </div>
    </aside>
  );
}

function AbaBusca({ busca, aoBuscar, aoLimparBusca, pagina, irPagina, ocorrencias, ocorrenciaAtual, aoNavegar, buscaInicial }: Parameters<typeof PainelLeitura>[0]) {
  const [q, setQ] = useState(busca?.consulta ?? buscaInicial ?? "");
  useEffect(() => { if (busca?.consulta) setQ(busca.consulta); }, [busca?.consulta]);
  const enviar = (e: FormEvent) => { e.preventDefault(); void aoBuscar(q); };
  const paginasRes = busca?.paginas ?? [];
  const naPagina = paginasRes.some((p) => p.pagina === pagina);
  return (
    <>
      <form onSubmit={enviar} className="grupo-botoes">
        <label htmlFor="busca-no-documento" className="visualmente-oculto">Buscar neste documento</label>
        <input id="busca-no-documento" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar neste documento (Ctrl+F)" style={{ flex: 1 }} />
      </form>
      {busca && (
        <>
          {!busca.indexado && <div className="aviso atencao">Este documento ainda não foi totalmente indexado; os resultados podem estar incompletos.</div>}
          <div className="navegacao-ocorrencias" aria-live="polite">
            <span className="subtitulo">
              {busca.total === 0 ? "Nenhuma página encontrada." : `${busca.total} página(s) com resultado.`}
              {naPagina ? (ocorrencias ? ` Nesta página: ${ocorrenciaAtual + 1} de ${ocorrencias}.` : " Nesta página: termo não localizado na camada de texto exibida.") : ""}
            </span>
            <button className="botao discreto" aria-label="Ocorrência anterior (Shift+F3)" title="Ocorrência anterior (Shift+F3)" onClick={() => aoNavegar(-1)} disabled={!busca.total}><ChevronUp aria-hidden /></button>
            <button className="botao discreto" aria-label="Próxima ocorrência (F3)" title="Próxima ocorrência (F3)" onClick={() => aoNavegar(1)} disabled={!busca.total}><ChevronDown aria-hidden /></button>
            <button className="botao discreto" onClick={() => { setQ(""); aoLimparBusca(); }}>Limpar</button>
          </div>
          <ol className="lista-resultados-doc">
            {paginasRes.map((p) => (
              <li key={p.pagina} aria-current={p.pagina === pagina ? "true" : undefined}>
                <button className="link" onClick={() => irPagina(p.pagina)}>
                  Página {p.pagina}{p.rotulo && p.rotulo !== String(p.pagina) ? ` (impressa: ${p.rotulo})` : ""}
                </button>
                <div><Trecho segmentos={p.trecho} /></div>
              </li>
            ))}
          </ol>
        </>
      )}
    </>
  );
}

function AbaSumario({ documentoId, irPagina, pagina }: { documentoId: string; irPagina: (n: number) => void; pagina: number }) {
  const [itens, setItens] = useState<ItemSumario[] | null>(null);
  useEffect(() => {
    api.get<ItemSumario[]>(`/api/documentos/${documentoId}/sumario`).then(setItens).catch(() => setItens([]));
  }, [documentoId]);
  if (itens === null) return <p className="subtitulo">Carregando…</p>;
  if (itens.length === 0) return <p className="subtitulo">Este PDF não declara sumário (marcadores). Nada foi inferido.</p>;
  return (
    <ul className="sumario">
      {itens.map((it, i) => (
        <li key={i} style={{ paddingLeft: Math.min(it.nivel, 5) * 12 }}>
          {it.pagina ? (
            <button className="link" aria-current={it.pagina === pagina ? "true" : undefined} onClick={() => irPagina(it.pagina!)}>
              {it.titulo || "(sem título)"} <span className="subtitulo">p. {it.pagina}</span>
            </button>
          ) : <span>{it.titulo}</span>}
        </li>
      ))}
    </ul>
  );
}

function AbaDestaques({ destaques, anotacoes, destaqueSelecionado, aoSelecionarDestaque, aoMudarMarcacoes, documentoId, projetoId, pagina, irPagina }: Parameters<typeof PainelLeitura>[0]) {
  const { avisarErro, confirmar, projetos } = useEpisteme();
  const [novaNota, setNovaNota] = useState("");
  const projeto = projetos.find((p) => p.id === projetoId);
  const contexto = projeto ? `do projeto “${projeto.nome_curto ?? projeto.titulo}”` : "da biblioteca central (nenhum projeto ativo)";

  useEffect(() => {
    if (destaqueSelecionado) document.getElementById(`destaque-${destaqueSelecionado}`)?.scrollIntoView({ block: "nearest" });
  }, [destaqueSelecionado]);

  const criarNota = async (texto: string, destaqueId: string | null, pag: number | null) => {
    if (!texto.trim()) return false;
    try {
      await api.post(`/api/documentos/${documentoId}/anotacoes`, { projeto_id: projetoId, destaque_id: destaqueId, pagina: pag, texto });
      await aoMudarMarcacoes();
      return true;
    } catch (e) { avisarErro(e); return false; }
  };
  const excluirDestaque = async (h: Destaque) => {
    const n = anotacoes.filter((a) => a.destaque_id === h.id).length;
    const ok = await confirmar({
      titulo: "Excluir destaque?",
      mensagem: `O destaque${n ? ` e ${n} anotação(ões) ligada(s) a ele` : ""} será(ão) excluído(s). O PDF não é afetado.`,
      rotuloConfirmar: "Excluir destaque", perigo: true,
    });
    if (!ok) return;
    try { await api.del(`/api/destaques/${h.id}`); await aoMudarMarcacoes(); } catch (e) { avisarErro(e); }
  };
  const mudarCor = async (h: Destaque, cor: string) => {
    try { await api.put(`/api/destaques/${h.id}`, { cor }); await aoMudarMarcacoes(); } catch (e) { avisarErro(e); }
  };

  const avulsas = anotacoes.filter((a) => !a.destaque_id);
  return (
    <>
      <p className="subtitulo">Destaques e anotações {contexto}. Ficam no Episteme; o PDF não é alterado. Selecione um trecho na página para destacar.</p>
      <form className="nova-anotacao" onSubmit={async (e) => { e.preventDefault(); if (await criarNota(novaNota, null, pagina)) setNovaNota(""); }}>
        <label htmlFor="nova-anotacao-pagina">Anotação na página {pagina}</label>
        <textarea id="nova-anotacao-pagina" rows={2} value={novaNota} onChange={(e) => setNovaNota(e.target.value)} placeholder="Sua anotação (texto autoral, não é citação)" />
        <button className="botao" type="submit" disabled={!novaNota.trim()}><MessageSquarePlus aria-hidden /> Adicionar anotação</button>
      </form>
      {destaques.length === 0 && avulsas.length === 0 && <p className="subtitulo">Nenhum destaque ou anotação ainda.</p>}
      <ul className="lista-destaques">
        {destaques.map((h) => (
          <li key={h.id} id={`destaque-${h.id}`} className={destaqueSelecionado === h.id ? "selecionado" : undefined}>
            <button className="link cabecalho-destaque" onClick={() => aoSelecionarDestaque(h)}>
              <span className={`amostra cor-${h.cor}`} aria-hidden /> Página {h.pagina} · {formatarData(h.criado_em)}
            </button>
            <blockquote className="trecho-original" title="Texto como fornecido pela camada de texto do PDF">“{h.trecho}”</blockquote>
            {anotacoes.filter((a) => a.destaque_id === h.id).map((a) => <ItemAnotacao key={a.id} a={a} aoMudar={aoMudarMarcacoes} />)}
            <NotaDoDestaque id={h.id} aoSalvar={(t) => criarNota(t, h.id, h.pagina)} />
            <div className="grupo-botoes">
              <span className="subtitulo">Cor:</span>
              {CORES_DESTAQUE.map((c) => (
                <button key={c} className={`amostra cor-${c}${h.cor === c ? " atual" : ""}`} aria-label={`Mudar para ${c}`} aria-pressed={h.cor === c} onClick={() => void mudarCor(h, c)} />
              ))}
              <button className="botao discreto perigo" aria-label="Excluir destaque" onClick={() => void excluirDestaque(h)}><Trash2 aria-hidden /></button>
            </div>
          </li>
        ))}
        {avulsas.map((a) => (
          <li key={a.id}>
            <button className="link cabecalho-destaque" onClick={() => a.pagina && irPagina(a.pagina)}>Anotação · página {a.pagina ?? "—"}</button>
            <ItemAnotacao a={a} aoMudar={aoMudarMarcacoes} />
          </li>
        ))}
      </ul>
    </>
  );
}

function NotaDoDestaque({ id, aoSalvar }: { id: string; aoSalvar: (t: string) => Promise<boolean> }) {
  const [t, setT] = useState("");
  return (
    <form className="grupo-botoes" onSubmit={async (e) => { e.preventDefault(); if (await aoSalvar(t)) setT(""); }}>
      <label htmlFor={`anotar-${id}`} className="visualmente-oculto">Anotar este destaque</label>
      <input id={`anotar-${id}`} type="text" value={t} onChange={(e) => setT(e.target.value)} placeholder="Anotar este destaque…" style={{ flex: 1 }} />
      {t.trim() && <button className="botao" type="submit">Salvar</button>}
    </form>
  );
}

function ItemAnotacao({ a, aoMudar }: { a: Anotacao; aoMudar: () => Promise<void> }) {
  const { avisarErro, confirmar } = useEpisteme();
  const [editando, setEditando] = useState(false);
  const [texto, setTexto] = useState(a.texto);
  const salvar = async () => {
    try { await api.put(`/api/anotacoes/${a.id}`, { texto }); setEditando(false); await aoMudar(); } catch (e) { avisarErro(e); }
  };
  const excluir = async () => {
    if (!(await confirmar({ titulo: "Excluir anotação?", mensagem: "Esta anotação será excluída.", rotuloConfirmar: "Excluir", perigo: true }))) return;
    try { await api.del(`/api/anotacoes/${a.id}`); await aoMudar(); } catch (e) { avisarErro(e); }
  };
  if (editando) {
    return (
      <div className="anotacao">
        <textarea aria-label="Editar anotação" rows={3} value={texto} onChange={(e) => setTexto(e.target.value)} />
        <div className="grupo-botoes">
          <button className="botao" onClick={() => void salvar()} disabled={!texto.trim()}>Salvar</button>
          <button className="botao discreto" onClick={() => { setTexto(a.texto); setEditando(false); }}>Cancelar</button>
        </div>
      </div>
    );
  }
  return (
    <div className="anotacao" title="Anotação do pesquisador">
      <span className="rotulo-autoria">Anotação</span>
      <div className="anotacao-texto">{a.texto}</div>
      <div className="grupo-botoes">
        <button className="botao discreto" onClick={() => setEditando(true)}>Editar</button>
        <button className="botao discreto perigo" onClick={() => void excluir()} aria-label="Excluir anotação"><Trash2 aria-hidden /></button>
      </div>
    </div>
  );
}
