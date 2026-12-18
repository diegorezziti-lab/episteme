// Área lateral da biblioteca (BIB-001/002): todos os documentos, árvore de coleções (pastas
// virtuais) e etiquetas. Coleções nunca movem nem copiam arquivos; excluir uma coleção não
// exclui documentos, e suas subcoleções sobem um nível.
import { useEffect, useMemo, useRef, useState, type FormEvent, type PointerEvent as EventoPonteiro } from "react";
import { ChevronDown, ChevronRight, FolderInput, FolderPlus, Library, Pencil, Tags, Trash2 } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import type { Agrupador } from "../tipos";
import { Modal } from "./FormularioProjeto";

const CHAVE_EXPANDIDAS = "episteme.colecoes.expandidas";
const CHAVE_LARGURA = "episteme.lateral.largura";
type Contagens = Record<string, { diretos: number; com_subcolecoes: number; subcolecoes: number }>;

export function arvoreColecoes(colecoes: Agrupador[]) {
  const filhos = new Map<string | null, Agrupador[]>();
  const ids = new Set(colecoes.map((c) => c.id));
  for (const c of colecoes) {
    const pai = c.pai_id && ids.has(c.pai_id) ? c.pai_id : null;
    filhos.set(pai, [...(filhos.get(pai) ?? []), c]);
  }
  for (const lista of filhos.values()) lista.sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
  return filhos;
}

/** Coleções em ordem de árvore, com o nível de cada uma (para listas e seletores). */
export function colecoesEmOrdem(colecoes: Agrupador[]): { c: Agrupador; nivel: number }[] {
  const filhos = arvoreColecoes(colecoes);
  const out: { c: Agrupador; nivel: number }[] = [];
  const visitar = (pai: string | null, nivel: number) => {
    for (const c of filhos.get(pai) ?? []) { out.push({ c, nivel }); visitar(c.id, nivel + 1); }
  };
  visitar(null, 0);
  return out;
}

function descendentes(colecoes: Agrupador[], id: string): Set<string> {
  const filhos = arvoreColecoes(colecoes);
  const out = new Set<string>([id]);
  const pilha = [id];
  while (pilha.length) for (const f of filhos.get(pilha.pop()!) ?? []) { out.add(f.id); pilha.push(f.id); }
  return out;
}

