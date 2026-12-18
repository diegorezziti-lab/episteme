// Painel lateral do visualizador: busca no documento, sumário do PDF e destaques/anotações.
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ChevronDown, ChevronUp, MessageSquarePlus, NotebookPen, Trash2 } from "lucide-react";
import { NovoFichamento } from "./NovoFichamento";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { Trecho } from "../paginas/Busca";
import { rotuloLocalEditorial } from "../util/paginacao";
import { CORES_DESTAQUE, type Anotacao, type CorDestaque, type Destaque, type ItemBusca, type Segmento } from "../tipos";

export type AbaLeitura = "busca" | "sumario" | "destaques";

export interface ResultadoBuscaDoc {
  consulta?: string;
  termos: string[];
  itens: ItemBusca[];
  modo: "exata" | "palavras" | "misto";
  total: number;
  total_ocorrencias: number;
  indexado: boolean;
  paginas: { pagina: number; rotulo: string | null; trecho: Segmento[]; ocorrencias: number | null }[];
}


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

const ROTULO_MODO: Record<string, string> = {
  exata: "Frase exata", palavras: "Palavras (em qualquer ordem na página)", misto: "Frase exata e palavras",
};

function AbaBusca({ busca, aoBuscar, aoLimparBusca, pagina, irPagina, ocorrencias, ocorrenciaAtual, aoNavegar, buscaInicial }: Parameters<typeof PainelLeitura>[0]) {
  const [q, setQ] = useState(busca?.consulta ?? buscaInicial ?? "");
  useEffect(() => { if (busca?.consulta) setQ(busca.consulta); }, [busca?.consulta]);
  const enviar = (e: FormEvent) => { e.preventDefault(); void aoBuscar(q); };
  const paginasRes = busca?.paginas ?? [];
  const naPagina = paginasRes.some((p) => p.pagina === pagina);
  const ocorrenciasIndice = paginasRes.find((p) => p.pagina === pagina)?.ocorrencias ?? null;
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
              {ROTULO_MODO[busca.modo] ? `${ROTULO_MODO[busca.modo]}. ` : ""}
              {busca.total === 0 ? "Nenhuma página encontrada." : `${busca.total_ocorrencias} ocorrência(s) em ${busca.total} página(s).`}
              {naPagina ? (ocorrencias ? ` Nesta página: ${ocorrenciaAtual + 1} de ${ocorrencias}.` : " Nesta página: termo não localizado na camada de texto exibida.") : ""}
            </span>
            {naPagina && ocorrenciasIndice != null && ocorrencias !== ocorrenciasIndice && (
              <span className="subtitulo">
                O índice registra {ocorrenciasIndice} ocorrência(s) nesta página e o visualizador localizou {ocorrencias} na camada de
                texto exibida (o texto da camada do PDF pode diferir do texto normalizado do índice).
              </span>
            )}
            <button className="botao discreto" aria-label="Ocorrência anterior (Shift+F3)" title="Ocorrência anterior (Shift+F3)" onClick={() => aoNavegar(-1)} disabled={!busca.total}><ChevronUp aria-hidden /></button>
            <button className="botao discreto" aria-label="Próxima ocorrência (F3)" title="Próxima ocorrência (F3)" onClick={() => aoNavegar(1)} disabled={!busca.total}><ChevronDown aria-hidden /></button>
            <button className="botao discreto" onClick={() => { setQ(""); aoLimparBusca(); }}>Limpar</button>
          </div>
          <ol className="lista-resultados-doc">
            {paginasRes.map((p) => (
              <li key={p.pagina} aria-current={p.pagina === pagina ? "true" : undefined}>
                <button className="link" onClick={() => irPagina(p.pagina)}>
                  Página {p.pagina}{p.rotulo && p.rotulo !== String(p.pagina) ? ` (rótulo no arquivo: ${p.rotulo})` : ""}
                </button>
                {p.ocorrencias != null && <span className="subtitulo"> · {p.ocorrencias} ocorrência(s)</span>}
                <div><Trecho segmentos={p.trecho} /></div>
              </li>
            ))}
          </ol>
        </>
      )}
    </>
  );
}

interface Marcador { chave: string; titulo_original: string | null; titulo: string; renomeado: boolean; oculto: boolean; nivel: number; pagina: number | null; tecnico: boolean; manual: boolean }

/** UX-015: marcadores do PDF com os técnicos sinalizados; renomear, ocultar e criar marcadores
 * manuais fica só no Episteme (o PDF não é alterado). Nenhum título é inventado. */