export function LateralBiblioteca({
  colecoes, etiquetas, totalDocumentos, colecaoSelecionada, etiquetaSelecionada,
  aoSelecionarColecao, aoSelecionarEtiqueta, aoGerenciarEtiquetas, aoMudar,
}: {
  colecoes: Agrupador[]; etiquetas: Agrupador[]; totalDocumentos: number | null;
  colecaoSelecionada: string; etiquetaSelecionada: string;
  aoSelecionarColecao: (id: string) => void; aoSelecionarEtiqueta: (id: string) => void;
  aoGerenciarEtiquetas: () => void; aoMudar: () => void;
}) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [expandidas, setExpandidas] = useState<Set<string>>(() => {
    try { return new Set(JSON.parse(localStorage.getItem(CHAVE_EXPANDIDAS) ?? "[]")); } catch { return new Set(); }
  });
  const [editando, setEditando] = useState<string | null>(null);
  const [criandoEm, setCriandoEm] = useState<string | null | undefined>(undefined); // undefined = fechado; null = raiz
  const [nome, setNome] = useState("");
  const [movendo, setMovendo] = useState<Agrupador | null>(null);
  const [filtroEtq, setFiltroEtq] = useState("");
  const [filtroCol, setFiltroCol] = useState("");
  const [contagens, setContagens] = useState<Contagens>({});
  const [largura, setLargura] = useState(() => Math.min(520, Math.max(190, parseInt(localStorage.getItem(CHAVE_LARGURA) ?? "250", 10) || 250)));
  const arraste = useRef<{ x: number; l: number } | null>(null);
  const filhos = useMemo(() => arvoreColecoes(colecoes), [colecoes]);
  useEffect(() => { api.get<Contagens>("/api/colecoes/contagens").then(setContagens).catch(() => setContagens({})); }, [colecoes]);
  // Pesquisa nas coleções: mostra as que casam e seus ancestrais (abertos).
  const termoCol = filtroCol.trim().toLocaleLowerCase("pt-BR");
  const visiveisCol = useMemo(() => {
    if (!termoCol) return null;
    const porId = new Map(colecoes.map((c) => [c.id, c]));
    const out = new Set<string>();
    for (const c of colecoes) {
      if (!c.nome.toLocaleLowerCase("pt-BR").includes(termoCol)) continue;
      let x: Agrupador | undefined = c;
      while (x && !out.has(x.id)) { out.add(x.id); x = x.pai_id ? porId.get(x.pai_id) : undefined; }
    }
    return out;
  }, [colecoes, termoCol]);
  const iniciarArraste = (e: EventoPonteiro<HTMLDivElement>) => {
    arraste.current = { x: e.clientX, l: largura };
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
  };
  const moverArraste = (e: EventoPonteiro<HTMLDivElement>) => {
    if (!arraste.current) return;
    setLargura(Math.min(520, Math.max(190, arraste.current.l + e.clientX - arraste.current.x)));
  };
  const terminarArraste = () => { if (arraste.current) { arraste.current = null; localStorage.setItem(CHAVE_LARGURA, String(largura)); } };

  const alternar = (id: string) => setExpandidas((e) => {
    const n = new Set(e);
    if (n.has(id)) n.delete(id); else n.add(id);
    localStorage.setItem(CHAVE_EXPANDIDAS, JSON.stringify([...n]));
    return n;
  });

  const criar = async (e: FormEvent) => {
    e.preventDefault();
    if (!nome.trim()) return;
    try {
      await api.post("/api/colecoes", { nome, pai_id: criandoEm ?? null });
      if (criandoEm) setExpandidas((x) => new Set(x).add(criandoEm));
      setNome(""); setCriandoEm(undefined);
      avisar("Coleção criada.");
      aoMudar();
    } catch (err) { avisarErro(err); }
  };

  const renomear = async (c: Agrupador, novo: string) => {
    setEditando(null);
    if (!novo.trim() || novo.trim() === c.nome) return;
    try { await api.put(`/api/colecoes/${c.id}`, { nome: novo }); aoMudar(); } catch (err) { avisarErro(err); }
  };

  const excluir = async (c: Agrupador) => {
    const subs = (filhos.get(c.id) ?? []).length;
    const ok = await confirmar({
      titulo: `Excluir a coleção “${c.nome}”?`,
      mensagem: `Os ${c.num_documentos} documento(s) dela continuam na biblioteca; só o vínculo com a coleção é removido.`
        + (subs ? ` As ${subs} subcoleção(ões) sobem um nível, sem perder documentos.` : ""),
      rotuloConfirmar: "Excluir coleção",
      perigo: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/colecoes/${c.id}`);
      if (colecaoSelecionada === c.id) aoSelecionarColecao("");
      avisar("Coleção excluída. Nenhum documento foi excluído.");
      aoMudar();
    } catch (err) { avisarErro(err); }
  };

  const no = (c: Agrupador, nivel: number) => {
    if (visiveisCol && !visiveisCol.has(c.id)) return null;
    const sub = filhos.get(c.id) ?? [];
    const aberta = expandidas.has(c.id) || !!visiveisCol;
    const ct = contagens[c.id];
    const sel = colecaoSelecionada === c.id;
    return (
      <li key={c.id} role="treeitem" aria-expanded={sub.length ? aberta : undefined} aria-selected={sel}>
        <div className={`no-arvore${sel ? " selecionado" : ""}`} style={{ paddingLeft: 4 + nivel * 14 }}>
          {sub.length ? (
            <button className="botao-icone" aria-label={aberta ? `Recolher ${c.nome}` : `Expandir ${c.nome}`} onClick={() => alternar(c.id)}>
              {aberta ? <ChevronDown aria-hidden size={14} /> : <ChevronRight aria-hidden size={14} />}
            </button>
          ) : <span className="espaco-icone" />}
          {editando === c.id ? (
            <input autoFocus aria-label="Novo nome da coleção" defaultValue={c.nome} className="entrada-arvore"
              onBlur={(e) => void renomear(c, e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") setEditando(null); }} />
          ) : (
            <button className="rotulo-arvore" onClick={() => aoSelecionarColecao(sel ? "" : c.id)} title={c.nome}>
              <span className="nome">{c.nome}</span>
              <span className="contagem" title={ct && ct.subcolecoes ? `${ct.com_subcolecoes} documento(s) distintos com as subcoleções; ${ct.diretos} vinculado(s) diretamente` : `${c.num_documentos} documento(s)`}>
                {ct && ct.subcolecoes ? ct.com_subcolecoes : c.num_documentos}
              </span>
            </button>
          )}
          <span className="acoes-arvore">
            <button className="botao-icone" title="Nova subcoleção" aria-label={`Nova subcoleção em ${c.nome}`} onClick={() => { setCriandoEm(c.id); setNome(""); }}><FolderPlus aria-hidden size={13} /></button>
            <button className="botao-icone" title="Renomear" aria-label={`Renomear ${c.nome}`} onClick={() => setEditando(c.id)}><Pencil aria-hidden size={13} /></button>
            <button className="botao-icone" title="Mover" aria-label={`Mover ${c.nome}`} onClick={() => setMovendo(c)}><FolderInput aria-hidden size={13} /></button>
            <button className="botao-icone perigo" title="Excluir coleção (não exclui documentos)" aria-label={`Excluir ${c.nome}`} onClick={() => void excluir(c)}><Trash2 aria-hidden size={13} /></button>
          </span>
        </div>
        {criandoEm === c.id && formNova(nivel + 1)}
        {sub.length > 0 && aberta && <ul role="group">{sub.map((f) => no(f, nivel + 1))}</ul>}
      </li>
    );
  };

  const formNova = (nivel: number) => (
    <form onSubmit={criar} className="form-arvore" style={{ paddingLeft: 22 + nivel * 14 }}>
      <input autoFocus aria-label="Nome da nova coleção" placeholder="Nome da coleção" value={nome} onChange={(e) => setNome(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Escape") setCriandoEm(undefined); }} />
      <button className="botao" type="submit">Criar</button>
    </form>
  );

  const etqVisiveis = etiquetas.filter((e) => !filtroEtq.trim() || e.nome.toLocaleLowerCase("pt-BR").includes(filtroEtq.trim().toLocaleLowerCase("pt-BR")));

  return (
    <nav className="lateral-biblioteca" aria-label="Organização da biblioteca" style={{ width: largura }}>
      <div className="alca-lateral" role="separator" aria-orientation="vertical" aria-label="Redimensionar o painel de coleções e etiquetas" title="Arraste para redimensionar"
        onPointerDown={iniciarArraste} onPointerMove={moverArraste} onPointerUp={terminarArraste} onPointerCancel={terminarArraste} />
      <button className={`no-arvore raiz${!colecaoSelecionada && !etiquetaSelecionada ? " selecionado" : ""}`}
        onClick={() => { aoSelecionarColecao(""); aoSelecionarEtiqueta(""); }}>
        <Library aria-hidden size={15} /> <span className="nome">Todos os documentos</span>
        {totalDocumentos !== null && <span className="contagem">{totalDocumentos}</span>}
      </button>

      <div className="titulo-lateral">
        <span>Coleções</span>
        <button className="botao-icone" title="Nova coleção" aria-label="Nova coleção" onClick={() => { setCriandoEm(null); setNome(""); }}><FolderPlus aria-hidden size={14} /></button>
      </div>
      {criandoEm === null && formNova(0)}
      {colecoes.length > 6 && (
        <input type="search" className="busca-lateral" aria-label="Pesquisar coleções" placeholder="Pesquisar coleções" value={filtroCol} onChange={(e) => setFiltroCol(e.target.value)} />
      )}
      {visiveisCol && visiveisCol.size === 0 && <p className="subtitulo pequeno">Nenhuma coleção com esse nome.</p>}
      {colecoes.length === 0 && criandoEm === undefined && <p className="subtitulo pequeno">Coleções são pastas virtuais: um documento pode estar em várias, sem cópia de arquivo.</p>}
      <ul role="tree" aria-label="Coleções" className="arvore">{(filhos.get(null) ?? []).map((c) => no(c, 0))}</ul>

      <div className="titulo-lateral">
        <span>Etiquetas</span>
        <button className="botao-icone" title="Gerenciar etiquetas (renomear, cores, unificar)" aria-label="Gerenciar etiquetas" onClick={aoGerenciarEtiquetas}><Tags aria-hidden size={14} /></button>
      </div>
      {etiquetas.length > 8 && (
        <input type="search" className="busca-lateral" aria-label="Pesquisar etiquetas" placeholder="Pesquisar etiquetas" value={filtroEtq} onChange={(e) => setFiltroEtq(e.target.value)} />
      )}
      <ul className="lista-etiquetas-lateral" aria-label="Etiquetas">
        {etiquetas.length === 0 && <li className="subtitulo pequeno">Nenhuma etiqueta ainda.</li>}
        {etqVisiveis.map((e) => (
          <li key={e.id}>
            <button className={`no-arvore${etiquetaSelecionada === e.id ? " selecionado" : ""}`} aria-pressed={etiquetaSelecionada === e.id}
              onClick={() => aoSelecionarEtiqueta(etiquetaSelecionada === e.id ? "" : e.id)} title={e.nome}>
              <span className={`marcador-cor etiqueta-${e.cor}`} aria-hidden />
              <span className="nome">{e.nome}</span><span className="contagem">{e.num_documentos}</span>
            </button>
          </li>
        ))}
      </ul>

      {movendo && (
        <MoverColecao colecao={movendo} colecoes={colecoes} aoFechar={() => setMovendo(null)}
          aoMover={async (pai) => {
            try {
              await api.post(`/api/colecoes/${movendo.id}/mover`, { pai_id: pai });
              if (pai) setExpandidas((x) => new Set(x).add(pai));
              avisar("Coleção movida.");
              setMovendo(null);
              aoMudar();
            } catch (err) { avisarErro(err); }
          }} />
      )}
    </nav>
  );
}

function MoverColecao({ colecao, colecoes, aoFechar, aoMover }: {
  colecao: Agrupador; colecoes: Agrupador[]; aoFechar: () => void; aoMover: (pai: string | null) => Promise<void>;
}) {
  const proibidas = descendentes(colecoes, colecao.id);
  const [destino, setDestino] = useState<string>(colecao.pai_id ?? "");
  return (
    <Modal titulo={`Mover “${colecao.nome}”`} aoFechar={aoFechar}>
      <p className="subtitulo">Escolha a coleção superior. A coleção leva junto suas subcoleções e documentos. Uma coleção não pode ficar dentro de si mesma.</p>
      <label htmlFor="destino-colecao">Colocar dentro de</label>
      <select id="destino-colecao" className="entrada" value={destino} onChange={(e) => setDestino(e.target.value)}>
        <option value="">(nível principal)</option>
        {colecoesEmOrdem(colecoes).map(({ c, nivel }) => (
          <option key={c.id} value={c.id} disabled={proibidas.has(c.id)}>{"\u00a0\u00a0".repeat(nivel)}{c.nome}</option>
        ))}
      </select>
      <div className="grupo-botoes" style={{ marginTop: 12 }}>
        <button className="botao primario" onClick={() => void aoMover(destino || null)}>Mover</button>
        <button className="botao" onClick={aoFechar}>Cancelar</button>
      </div>
    </Modal>
  );
}