function AbaSumario({ documentoId, irPagina, pagina }: { documentoId: string; irPagina: (n: number) => void; pagina: number }) {
  const { avisarErro } = useEpisteme();
  const [dados, setDados] = useState<{ marcadores: Marcador[]; tecnicos: number; aviso: string } | null>(null);
  const [mostrarOcultos, setMostrarOcultos] = useState(false);
  const [editando, setEditando] = useState<string | null>(null);
  const [novo, setNovo] = useState("");
  useEffect(() => {
    api.get<typeof dados>(`/api/documentos/${documentoId}/marcadores`).then(setDados).catch(() => setDados({ marcadores: [], tecnicos: 0, aviso: "" }));
  }, [documentoId]);
  const ajustar = async (m: Marcador, corpo: { titulo?: string; oculto?: boolean }) => {
    try { setDados(await api.put(`/api/documentos/${documentoId}/marcadores/${encodeURIComponent(m.chave)}`, corpo)); } catch (e) { avisarErro(e); }
  };
  const desfazer = async (m: Marcador) => {
    try { setDados(await api.del(`/api/documentos/${documentoId}/marcadores/${encodeURIComponent(m.chave)}`)); } catch (e) { avisarErro(e); }
  };
  if (dados === null) return <p className="subtitulo">Carregando…</p>;
  const visiveis = dados.marcadores.filter((m) => mostrarOcultos || !m.oculto);
  return (
    <div>
      {dados.marcadores.length === 0 && <p className="subtitulo">Este PDF não declara sumário (marcadores). Nada foi inferido. Você pode criar marcadores manuais abaixo.</p>}
      {dados.tecnicos > 0 && <p className="subtitulo">{dados.tecnicos} marcador(es) parecem técnicos (nomes gerados por software) e estão em itálico. Você pode renomeá-los ou ocultá-los.</p>}
      {dados.marcadores.some((m) => m.oculto) && <label className="caixa pequeno"><input type="checkbox" checked={mostrarOcultos} onChange={(e) => setMostrarOcultos(e.target.checked)} /> Mostrar ocultos</label>}
      <ul className="sumario">
        {visiveis.map((m) => (
          <li key={m.chave} style={{ paddingLeft: Math.min(m.nivel, 5) * 12 }} className={m.oculto ? "oculto" : undefined}>
            {editando === m.chave ? (
              <form onSubmit={(e) => { e.preventDefault(); const t = (e.currentTarget.elements.namedItem("titulo") as HTMLInputElement).value; setEditando(null); void ajustar(m, { titulo: t }); }}>
                <input name="titulo" defaultValue={m.titulo} autoFocus aria-label="Novo nome do marcador" />
              </form>
            ) : m.pagina ? (
              <button className={`link${m.tecnico && !m.renomeado ? " marcador-tecnico" : ""}`} aria-current={m.pagina === pagina ? "true" : undefined} onClick={() => irPagina(m.pagina!)}
                title={m.renomeado ? `Nome no PDF: ${m.titulo_original}` : m.tecnico ? "Marcador técnico do PDF" : undefined}>
                {m.titulo || "(sem título)"} <span className="subtitulo">p. {m.pagina}{m.manual ? " · manual" : m.renomeado ? " · renomeado" : ""}</span>
              </button>
            ) : <span className={m.tecnico ? "marcador-tecnico" : undefined}>{m.titulo}</span>}
            <span className="grupo-botoes pequeno">
              <button className="botao discreto" onClick={() => setEditando(m.chave)}>renomear</button>
              <button className="botao discreto" onClick={() => void ajustar(m, { oculto: !m.oculto })}>{m.oculto ? "mostrar" : "ocultar"}</button>
              {(m.renomeado || m.manual) && <button className="botao discreto" onClick={() => void desfazer(m)}>{m.manual ? "excluir" : "desfazer"}</button>}
            </span>
          </li>
        ))}
      </ul>
      <form className="grupo-botoes pequeno" onSubmit={async (e) => {
        e.preventDefault(); if (!novo.trim()) return;
        try { setDados(await api.post(`/api/documentos/${documentoId}/marcadores`, { titulo: novo.trim(), pagina })); setNovo(""); } catch (err) { avisarErro(err); }
      }}>
        <input value={novo} onChange={(e) => setNovo(e.target.value)} placeholder={`Marcador manual na página ${pagina}`} aria-label="Título do marcador manual" />
        <button className="botao" type="submit">Criar</button>
      </form>
      {dados.aviso && <p className="subtitulo">{dados.aviso}</p>}
    </div>
  );
}

function AbaDestaques({ destaques, anotacoes, destaqueSelecionado, aoSelecionarDestaque, aoMudarMarcacoes, documentoId, projetoId, pagina, irPagina }: Parameters<typeof PainelLeitura>[0]) {
  const { avisarErro, confirmar, projetos } = useEpisteme();
  const [novaNota, setNovaNota] = useState("");
  const [fichar, setFichar] = useState<Destaque | null>(null);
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

  const [cores, setCores] = useState<CorDestaque[]>([]);
  const [filtroCor, setFiltroCor] = useState("");
  const [editandoLegenda, setEditandoLegenda] = useState(false);
  const carregarCores = useCallback(() => { api.get<CorDestaque[]>("/api/destaques/cores").then(setCores).catch(() => setCores([])); }, []);
  useEffect(() => { carregarCores(); }, [carregarCores]);
  const significado = (cor: string) => cores.find((c) => c.cor === cor)?.significado || "";
  const salvarSignificado = async (cor: string, texto: string) => {
    try { await api.put(`/api/destaques/cores/${cor}`, { significado: texto }); carregarCores(); } catch (e) { avisarErro(e); }
  };

  const avulsas = anotacoes.filter((a) => !a.destaque_id);
  const visiveis = destaques.filter((h) => !filtroCor || h.cor === filtroCor);
  return (
    <>
      <div className="grupo-botoes" role="group" aria-label="Filtrar destaques por cor">
        <button className="chip alternavel" aria-pressed={!filtroCor} onClick={() => setFiltroCor("")}>Todas</button>
        {CORES_DESTAQUE.map((c) => (
          <button key={c} className={`chip alternavel${filtroCor === c ? " marcado" : ""}`} aria-pressed={filtroCor === c} onClick={() => setFiltroCor(filtroCor === c ? "" : c)} title={significado(c) || NOMES_CORES[c]}>
            <span className={`amostra cor-${c}`} style={{ width: 10, height: 10 }} aria-hidden /> {significado(c) || NOMES_CORES[c]} ({destaques.filter((h) => h.cor === c).length})
          </button>
        ))}
        <button className="botao discreto" onClick={() => setEditandoLegenda((v) => !v)} aria-expanded={editandoLegenda}>Significado das cores</button>
      </div>
      {editandoLegenda && (
        <ul className="legenda-cores" aria-label="Significado das cores">
          {CORES_DESTAQUE.map((c) => <LinhaLegenda key={c} cor={c} valor={significado(c)} aoSalvar={(t) => void salvarSignificado(c, t)} />)}
          <li className="subtitulo">O significado vale para todos os documentos. Deixe em branco para remover.</li>
        </ul>
      )}
      <p className="subtitulo">Destaques e anotações {contexto}. Ficam no Episteme; o PDF não é alterado. Selecione um trecho na página para destacar.</p>
      <form className="nova-anotacao" onSubmit={async (e) => { e.preventDefault(); if (await criarNota(novaNota, null, pagina)) setNovaNota(""); }}>
        <label htmlFor="nova-anotacao-pagina">Anotação na página {pagina}</label>
        <textarea id="nova-anotacao-pagina" rows={2} value={novaNota} onChange={(e) => setNovaNota(e.target.value)} placeholder="Sua anotação (texto autoral, não é citação)" />
        <button className="botao" type="submit" disabled={!novaNota.trim()}><MessageSquarePlus aria-hidden /> Adicionar anotação</button>
      </form>
      {destaques.length === 0 && avulsas.length === 0 && <p className="subtitulo">Nenhum destaque ou anotação ainda.</p>}
      <ul className="lista-destaques">
        {visiveis.map((h) => (
          <li key={h.id} id={`destaque-${h.id}`} className={destaqueSelecionado === h.id ? "selecionado" : undefined}>
            <button className="link cabecalho-destaque" onClick={() => aoSelecionarDestaque(h)}>
              <span className={`amostra cor-${h.cor}`} aria-hidden /> Página {h.pagina} · {formatarData(h.criado_em)}
            </button>
            <PaginaEditorialDestaque h={h} aoMudar={aoMudarMarcacoes} />
            <blockquote className="trecho-original" title="Texto como fornecido pela camada de texto do PDF">“{h.trecho}”</blockquote>
            {anotacoes.filter((a) => a.destaque_id === h.id).map((a) => <ItemAnotacao key={a.id} a={a} aoMudar={aoMudarMarcacoes} />)}
            <NotaDoDestaque id={h.id} aoSalvar={(t) => criarNota(t, h.id, h.pagina)} />
            <div className="grupo-botoes">
              <span className="subtitulo">Cor:</span>
              {CORES_DESTAQUE.map((c) => (
                <button key={c} className={`amostra cor-${c}${h.cor === c ? " atual" : ""}`} aria-label={`Mudar para ${c}`} aria-pressed={h.cor === c} onClick={() => void mudarCor(h, c)} />
              ))}
              <button className="botao discreto" title="Criar fichamento com este destaque como citação direta" onClick={() => setFichar(h)}><NotebookPen aria-hidden size={13} /> Fichar</button>
              <button className="botao discreto perigo" aria-label="Excluir destaque" onClick={() => void excluirDestaque(h)}><Trash2 aria-hidden /></button>
            </div>
          </li>
        ))}
        {!filtroCor && avulsas.map((a) => (
          <li key={a.id}>
            <button className="link cabecalho-destaque" onClick={() => a.pagina && irPagina(a.pagina)}>Anotação · página {a.pagina ?? "—"}</button>
            <ItemAnotacao a={a} aoMudar={aoMudarMarcacoes} />
          </li>
        ))}
      </ul>
      {fichar && <NovoFichamento documentoId={documentoId} pagina={fichar.pagina} destaqueId={fichar.id} trecho={fichar.trecho} aoFechar={() => setFichar(null)} />}
    </>
  );
}

const NOMES_CORES: Record<string, string> = { amarelo: "Amarelo", verde: "Verde", azul: "Azul", rosa: "Rosa" };

function LinhaLegenda({ cor, valor, aoSalvar }: { cor: string; valor: string; aoSalvar: (t: string) => void }) {
  const [t, setT] = useState(valor);
  useEffect(() => setT(valor), [valor]);
  return (
    <li>
      <span className={`amostra cor-${cor}`} aria-hidden />
      <input aria-label={`Significado da cor ${NOMES_CORES[cor]}`} value={t} maxLength={120} placeholder={NOMES_CORES[cor]}
        onChange={(e) => setT(e.target.value)} onBlur={() => { if (t.trim() !== valor) aoSalvar(t); }}
        onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
    </li>
  );
}

/** Página editorial do destaque (INT-001): mostra a origem e permite registrar manualmente.
 *  Em página física com mais de uma página editorial, mostra a sugestão sem aplicá-la. */
function PaginaEditorialDestaque({ h, aoMudar }: { h: Destaque; aoMudar: () => Promise<void> }) {
  const { avisarErro } = useEpisteme();
  const [editando, setEditando] = useState(false);
  const [ini, setIni] = useState(h.pagina_editorial_inicio ?? "");
  const [fim, setFim] = useState(h.pagina_editorial_fim ?? "");
  const local = rotuloLocalEditorial(h.local_editorial);
  const gravar = async (i: string | null, f: string | null) => {
    try {
      await api.put(`/api/destaques/${h.id}`, { alterar_pagina_editorial: true, pagina_editorial_inicio: i, pagina_editorial_fim: f });
      setEditando(false); await aoMudar();
    } catch (e) { avisarErro(e); }
  };
  if (editando) {
    return (
      <form className="grupo-botoes" onSubmit={(e) => { e.preventDefault(); void gravar(ini || null, fim || null); }}>
        <label className="subtitulo" htmlFor={`pe-${h.id}`}>Página editorial</label>
        <input id={`pe-${h.id}`} value={ini} onChange={(e) => setIni(e.target.value)} style={{ width: 70 }} placeholder="ex.: 25" />
        –
        <input aria-label="Página editorial final (opcional)" value={fim} onChange={(e) => setFim(e.target.value)} style={{ width: 70 }} placeholder="(opcional)" />
        <button className="botao" type="submit">Salvar</button>
        <button className="botao discreto" type="button" onClick={() => setEditando(false)}>Cancelar</button>
      </form>
    );
  }
  const sug = h.local_editorial?.sugestao;
  return (
    <div className="subtitulo">
      Página editorial: {local.confiavel ? local.texto : <em>{local.texto}</em>}{" "}
      <button className="link" onClick={() => setEditando(true)}>{h.pagina_editorial_inicio ? "alterar" : "registrar"}</button>
      {h.pagina_editorial_inicio && <> · <button className="link" onClick={() => void gravar(null, null)}>remover</button></>}
      {sug && !h.pagina_editorial_inicio && (
        <div>Sugestão: p. {sug.inicio} ({sug.motivo}). <button className="link" onClick={() => void gravar(sug.inicio, null)}>Confirmar p. {sug.inicio}</button></div>
      )}
    </div>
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
