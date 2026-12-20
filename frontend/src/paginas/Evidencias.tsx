// Evidências do projeto ativo (EVI-001..007): matrizes com rastreabilidade por célula, banco de
// conceitos e banco de argumentos. Nada é consolidado ou pontuado automaticamente.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ArrowLeft, Copy, History, Maximize2, Minimize2, Pencil, Plus, Trash2 } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import {
  ROTULOS_ESTADO_REVISAO, ROTULOS_NATUREZA, ROTULOS_PREENCHIMENTO,
  type Argumento, type CelulaMatriz, type ColunaMatriz, type Conceito, type Definicao, type Matriz, type Projeto, type ResumoFichamento,
} from "../tipos";
import { FonteInfo } from "../componentes/FonteInfo";
import { AvisoIntegridade, BotaoExportar, SeloIntegridade } from "../componentes/Integridade";
import { Modal } from "../componentes/FormularioProjeto";
import { SeletorDocumento, SeletorFonte } from "../componentes/SeletorFonte";

type Aba = "matrizes" | "conceitos" | "argumentos";

export function Evidencias({ aba, id }: { aba: Aba; id?: string }) {
  const { projetos, projetoAtivoId, definirProjetoAtivo } = useEpisteme();
  const projeto = projetos.find((p) => p.id === projetoAtivoId);
  if (!projeto) {
    return (
      <>
        <div className="cabecalho-pagina"><div><h1>Evidências</h1>
          <div className="subtitulo">Matrizes, conceitos e argumentos pertencem a um projeto. Escolha o projeto de trabalho.</div></div></div>
        <ul className="lista-selecao">
          {projetos.map((p) => <li key={p.id}><button className="botao discreto" onClick={() => definirProjetoAtivo(p.id)}>{p.titulo}</button></li>)}
          {projetos.length === 0 && <li><a href="#/projetos/novo">Criar um projeto</a></li>}
        </ul>
      </>
    );
  }
  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Evidências</h1>
          <div className="subtitulo">Projeto: {projeto.titulo}. Contagens e organização não expressam verdade nem qualidade metodológica; a avaliação é do pesquisador.</div>
        </div>
      </div>
      <div className="abas" role="tablist">
        {(["matrizes", "conceitos", "argumentos"] as Aba[]).map((a) => (
          <a key={a} role="tab" aria-selected={aba === a} className={`aba${aba === a ? " ativa" : ""}`} href={`#/evidencias/${a}`}>
            {a === "matrizes" ? "Matrizes" : a === "conceitos" ? "Banco de conceitos" : "Banco de argumentos"}
          </a>
        ))}
      </div>
      <div style={{ marginTop: 12 }}>
        {aba === "matrizes" ? (id ? <EditorMatriz key={id} id={id} projeto={projeto} /> : <ListaMatrizes projeto={projeto} />)
          : aba === "conceitos" ? <BancoConceitos projeto={projeto} /> : <BancoArgumentos projeto={projeto} />}
      </div>
    </>
  );
}

// ---------------- matrizes ----------------
interface ResumoMatriz { id: string; titulo: string; modelo: string | null; num_colunas: number; num_linhas: number; versao: number; origem_matriz_id: string | null; atualizado_em: string }
interface ModeloMatriz { id: string; nome: string; colunas: ColunaMatriz[]; sistema: boolean }

function ListaMatrizes({ projeto }: { projeto: Projeto }) {
  const { avisarErro, avisar } = useEpisteme();
  const [lista, setLista] = useState<ResumoMatriz[] | null>(null);
  const [modelos, setModelos] = useState<ModeloMatriz[]>([]);
  const [criando, setCriando] = useState(false);
  const [titulo, setTitulo] = useState("");
  const [modelo, setModelo] = useState("caracterizacao_estudos");
  const [descricao, setDescricao] = useState("");
  useEffect(() => {
    api.get<ResumoMatriz[]>(`/api/projetos/${projeto.id}/matrizes`).then(setLista).catch(avisarErro);
    api.get<{ modelos: ModeloMatriz[] }>("/api/matrizes/modelos").then((r) => setModelos(r.modelos)).catch(avisarErro);
  }, [projeto.id, avisarErro]);
  const m = modelos.find((x) => x.id === modelo);
  return (
    <>
      <div className="grupo-botoes"><button className="botao primario" onClick={() => setCriando(true)}><Plus aria-hidden size={14} /> Nova matriz</button></div>
      {lista === null ? <p className="subtitulo">Carregando…</p> : lista.length === 0 ? <p className="subtitulo">Nenhuma matriz neste projeto.</p> : (
        <table className="tabela" style={{ marginTop: 8 }}>
          <thead><tr><th>Título</th><th>Modelo</th><th>Linhas</th><th>Colunas</th><th>Versão</th><th>Atualizada</th></tr></thead>
          <tbody>{lista.map((x) => (
            <tr key={x.id} onClick={() => irPara(`/evidencias/matrizes/${x.id}`)}>
              <td><a href={`#/evidencias/matrizes/${x.id}`}>{x.titulo}</a>{x.origem_matriz_id && <span className="chip">reutilizada</span>}</td>
              <td>{modelos.find((md) => md.id === x.modelo)?.nome ?? x.modelo}</td><td>{x.num_linhas}</td><td>{x.num_colunas}</td><td>{x.versao}</td><td>{formatarData(x.atualizado_em)}</td>
            </tr>))}
          </tbody>
        </table>
      )}
      {criando && (
        <Modal titulo="Nova matriz" aoFechar={() => setCriando(false)}>
          <form className="grade-form" onSubmit={async (e) => {
            e.preventDefault();
            try {
              const n = await api.post<Matriz>(`/api/projetos/${projeto.id}/matrizes`, { titulo: titulo.trim(), modelo, descricao: descricao.trim() || null });
              avisar("Matriz criada."); irPara(`/evidencias/matrizes/${n.id}`);
            } catch (err) { avisarErro(err); }
          }}>
            <label htmlFor="nm-titulo">Título</label>
            <input id="nm-titulo" required value={titulo} onChange={(e) => setTitulo(e.target.value)} />
            <label htmlFor="nm-modelo">Modelo</label>
            <select id="nm-modelo" value={modelo} onChange={(e) => setModelo(e.target.value)}>
              {modelos.map((x) => <option key={x.id} value={x.id}>{x.nome}{x.sistema ? "" : " (próprio)"}</option>)}
            </select>
            {m && <p className="subtitulo">Colunas: {m.colunas.map((c) => c.nome).join(", ")}. As colunas podem ser alteradas depois, para pesquisas qualitativas, empíricas, teóricas ou documentais.</p>}
            <label htmlFor="nm-descricao">Descrição (opcional)</label>
            <textarea id="nm-descricao" rows={3} value={descricao} onChange={(e) => setDescricao(e.target.value)} />
            <div className="acoes"><button className="botao" type="button" onClick={() => setCriando(false)}>Cancelar</button><button className="botao primario" type="submit">Criar</button></div>
          </form>
        </Modal>
      )}
    </>
  );
}

function EditorMatriz({ id, projeto }: { id: string; projeto: Projeto }) {
  const { projetos, avisar, avisarErro, confirmar } = useEpisteme();
  const [m, setM] = useState<Matriz | null>(null);
  const [celulaAberta, setCelulaAberta] = useState<{ linha: string; coluna: string } | null>(null);
  const [addLinha, setAddLinha] = useState(false);
  const [editandoColunas, setEditandoColunas] = useState(false);
  const [reutilizando, setReutilizando] = useState(false);
  // 006-D: posição de rolagem, célula aberta e modo expandido preservados ao sair e voltar à matriz
  const chaveVista = `episteme.matriz.vista:${id}`;
  const vistaSalva = useMemo(() => { try { return JSON.parse(sessionStorage.getItem(chaveVista) ?? "null") as { x: number; y: number; janela: number; celula: { linha: string; coluna: string } | null } | null; } catch { return null; } }, [chaveVista]);
  const [expandida, setExpandidaEstado] = useState(() => localStorage.getItem(`episteme.matriz.expandida:${id}`) === "1");
  const setExpandida = (v: boolean) => { setExpandidaEstado(v); localStorage.setItem(`episteme.matriz.expandida:${id}`, v ? "1" : "0"); };
  const rolagem = useRef<HTMLDivElement | null>(null);
  const restaurada = useRef(false);
  const vistaPronta = useRef(false); // só grava a posição depois de restaurar a anterior
  const [larguras, setLarguras] = useState<Record<string, number>>({});
  const [versoes, setVersoes] = useState<{ versao: number; motivo: string | null; criado_em: string }[] | null>(null);
  const carregar = useCallback(() => api.get<Matriz>(`/api/matrizes/${id}`).then(setM).catch(avisarErro), [id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  useEffect(() => {
    if (!m || restaurada.current) return;
    restaurada.current = true;
    if (vistaSalva) {
      requestAnimationFrame(() => {
        if (rolagem.current) { rolagem.current.scrollLeft = vistaSalva.x; rolagem.current.scrollTop = vistaSalva.y; }
        window.scrollTo(0, vistaSalva.janela);
        vistaPronta.current = true;
      });
      if (vistaSalva.celula && m.linhas.some((l) => l.id === vistaSalva.celula!.linha)) setCelulaAberta(vistaSalva.celula);
    } else vistaPronta.current = true;
  }, [m, vistaSalva]);
  useEffect(() => {
    if (!m) return; // antes de carregar não há grade: não sobrescreve a posição guardada
    const salvar = () => { if (vistaPronta.current) sessionStorage.setItem(chaveVista, JSON.stringify({
      x: rolagem.current?.scrollLeft ?? 0, y: rolagem.current?.scrollTop ?? 0, janela: window.scrollY, celula: celulaAberta })); };
    const el = rolagem.current;
    el?.addEventListener("scroll", salvar, { passive: true });
    window.addEventListener("scroll", salvar, { passive: true });
    salvar();
    return () => { el?.removeEventListener("scroll", salvar); window.removeEventListener("scroll", salvar); };
  }, [chaveVista, celulaAberta, m]);
  if (!m) return <p className="subtitulo">Carregando…</p>;

  const salvarCelula = async (lid: string, col: ColunaMatriz, dados: { valor?: unknown; natureza?: string; observacao?: string; estado_preenchimento?: string }, atual?: CelulaMatriz) => {
    try {
      setM(await api.put<Matriz>(`/api/matrizes/linhas/${lid}/celulas/${col.id}`, { valor: dados.valor !== undefined ? dados.valor : atual?.valor ?? null,
        natureza: dados.natureza, observacao: dados.observacao, estado_preenchimento: dados.estado_preenchimento }));
    } catch (e) { avisarErro(e); }
  };
  const excluirLinha = async (lid: string) => {
    if (!(await confirmar({ titulo: "Excluir linha", mensagem: "A linha, suas células e vínculos de fonte serão excluídos. Documentos e fichamentos não são alterados.", rotuloConfirmar: "Excluir", perigo: true }))) return;
    try { setM(await api.del<Matriz>(`/api/matrizes/linhas/${lid}`)); } catch (e) { avisarErro(e); }
  };
  const largura = (c: ColunaMatriz) => larguras[c.id] ?? c.largura ?? (c.tipo === "trecho" || c.tipo === "texto" ? 240 : 170);
  const iniciarAjuste = (e: React.PointerEvent, c: ColunaMatriz) => {
    e.preventDefault(); e.stopPropagation();
    const x0 = e.clientX, w0 = largura(c);
    let atual = w0;
    const mover = (ev: PointerEvent) => { atual = Math.max(80, Math.min(1200, Math.round(w0 + ev.clientX - x0))); setLarguras((l) => ({ ...l, [c.id]: atual })); };
    const soltar = async () => {
      window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltar);
      if (atual === w0) return;
      try {
        const n = await api.put<Matriz>(`/api/matrizes/${m.id}`, { colunas: m.colunas.map((x) => (x.id === c.id ? { ...x, largura: atual } : x)), motivo: "largura de coluna" });
        setM(n); setLarguras((l) => { const r = { ...l }; delete r[c.id]; return r; });
      } catch (err) { avisarErro(err); }
    };
    window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltar);
  };
  const sel = celulaAberta && m.linhas.find((l) => l.id === celulaAberta.linha);
  const colSel = celulaAberta && m.colunas.find((c) => c.id === celulaAberta.coluna);
  const exibir = (c: ColunaMatriz, cel?: CelulaMatriz) => {
    if (!cel) return "";
    if (cel.estado_preenchimento === "nao_informado") return <span className="estado-celula">não informado pela fonte</span>;
    if (cel.estado_preenchimento === "nao_aplicavel") return <span className="estado-celula">não se aplica</span>;
    return cel.exibicao ?? (c.tipo === "estado_revisao" ? ROTULOS_ESTADO_REVISAO[String(cel.valor)] : cel.valor) ?? "";
  };

  return (
    <>
      <div className="grupo-botoes" style={{ marginBottom: 4 }}>
        <a className="botao discreto" href="#/evidencias/matrizes"><ArrowLeft aria-hidden size={14} /> Matrizes</a>
        <h2 style={{ margin: 0, flex: "1 1 300px" }}>{m.titulo}</h2><span className="subtitulo">versão {m.versao} · {m.linhas.length} linha(s)</span>
      </div>
      {m.descricao && <p className="subtitulo">{m.descricao}</p>}
      <div className="grupo-botoes" style={{ marginBottom: 8 }}>
        <button className="botao primario" onClick={() => setAddLinha(true)}><Plus aria-hidden size={14} /> Linha</button>
        <button className="botao" onClick={() => setEditandoColunas(true)}>Colunas</button>
        <button className="botao" onClick={() => setExpandida(!expandida)} aria-pressed={expandida}>
          {expandida ? <><Minimize2 aria-hidden size={14} /> Recolher células</> : <><Maximize2 aria-hidden size={14} /> Expandir células</>}
        </button>
        <BotaoExportar url={`/api/matrizes/${m.id}/exportar?formato=xlsx`} rotulo="XLSX" />
        <BotaoExportar url={`/api/matrizes/${m.id}/exportar?formato=md`} rotulo="Markdown" icone={false} />
        <button className="botao" onClick={() => setReutilizando(true)}><Copy aria-hidden size={14} /> Reutilizar</button>
        <button className="botao" onClick={() => api.get<{ versoes: { versao: number; motivo: string | null; criado_em: string }[] }>(`/api/matrizes/${m.id}/versoes`).then((r) => setVersoes(r.versoes)).catch(avisarErro)}><History aria-hidden size={14} /> Versões</button>
        <button className="botao-icone" aria-label="Excluir matriz" title="Excluir matriz" onClick={async () => {
          if (!(await confirmar({ titulo: "Excluir matriz", mensagem: "A matriz e suas células serão excluídas. Documentos e fichamentos não são alterados.", rotuloConfirmar: "Excluir", perigo: true }))) return;
          try { await api.del(`/api/matrizes/${m.id}`); avisar("Matriz excluída."); irPara("/evidencias/matrizes"); } catch (e) { avisarErro(e); }
        }}><Trash2 aria-hidden size={15} /></button>
      </div>
      <p className="subtitulo"><AlertTriangle aria-hidden size={12} /> Células marcadas “sem fonte” têm conteúdo sem suporte documental registrado. Clique numa célula para editar; arraste a borda do cabeçalho para ajustar a largura.</p>
      <div className="grade-matriz-rolagem" ref={rolagem}>
        <table className="grade-matriz" style={{ tableLayout: "fixed", width: 44 + m.colunas.reduce((t, c) => t + largura(c), 0) }}>
          <colgroup><col style={{ width: 44 }} />{m.colunas.map((c) => <col key={c.id} style={{ width: largura(c) }} />)}</colgroup>
          <thead><tr><th className="col-acoes" />{m.colunas.map((c, i) => (
            <th key={c.id} title={`Tipo: ${c.tipo}`} className={i === 0 ? "fixa" : undefined}>
              {c.nome}
              <span className="alca-coluna" role="separator" aria-orientation="vertical" aria-label={`Ajustar largura de ${c.nome}`} onPointerDown={(e) => iniciarAjuste(e, c)} />
            </th>))}</tr></thead>
          <tbody>
            {m.linhas.map((l) => (
              <tr key={l.id}>
                <td className="col-acoes">
                  <button className="botao-icone" aria-label="Excluir linha" title="Excluir linha" onClick={() => void excluirLinha(l.id)}><Trash2 aria-hidden size={13} /></button>
                  {l.fichamento_id && <a href={`#/fichamentos/${l.fichamento_id}`} title="Linha criada a partir de um fichamento">fich.</a>}
                </td>
                {m.colunas.map((c, i) => {
                  const cel = l.celulas[c.id];
                  const aberta = celulaAberta?.linha === l.id && celulaAberta.coluna === c.id;
                  const bloqueada = cel?.fontes.some((f) => f.integridade?.estado === "bloqueada");
                  return (
                    <td key={c.id} className={`celula${i === 0 ? " fixa" : ""}${aberta ? " aberta" : ""}${cel?.sem_suporte_documental ? " sem-suporte" : ""}`}
                      onClick={() => setCelulaAberta({ linha: l.id, coluna: c.id })} tabIndex={0}
                      onKeyDown={(e) => { if (e.key === "Enter") setCelulaAberta({ linha: l.id, coluna: c.id }); }}>
                      <div className={`valor-celula${expandida ? " expandida" : ""}`}>{exibir(c, cel)}</div>
                      {cel && (cel.fontes.length > 0 || cel.sem_suporte_documental || cel.natureza === "autoral" || cel.natureza === "metadado") && (
                        <div className="marcas-celula">
                          {cel.fontes.length > 0 && <span className="chip">{cel.fontes.length} fonte{cel.fontes.length > 1 ? "s" : ""}</span>}
                          {cel.natureza === "autoral" && <span className="chip">autoral</span>}
                          {cel.natureza === "metadado" && <span className="chip">metadados</span>}
                          {bloqueada && <span className="chip perigo">citação não verificada</span>}
                          {cel.sem_suporte_documental && <span className="chip atencao">sem fonte</span>}
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
            {m.linhas.length === 0 && <tr><td colSpan={m.colunas.length + 1} className="subtitulo">Nenhuma linha. Adicione um documento, um fichamento ou uma linha vazia.</td></tr>}
          </tbody>
        </table>
      </div>

      {sel && colSel && (
        <EditorCelula key={`${sel.id}-${colSel.id}`} linhaId={sel.id} coluna={colSel} celula={sel.celulas[colSel.id]} documentoLinha={sel.documento_id}
          aoSalvar={(d) => void salvarCelula(sel.id, colSel, d, sel.celulas[colSel.id])}
          aoMudarMatriz={setM} aoRecarregar={() => void carregar()} aoFechar={() => setCelulaAberta(null)} />
      )}
      {addLinha && <AdicionarLinha matriz={m} projeto={projeto} aoFechar={() => setAddLinha(false)} aoAdicionar={(n) => { setM(n); setAddLinha(false); }} />}
      {editandoColunas && <EditarColunas matriz={m} aoFechar={() => setEditandoColunas(false)} aoSalvar={(n) => { setM(n); setEditandoColunas(false); }} />}
      {versoes && (
        <Modal titulo="Versões da matriz" aoFechar={() => setVersoes(null)}>
          <ul className="lista-compacta">
            {versoes.length === 0 && <li>Nenhuma versão anterior.</li>}
            {versoes.map((v) => <li key={v.versao}>Versão {v.versao} · {formatarData(v.criado_em)}{v.motivo ? ` · ${v.motivo}` : ""}</li>)}
          </ul>
          <p className="subtitulo">Cada célula também guarda suas versões (veja no editor da célula).</p>
        </Modal>
      )}
      {reutilizando && (
        <Modal titulo="Reutilizar matriz em outro projeto" aoFechar={() => setReutilizando(false)}>
          <p className="subtitulo">Cria uma cópia independente, com origem registrada e fontes copiadas.</p>
          <ul className="lista-selecao">
            {projetos.filter((p) => p.id !== m.projeto_id).map((p) => (
              <li key={p.id}><button className="botao discreto" title={p.titulo} onClick={async () => {
                try { await api.post(`/api/matrizes/${m.id}/reutilizar`, { projeto_id: p.id }); setReutilizando(false); avisar(`Cópia criada no projeto ${p.nome_curto ?? p.titulo}.`); }
                catch (e) { avisarErro(e); }
              }}>{p.nome_curto ?? p.titulo}</button></li>
            ))}
          </ul>
        </Modal>
      )}
    </>
  );
}

type VersaoCelula = { versao: number; motivo?: string | null; dados: { valor: unknown; natureza?: string; observacao?: string | null; estado_preenchimento?: string }; criado_em: string };

function EditorCelula({ linhaId, coluna, celula, documentoLinha, aoSalvar, aoMudarMatriz, aoRecarregar, aoFechar }: {
  linhaId: string; coluna: ColunaMatriz; celula?: CelulaMatriz; documentoLinha: string | null;
  aoSalvar: (d: { valor?: unknown; natureza?: string; observacao?: string; estado_preenchimento?: string }) => void;
  aoMudarMatriz: (m: Matriz) => void; aoRecarregar: () => void; aoFechar: () => void;
}) {
  const { avisarErro } = useEpisteme();
  const [valor, setValor] = useState(celula?.valor == null ? "" : String(celula.valor));
  const [obs, setObs] = useState(celula?.observacao ?? "");
  const [versoes, setVersoes] = useState<VersaoCelula[] | null>(null);
  const estado = celula?.estado_preenchimento ?? (celula?.valor != null && celula.valor !== "" ? "preenchida" : "vazia");
  useEffect(() => {
    const t = (e: KeyboardEvent) => e.key === "Escape" && aoFechar();
    window.addEventListener("keydown", t);
    return () => window.removeEventListener("keydown", t);
  }, [aoFechar]);
  const campoValor = () => {
    switch (coluna.tipo) {
      case "selecao":
        return <select id="cel-valor" value={valor} onChange={(e) => setValor(e.target.value)}><option value="">(vazio)</option>{(coluna.opcoes ?? []).map((o) => <option key={o}>{o}</option>)}</select>;
      case "estado_revisao":
        return <select id="cel-valor" value={valor} onChange={(e) => setValor(e.target.value)}><option value="">(vazio)</option>{Object.entries(ROTULOS_ESTADO_REVISAO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>;
      case "documento":
        return <SeletorDocumento id="cel-valor" valor={valor} aoMudar={setValor} />;
      case "numero":
        return <input id="cel-valor" inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} />;
      case "data":
        return <input id="cel-valor" value={valor} onChange={(e) => setValor(e.target.value)} placeholder="ex.: 2024 ou 2024-03-15" />;
      default:
        return <textarea id="cel-valor" className="amplo" rows={8} value={valor} onChange={(e) => setValor(e.target.value)} />;
    }
  };
  return (
    <aside className="cartao editor-celula painel-lateral" aria-label={`Célula ${coluna.nome}`}>
      <div className="grupo-botoes"><strong style={{ flex: 1 }} className="titulo-quebra">{coluna.nome}</strong><button className="botao discreto" onClick={aoFechar}>Fechar</button></div>
      <div className="grade-form">
        <label htmlFor="cel-valor">Valor</label>{campoValor()}
        <label>Situação do preenchimento</label>
        <div className="grupo-radio">
          {(["preenchida", "nao_informado", "nao_aplicavel"] as const).map((v) => (
            <label key={v}><input type="radio" name="preenchimento" checked={estado === v || (v === "preenchida" && estado === "vazia")}
              onChange={() => v === "preenchida" ? undefined : aoSalvar({ valor: null, estado_preenchimento: v })} /> {v === "preenchida" ? "Com valor (ou vazia)" : ROTULOS_PREENCHIMENTO[v]}</label>
          ))}
        </div>
        <label>Natureza do conteúdo</label>
        <div className="grupo-radio">
          {Object.entries(ROTULOS_NATUREZA).map(([v, r]) => (
            <label key={v}><input type="radio" name="natureza" checked={(celula?.natureza ?? "nao_informada") === v}
              onChange={() => aoSalvar({ valor: valor === "" ? null : valor, natureza: v })} /> {r}</label>
          ))}
        </div>
        <label htmlFor="cel-obs">Observação do pesquisador</label>
        <textarea id="cel-obs" rows={3} value={obs} onChange={(e) => setObs(e.target.value)} />
      </div>
      <div className="acoes">
        <button className="botao primario" onClick={() => aoSalvar({ valor: valor === "" ? null : valor, observacao: obs })}>Salvar célula</button>
        {celula && <button className="botao discreto" onClick={() => api.get<{ versoes: VersaoCelula[] }>(`/api/matrizes/celulas/${celula.id}/versoes`).then((r) => setVersoes(r.versoes)).catch(avisarErro)}><History aria-hidden size={13} /> Versões da célula</button>}
      </div>
      {versoes && (
        <section className="historico-celula" aria-label="Histórico de versões da célula">
          <div className="grupo-botoes"><strong style={{ flex: 1 }}>Histórico da célula</strong><button className="botao pequeno discreto" onClick={() => setVersoes(null)}>Fechar histórico</button></div>
          <p className="subtitulo">Cada edição guarda a versão anterior. Para voltar a um conteúdo, use “Copiar para o editor” e salve: a célula ganha uma nova versão e o histórico é mantido.</p>
          {versoes.length === 0 ? <p className="subtitulo">Nenhuma versão anterior.</p> : (
            <ol className="lista-versoes">
              {versoes.map((v) => {
                const est = v.dados?.estado_preenchimento;
                const especial = est && est !== "preenchida" && est !== "vazia";
                return (
                  <li key={v.versao}>
                    <div><strong>Versão {v.versao}</strong> · {formatarData(v.criado_em)}{v.motivo ? ` · ${v.motivo}` : ""}</div>
                    <dl className="propriedades compacta">
                      <dt>Valor</dt><dd className="quebra">{especial ? ROTULOS_PREENCHIMENTO[est] : v.dados?.valor == null || v.dados.valor === "" ? "(vazio)" : String(v.dados.valor)}</dd>
                      <dt>Natureza</dt><dd>{ROTULOS_NATUREZA[v.dados?.natureza ?? "nao_informada"] ?? v.dados?.natureza ?? "—"}</dd>
                      {v.dados?.observacao && <><dt>Observação</dt><dd className="quebra">{v.dados.observacao}</dd></>}
                    </dl>
                    {!especial && <button className="botao pequeno discreto" onClick={() => { setValor(v.dados?.valor == null ? "" : String(v.dados.valor)); setObs(v.dados?.observacao ?? ""); }}>Copiar para o editor</button>}
                  </li>
                );
              })}
            </ol>
          )}
        </section>
      )}
      {celula?.sem_suporte_documental && <div className="aviso atencao">Conteúdo sem fonte documental registrada. Vincule uma fonte ou classifique como autoral.</div>}
      <h3>Fontes ({celula?.fontes.length ?? 0})</h3>
      {(celula?.fontes ?? []).map((f) => (
        <div key={f.id} className="fonte-celula">
          {f.trecho && <blockquote className="citacao-previa">{f.trecho}</blockquote>}
          {f.nota && <p className="subtitulo">{f.nota}</p>}
          <FonteInfo f={f} integridade={f.integridade} tipo={f.trecho ? "citacao_direta" : "indireta"} aoMudar={aoRecarregar} />
          <button className="botao discreto" onClick={async () => {
            try { aoMudarMatriz(await api.del<Matriz>(`/api/matrizes/celulas/${celula!.id}/fontes/${f.id}`)); } catch (e) { avisarErro(e); }
          }}>Desvincular fonte</button>
        </div>
      ))}
      <details className="secao-compacta" open={!celula?.fontes.length}>
        <summary>Vincular fonte</summary>
        <SeletorFonte documentoInicial={documentoLinha} rotulo="Vincular" aoEnviar={async (fonte) => {
          try { aoMudarMatriz(await api.post<Matriz>(`/api/matrizes/linhas/${linhaId}/celulas/${coluna.id}/fontes`, { fonte })); } catch (e) { avisarErro(e); }
        }} />
      </details>
    </aside>
  );
}

interface PreviaMapeamento {
  fichamento: { id: string; titulo: string; modalidade: string };
  conteudos: { chave: string; rotulo: string; valor: unknown; natureza: string; exibicao?: string; tipo_item?: string }[];
  colunas: (ColunaMatriz & { sugestao: { origem: string; motivo: string } | null })[];
  aviso: string;
}

function AdicionarLinha({ matriz, projeto, aoFechar, aoAdicionar }: { matriz: Matriz; projeto: Projeto; aoFechar: () => void; aoAdicionar: (m: Matriz) => void }) {
  const { avisarErro } = useEpisteme();
  const [doc, setDoc] = useState("");
  const [fichs, setFichs] = useState<ResumoFichamento[]>([]);
  const [previa, setPrevia] = useState<PreviaMapeamento | null>(null);
  const [mapa, setMapa] = useState<Record<string, string>>({});
  useEffect(() => {
    Promise.all([api.get<ResumoFichamento[]>(`/api/fichamentos?projeto_id=${projeto.id}`), api.get<ResumoFichamento[]>("/api/fichamentos?central=true")])
      .then(([a, b]) => setFichs([...a, ...b])).catch(avisarErro);
  }, [projeto.id, avisarErro]);
  const abrirPrevia = async (fid: string) => {
    try {
      const p = await api.get<PreviaMapeamento>(`/api/matrizes/${matriz.id}/de-fichamento/previa?fichamento_id=${fid}`);
      setPrevia(p);
      setMapa(Object.fromEntries(p.colunas.map((c) => [c.id, c.sugestao?.origem ?? ""])));
    } catch (e) { avisarErro(e); }
  };
  const resumo = (v: unknown, n = 140) => { const t = String(v ?? ""); return t.length > n ? t.slice(0, n - 1) + "…" : t; };
  if (previa) {
    return (
      <Modal titulo={`Prévia: “${previa.fichamento.titulo}” → linha da matriz`} aoFechar={aoFechar} largo>
        <div className="aviso informacao">{previa.aviso} Discussão teórica não é tratada como resultado empírico sem a sua escolha.</div>
        <table className="tabela mapeamento">
          <thead><tr><th>Coluna</th><th>Conteúdo</th><th>Prévia</th></tr></thead>
          <tbody>
            {previa.colunas.map((c) => {
              const escolha = mapa[c.id] ?? "";
              const ct = previa.conteudos.find((x) => x.chave === escolha);
              const opcoes = previa.conteudos.filter((x) => (c.tipo === "documento" ? x.chave === "metadado:documento" : x.chave !== "metadado:documento"));
              return (
                <tr key={c.id}>
                  <td><strong className="titulo-quebra">{c.nome}</strong>{c.sugestao && <div className="subtitulo">sugerido: {c.sugestao.motivo}</div>}</td>
                  <td>
                    <select aria-label={`Conteúdo para ${c.nome}`} value={escolha} onChange={(e) => setMapa({ ...mapa, [c.id]: e.target.value })}>
                      <option value="">Deixar vazia</option>
                      <option value="estado:nao_informado">Não informado pela fonte</option>
                      <option value="estado:nao_aplicavel">Não se aplica</option>
                      {opcoes.map((x) => <option key={x.chave} value={x.chave}>{x.rotulo}{x.chave.startsWith("item:") ? ` — ${resumo(x.valor, 50)}` : ""}</option>)}
                    </select>
                  </td>
                  <td>{ct ? <><span className={`chip${ct.natureza === "documental" ? " acento" : ""}`}>{ROTULOS_NATUREZA[ct.natureza] ?? ct.natureza}</span> <span className="titulo-quebra">{resumo(ct.exibicao ?? ct.valor)}</span></>
                    : escolha.startsWith("estado:") ? <span className="estado-celula">{ROTULOS_PREENCHIMENTO[escolha.slice(7)]}</span> : <span className="subtitulo">vazia</span>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className="acoes">
          <button className="botao" type="button" onClick={() => setPrevia(null)}>Voltar</button>
          <button className="botao primario" type="button" onClick={async () => {
            const mapeamento = Object.fromEntries(Object.entries(mapa).filter(([, v]) => v).map(([k, v]) =>
              [k, v.startsWith("estado:") ? { origem: null, estado: v.slice(7) } : { origem: v }]));
            try { aoAdicionar(await api.post<Matriz>(`/api/matrizes/${matriz.id}/de-fichamento`, { fichamento_id: previa.fichamento.id, mapeamento })); }
            catch (e) { avisarErro(e); }
          }}>Criar linha</button>
        </div>
      </Modal>
    );
  }
  return (
    <Modal titulo="Adicionar linha" aoFechar={aoFechar} largo>
      <h3>A partir de um documento</h3>
      <div className="linha-campos">
        <label className="campo">Documento<SeletorDocumento valor={doc} aoMudar={setDoc} rotuloVazio="(linha vazia)" /></label>
      </div>
      <div className="grupo-botoes" style={{ marginTop: 8 }}>
        <button className="botao primario" onClick={async () => { try { aoAdicionar(await api.post<Matriz>(`/api/matrizes/${matriz.id}/linhas`, { documento_id: doc || null })); } catch (e) { avisarErro(e); } }}>Adicionar</button>
      </div>
      <h3>A partir de um fichamento</h3>
      <p className="subtitulo">Você verá uma prévia e escolherá o conteúdo de cada coluna. Autor e ano vêm dos metadados aprovados; as fontes são copiadas; nada é redigitado.</p>
      <ul className="lista-selecao">
        {fichs.length === 0 && <li className="subtitulo">Nenhum fichamento deste projeto ou da biblioteca central.</li>}
        {fichs.map((f) => (
          <li key={f.id}><button className="botao discreto" onClick={() => void abrirPrevia(f.id)}>
            <span className="titulo-quebra">{f.titulo}</span><span className="subtitulo">{f.projeto_id ? "" : "biblioteca central"}</span>
          </button></li>
        ))}
      </ul>
    </Modal>
  );
}

const TIPOS_COLUNA: Record<string, string> = {
  texto: "Texto", numero: "Número", data: "Data", selecao: "Seleção", documento: "Documento", trecho: "Trecho", conceito: "Conceito", estado_revisao: "Estado de revisão",
};

function EditarColunas({ matriz, aoFechar, aoSalvar }: { matriz: Matriz; aoFechar: () => void; aoSalvar: (m: Matriz) => void }) {
  const { avisarErro } = useEpisteme();
  const [cols, setCols] = useState<ColunaMatriz[]>(matriz.colunas.map((c) => ({ ...c })));
  const mudar = (i: number, d: Partial<ColunaMatriz>) => setCols(cols.map((c, j) => (j === i ? { ...c, ...d } : c)));
  return (
    <Modal titulo="Colunas da matriz" aoFechar={aoFechar} largo>
      <p className="subtitulo">Remover uma coluna não apaga os valores já gravados: eles ficam guardados e voltam se a coluna for recriada com o mesmo identificador.</p>
      <table className="tabela">
        <thead><tr><th>Nome</th><th>Tipo</th><th>Opções (seleção, separadas por ;)</th><th /></tr></thead>
        <tbody>{cols.map((c, i) => (
          <tr key={i}>
            <td><input value={c.nome} onChange={(e) => mudar(i, { nome: e.target.value })} aria-label="Nome da coluna" /></td>
            <td><select className="entrada" value={c.tipo} onChange={(e) => mudar(i, { tipo: e.target.value })} aria-label="Tipo da coluna">{Object.entries(TIPOS_COLUNA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></td>
            <td>{c.tipo === "selecao" && <input value={(c.opcoes ?? []).join("; ")} onChange={(e) => mudar(i, { opcoes: e.target.value.split(";").map((o) => o.trim()).filter(Boolean) })} aria-label="Opções" />}</td>
            <td><button className="botao-icone" aria-label="Remover coluna" onClick={() => setCols(cols.filter((_, j) => j !== i))}><Trash2 aria-hidden size={13} /></button></td>
          </tr>))}
        </tbody>
      </table>
      <div className="acoes">
        <button className="botao" onClick={() => setCols([...cols, { id: `c${Date.now().toString(36)}`, nome: "Nova coluna", tipo: "texto" }])}><Plus aria-hidden size={14} /> Coluna</button>
        <button className="botao primario" onClick={async () => {
          try { aoSalvar(await api.put<Matriz>(`/api/matrizes/${matriz.id}`, { colunas: cols, motivo: "colunas alteradas" })); } catch (e) { avisarErro(e); }
        }}>Salvar colunas</button>
      </div>
    </Modal>
  );
}

// ---------------- conceitos ----------------
// 006-A §9: conceitos, definições e relações são editáveis com histórico; corrigir a natureza de
// uma definição (ex.: citação direta digitada errado) não exige excluí-la.
const ROTULOS_NAT_DEF: Record<string, string> = {
  citacao_direta: "Citação direta", parafrase: "Paráfrase", sintese: "Síntese", autoral: "Formulação do pesquisador",
};
const ROTULOS_REL: Record<string, string> = { convergencia: "Convergência", divergencia: "Divergência", complementaridade: "Complementaridade" };

interface VersaoRegistro { versao: number; motivo: string | null; criado_em: string; dados: Record<string, unknown> }

function ModalVersoes({ titulo, url, atual, render, aoFechar }: {
  titulo: string; url: string; atual: number; render: (d: Record<string, unknown>) => React.ReactNode; aoFechar: () => void;
}) {
  const { avisarErro } = useEpisteme();
  const [versoes, setVersoes] = useState<VersaoRegistro[] | null>(null);
  useEffect(() => { api.get<{ versoes: VersaoRegistro[] }>(url).then((r) => setVersoes(r.versoes)).catch(avisarErro); }, [url, avisarErro]);
  return (
    <Modal titulo={titulo} aoFechar={aoFechar} largo>
      <p className="subtitulo">Cada alteração guarda o estado anterior. Versão atual: {atual}.</p>
      {versoes === null && <p>Carregando…</p>}
      {versoes?.length === 0 && <p>Nenhuma versão anterior.</p>}
      {versoes?.map((v) => (
        <details key={v.versao} className="secao-compacta">
          <summary>Versão {v.versao} · {formatarData(v.criado_em)}{v.motivo ? ` · ${v.motivo}` : ""}</summary>
          {render(v.dados)}
        </details>
      ))}
    </Modal>
  );
}

function BancoConceitos({ projeto }: { projeto: Projeto }) {
  const { avisarErro, confirmar, projetos, avisar } = useEpisteme();
  const [lista, setLista] = useState<{ id: string; nome: string; num_definicoes: number; origem_conceito_id: string | null }[] | null>(null);
  const [atual, setAtual] = useState<Conceito | null>(null);
  const [nome, setNome] = useState("");
  const [editandoNome, setEditandoNome] = useState<string | null>(null);
  const [editandoDef, setEditandoDef] = useState<Definicao | null>(null);
  const [verVersoes, setVerVersoes] = useState(false);
  const carregar = useCallback(() => api.get<typeof lista>(`/api/projetos/${projeto.id}/conceitos`).then(setLista).catch(avisarErro), [projeto.id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  const abrir = (cid: string) => api.get<Conceito>(`/api/conceitos/${cid}`).then(setAtual).catch(avisarErro);
  const atualizar = (c: Conceito) => { setAtual(c); void carregar(); };
  return (
    <div className="duas-colunas banco">
      <section className="cartao">
        <form className="grupo-botoes" onSubmit={async (e) => {
          e.preventDefault(); if (!nome.trim()) return;
          try { atualizar(await api.post<Conceito>(`/api/projetos/${projeto.id}/conceitos`, { nome: nome.trim() })); setNome(""); } catch (err) { avisarErro(err); }
        }}>
          <input placeholder="Novo conceito" value={nome} onChange={(e) => setNome(e.target.value)} aria-label="Nome do novo conceito" />
          <button className="botao primario" type="submit">Criar</button>
        </form>
        <div className="grupo-botoes pequeno margem-topo">
          <BotaoExportar url={`/api/projetos/${projeto.id}/conceitos/exportar?formato=docx`} rotulo="DOCX" discreto />
          <BotaoExportar url={`/api/projetos/${projeto.id}/conceitos/exportar?formato=md`} rotulo="Markdown" icone={false} discreto />
        </div>
        <ul className="lista-selecao">
          {lista?.map((c) => (
            <li key={c.id}><button className={`botao discreto${atual?.id === c.id ? " ativo" : ""}`} onClick={() => void abrir(c.id)}>
              <span className="texto-truncado">{c.nome}</span> <span className="contagem">{c.num_definicoes}</span>
            </button></li>
          ))}
          {lista?.length === 0 && <li className="subtitulo">Nenhum conceito.</li>}
        </ul>
      </section>
      <section className="cartao">
        {!atual ? <p className="subtitulo">Escolha um conceito. Definições de autores diferentes ficam lado a lado; o sistema não as consolida.</p> : (
          <>
            <div className="grupo-botoes">
              {editandoNome === null ? (
                <h2 className="cresce">{atual.nome} <span className="subtitulo">versão {atual.versao}</span></h2>
              ) : (
                <form className="grupo-botoes cresce" onSubmit={async (e) => {
                  e.preventDefault(); if (!editandoNome.trim()) return;
                  try { atualizar(await api.put<Conceito>(`/api/conceitos/${atual.id}`, { nome: editandoNome.trim(), observacoes: atual.observacoes })); setEditandoNome(null); } catch (err) { avisarErro(err); }
                }}>
                  <input className="cresce" value={editandoNome} onChange={(e) => setEditandoNome(e.target.value)} aria-label="Nome do conceito" autoFocus />
                  <button className="botao primario" type="submit">Salvar</button>
                  <button className="botao" type="button" onClick={() => setEditandoNome(null)}>Cancelar</button>
                </form>
              )}
              {editandoNome === null && <button className="botao-icone" aria-label="Renomear conceito" title="Renomear" onClick={() => setEditandoNome(atual.nome)}><Pencil aria-hidden size={14} /></button>}
              <button className="botao-icone" aria-label="Histórico do conceito" title="Histórico" onClick={() => setVerVersoes(true)}><History aria-hidden size={14} /></button>
              <select aria-label="Reutilizar em outro projeto" value="" onChange={async (e) => {
                if (!e.target.value) return;
                try { await api.post(`/api/conceitos/${atual.id}/reutilizar`, { projeto_id: e.target.value }); avisar("Cópia criada no outro projeto."); } catch (err) { avisarErro(err); }
              }}>
                <option value="">Reutilizar em…</option>
                {projetos.filter((p) => p.id !== projeto.id).map((p) => <option key={p.id} value={p.id}>{p.nome_curto ?? p.titulo}</option>)}
              </select>
              <button className="botao-icone" aria-label="Excluir conceito" onClick={async () => {
                if (!(await confirmar({ titulo: "Excluir conceito", mensagem: "O conceito, suas definições e relações serão excluídos.", rotuloConfirmar: "Excluir", perigo: true }))) return;
                try { await api.del(`/api/conceitos/${atual.id}`); setAtual(null); void carregar(); } catch (err) { avisarErro(err); }
              }}><Trash2 aria-hidden size={14} /></button>
            </div>
            <ol className="lista-trechos">
              {atual.definicoes.map((d) => (
                <li key={d.id} className={`item-trecho${d.natureza === "citacao_direta" ? " citacao" : " autoral"}`}>
                  <div className="linha-chips">
                    <span className="chip">{ROTULOS_NAT_DEF[d.natureza] ?? d.natureza}</span>
                    {d.natureza === "citacao_direta" && <SeloIntegridade integ={d.integridade} />}
                    {(d.autor || d.ano) && <span className="chip">{[d.autor, d.ano].filter(Boolean).join(", ")}</span>}
                    {d.referencial && <span className="chip">{d.referencial}</span>}
                    <span className="cresce" />
                    <button className="botao-icone" aria-label="Editar definição" title="Editar" onClick={() => setEditandoDef(d)}><Pencil aria-hidden size={13} /></button>
                    <button className="botao-icone" aria-label="Excluir definição" onClick={async () => {
                      if (!(await confirmar({ titulo: "Excluir definição", mensagem: "A definição será removida do conceito. O estado anterior fica no histórico.", rotuloConfirmar: "Excluir", perigo: true }))) return;
                      try { atualizar(await api.del<Conceito>(`/api/definicoes/${d.id}`)); } catch (e) { avisarErro(e); }
                    }}><Trash2 aria-hidden size={13} /></button>
                  </div>
                  {d.natureza === "citacao_direta"
                    ? <blockquote className="citacao-previa texto-documental">{d.fonte?.trecho ?? d.texto}</blockquote>
                    : <p className="texto-pesquisador"><span className="rotulo-natureza">{d.natureza === "autoral" ? "Texto do pesquisador" : `${ROTULOS_NAT_DEF[d.natureza] ?? d.natureza} (redação do pesquisador)`}</span><br />{d.texto}</p>}
                  {d.observacoes && <p className="subtitulo">{d.observacoes}</p>}
                  {d.natureza === "citacao_direta" && <AvisoIntegridade integ={d.integridade} />}
                  {d.fonte
                    ? <FonteInfo f={d.fonte} integridade={d.integridade} tipo={d.natureza === "citacao_direta" ? "citacao_direta" : "indireta"} aoMudar={() => void abrir(atual.id)} />
                    : d.natureza !== "autoral" && <span className="chip atencao">sem fonte documental</span>}
                </li>
              ))}
            </ol>
            <NovaDefinicao conceito={atual} aoCriar={atualizar} />
            <h3>Relações entre definições</h3>
            <ul className="lista-compacta">
              {atual.relacoes.map((r) => <ItemRelacao key={r.id} conceito={atual} r={r} aoMudar={atualizar} />)}
              {atual.relacoes.length === 0 && <li className="subtitulo">Nenhuma relação registrada.</li>}
            </ul>
            {atual.definicoes.length >= 2 && <NovaRelacao conceito={atual} aoCriar={atualizar} />}
            {editandoDef && <EditarDefinicao d={editandoDef} aoFechar={() => setEditandoDef(null)} aoSalvar={(c) => { atualizar(c); setEditandoDef(null); }} />}
            {verVersoes && (
              <ModalVersoes titulo={`Histórico de “${atual.nome}”`} url={`/api/conceitos/${atual.id}/versoes`} atual={atual.versao} aoFechar={() => setVerVersoes(false)}
                render={(dados) => {
                  const defs = (dados.definicoes as Definicao[] | undefined) ?? [];
                  return (
                    <>
                      <p><strong>{String(dados.nome ?? "")}</strong></p>
                      <ol className="lista-compacta">
                        {defs.map((d) => (
                          <li key={d.id} className={d.natureza === "citacao_direta" ? "texto-documental" : "texto-pesquisador"}>
                            <span className="rotulo-natureza">{ROTULOS_NAT_DEF[d.natureza] ?? d.natureza}{d.autor || d.ano ? ` · ${[d.autor, d.ano].filter(Boolean).join(", ")}` : ""}{d.referencial ? ` · ${d.referencial}` : ""}</span><br />
                            {d.natureza === "citacao_direta" ? d.fonte?.trecho ?? d.texto : d.texto}
                          </li>
                        ))}
                      </ol>
                    </>
                  );
                }} />
            )}
          </>
        )}
      </section>
    </div>
  );
}

function rotuloDefinicao(d: Definicao) {
  return [d.autor, d.ano].filter(Boolean).join(", ") || d.texto.slice(0, 50) || "definição";
}

function ItemRelacao({ conceito, r, aoMudar }: { conceito: Conceito; r: Conceito["relacoes"][number]; aoMudar: (c: Conceito) => void }) {
  const { avisarErro } = useEpisteme();
  const [editando, setEditando] = useState(false);
  const [tipo, setTipo] = useState(r.tipo);
  const [nota, setNota] = useState(r.nota ?? "");
  const rot = (did: string) => { const d = conceito.definicoes.find((x) => x.id === did); return d ? rotuloDefinicao(d) : "?"; };
  if (!editando) {
    return (
      <li>{rot(r.origem_id)} ↔ {rot(r.destino_id)}: <strong>{ROTULOS_REL[r.tipo] ?? r.tipo}</strong>{r.nota ? ` · ${r.nota}` : ""}{" "}
        <button className="botao discreto" onClick={() => setEditando(true)}>editar</button>
        <button className="botao discreto" onClick={async () => { try { aoMudar(await api.del<Conceito>(`/api/relacoes-definicao/${r.id}`)); } catch (e) { avisarErro(e); } }}>remover</button>
      </li>
    );
  }
  return (
    <li>
      <div className="linha-campos">
        <label className="campo"><span>Relação</span>
          <select value={tipo} onChange={(e) => setTipo(e.target.value)}>{Object.entries(ROTULOS_REL).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
        </label>
        <label className="campo"><span>Nota do pesquisador</span><input value={nota} onChange={(e) => setNota(e.target.value)} /></label>
      </div>
      <div className="grupo-botoes pequeno">
        <button className="botao primario" onClick={async () => {
          try { aoMudar(await api.put<Conceito>(`/api/relacoes-definicao/${r.id}`, { tipo, nota })); setEditando(false); } catch (e) { avisarErro(e); }
        }}>Salvar</button>
        <button className="botao" onClick={() => setEditando(false)}>Cancelar</button>
      </div>
    </li>
  );
}

function CamposAutoria({ autor, ano, referencial, setAutor, setAno, setReferencial }: {
  autor: string; ano: string; referencial: string; setAutor: (v: string) => void; setAno: (v: string) => void; setReferencial: (v: string) => void;
}) {
  return (
    <div className="linha-campos">
      <label className="campo"><span>Autor (como citado)</span><input value={autor} onChange={(e) => setAutor(e.target.value)} /></label>
      <label className="campo estreito"><span>Ano</span><input value={ano} onChange={(e) => setAno(e.target.value)} /></label>
      <label className="campo"><span>Referencial teórico</span><input value={referencial} onChange={(e) => setReferencial(e.target.value)} /></label>
    </div>
  );
}

function EditarDefinicao({ d, aoFechar, aoSalvar }: { d: Definicao; aoFechar: () => void; aoSalvar: (c: Conceito) => void }) {
  const { avisarErro } = useEpisteme();
  const [natureza, setNatureza] = useState(d.natureza);
  const [texto, setTexto] = useState(d.natureza === "citacao_direta" ? "" : d.texto);
  const [autor, setAutor] = useState(d.autor ?? "");
  const [ano, setAno] = useState(d.ano ?? "");
  const [referencial, setReferencial] = useState(d.referencial ?? "");
  const [observacoes, setObservacoes] = useState(d.observacoes ?? "");
  const [trocarFonte, setTrocarFonte] = useState(false);
  const eraDireta = d.natureza === "citacao_direta";
  const salvar = async (fonte?: Record<string, unknown>) => {
    const corpo: Record<string, unknown> = {
      natureza, autor: autor || null, ano: ano || null, referencial: referencial || null, observacoes: observacoes || null,
      motivo: natureza !== d.natureza ? `natureza corrigida (${d.natureza} → ${natureza})` : "definição editada",
    };
    if (natureza !== "citacao_direta") corpo.texto = texto;
    if (fonte) corpo.fonte = fonte;
    try { aoSalvar(await api.put<Conceito>(`/api/definicoes/${d.id}`, corpo)); } catch (e) { avisarErro(e); }
  };
  const precisaRedacao = natureza !== "citacao_direta" && !texto.trim();
  const precisaFonte = natureza === "citacao_direta" && !d.fonte;
  return (
    <Modal titulo="Editar definição" aoFechar={aoFechar} largo>
      <div className="grade-form">
        <label className="campo"><span>Natureza</span>
          <select value={natureza} onChange={(e) => setNatureza(e.target.value)}>
            {Object.entries(ROTULOS_NAT_DEF).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </label>
        {natureza !== d.natureza && (
          <div className="aviso informacao">
            {natureza === "citacao_direta"
              ? "Como citação direta, o texto passa a ser o trecho da fonte, verificado contra o documento. A versão anterior fica no histórico."
              : eraDireta
                ? "Deixando de ser citação direta, escreva abaixo a sua redação (paráfrase, síntese ou formulação própria). O trecho da fonte é mantido como apoio."
                : "A mudança de natureza fica registrada no histórico."}
          </div>
        )}
        {natureza === "citacao_direta"
          ? <div className="texto-documental"><span className="rotulo-natureza">Trecho da fonte</span><br />{d.fonte?.trecho ?? <em>sem fonte: escolha uma abaixo</em>}</div>
          : <label className="campo"><span>{natureza === "autoral" ? "Texto do pesquisador" : "Sua redação"}</span>
              <textarea rows={5} value={texto} onChange={(e) => setTexto(e.target.value)} placeholder={eraDireta ? "Escreva com suas palavras; não copie o trecho." : undefined} /></label>}
        <CamposAutoria autor={autor} ano={ano} referencial={referencial} setAutor={setAutor} setAno={setAno} setReferencial={setReferencial} />
        <label className="campo"><span>Observações</span><textarea rows={2} value={observacoes} onChange={(e) => setObservacoes(e.target.value)} /></label>
        {(trocarFonte || precisaFonte) && natureza !== "autoral" ? (
          <div className="secao-compacta">
            <p className="subtitulo">A nova fonte substitui a atual; a anterior fica no histórico.</p>
            <SeletorFonte exigirTrecho={natureza === "citacao_direta"} rotulo="Salvar com esta fonte" aoEnviar={(f) => salvar({ ...f })} />
          </div>
        ) : null}
      </div>
      <div className="acoes">
        {natureza !== "autoral" && !trocarFonte && d.fonte && <button className="botao" onClick={() => setTrocarFonte(true)}>Trocar fonte</button>}
        <button className="botao" onClick={aoFechar}>Cancelar</button>
        <button className="botao primario" disabled={precisaRedacao || precisaFonte} onClick={() => void salvar()}>Salvar</button>
      </div>
    </Modal>
  );
}

function NovaDefinicao({ conceito, aoCriar }: { conceito: Conceito; aoCriar: (c: Conceito) => void }) {
  const { avisarErro } = useEpisteme();
  const [natureza, setNatureza] = useState("citacao_direta");
  const [texto, setTexto] = useState("");
  const [autor, setAutor] = useState("");
  const [ano, setAno] = useState("");
  const [referencial, setReferencial] = useState("");
  const enviar = async (fonte: Record<string, unknown> | null) => {
    try {
      aoCriar(await api.post<Conceito>(`/api/conceitos/${conceito.id}/definicoes`, {
        natureza, texto: natureza === "citacao_direta" ? (fonte?.trecho ?? "") : texto, autor: autor || null, ano: ano || null, referencial: referencial || null, fonte,
      }));
      setTexto("");
    } catch (e) { avisarErro(e); }
  };
  return (
    <details className="secao-compacta">
      <summary>Adicionar definição</summary>
      <div className="grade-form">
        <label className="campo"><span>Natureza</span>
          <select value={natureza} onChange={(e) => setNatureza(e.target.value)}>
            {Object.entries(ROTULOS_NAT_DEF).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </label>
        <CamposAutoria autor={autor} ano={ano} referencial={referencial} setAutor={setAutor} setAno={setAno} setReferencial={setReferencial} />
        {natureza !== "citacao_direta" && (
          <label className="campo"><span>{natureza === "autoral" ? "Texto do pesquisador" : "Sua redação"}</span>
            <textarea rows={3} value={texto} onChange={(e) => setTexto(e.target.value)} /></label>
        )}
        {natureza === "autoral"
          ? <div className="acoes"><button className="botao primario" disabled={!texto.trim()} onClick={() => void enviar(null)}>Adicionar</button></div>
          : <SeletorFonte exigirTrecho={natureza === "citacao_direta"} rotulo="Adicionar com fonte" aoEnviar={(f) => {
              if (natureza !== "citacao_direta" && !texto.trim()) { avisarErro(new Error("Escreva a sua redação antes de adicionar.")); return; }
              void enviar({ ...f });
            }} />}
      </div>
    </details>
  );
}

function NovaRelacao({ conceito, aoCriar }: { conceito: Conceito; aoCriar: (c: Conceito) => void }) {
  const { avisarErro } = useEpisteme();
  const [a, setA] = useState(conceito.definicoes[0]?.id ?? "");
  const [b, setB] = useState(conceito.definicoes[1]?.id ?? "");
  const [tipo, setTipo] = useState("convergencia");
  const [nota, setNota] = useState("");
  return (
    <details className="secao-compacta">
      <summary>Relacionar definições</summary>
      <div className="linha-campos">
        <label className="campo"><span>Definição</span><select value={a} onChange={(e) => setA(e.target.value)}>{conceito.definicoes.map((d) => <option key={d.id} value={d.id}>{rotuloDefinicao(d)}</option>)}</select></label>
        <label className="campo"><span>Relação</span><select value={tipo} onChange={(e) => setTipo(e.target.value)}>{Object.entries(ROTULOS_REL).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></label>
        <label className="campo"><span>Com a definição</span><select value={b} onChange={(e) => setB(e.target.value)}>{conceito.definicoes.map((d) => <option key={d.id} value={d.id}>{rotuloDefinicao(d)}</option>)}</select></label>
      </div>
      <label className="campo"><span>Nota do pesquisador</span><input value={nota} onChange={(e) => setNota(e.target.value)} /></label>
      <div className="acoes">
        <button className="botao primario" disabled={!a || !b || a === b} onClick={async () => {
          try { aoCriar(await api.post<Conceito>(`/api/conceitos/${conceito.id}/relacoes`, { origem_id: a, destino_id: b, tipo, nota: nota || null })); setNota(""); } catch (e) { avisarErro(e); }
        }}>Relacionar</button>
      </div>
    </details>
  );
}

// ---------------- argumentos ----------------
// 006-A §10: rótulos no singular e no plural são mapas próprios (antes, "Favoráveis" sem o "s"
// virava "Favorávei"). Contagens não são indicadores de verdade.
const RELACOES = ["favoravel", "contraria", "contextual", "limitadora"] as const;
const REL_PLURAL: Record<string, string> = { favoravel: "Favoráveis", contraria: "Contrárias", contextual: "Contextuais", limitadora: "Limitadoras" };
const REL_SINGULAR: Record<string, string> = { favoravel: "Favorável", contraria: "Contrária", contextual: "Contextual", limitadora: "Limitadora" };
const ROTULOS_NOTA: Record<string, string> = { observacao: "Observação", interpretacao: "Interpretação", hipotese: "Hipótese", lacuna: "Lacuna" };
type Evidencia = Argumento["evidencias"][string][number];

function BancoArgumentos({ projeto }: { projeto: Projeto }) {
  const { avisarErro, confirmar, projetos, avisar } = useEpisteme();
  const [lista, setLista] = useState<{ id: string; enunciado: string; contagens: Record<string, number> }[] | null>(null);
  const [atual, setAtual] = useState<Argumento | null>(null);
  const [enunciado, setEnunciado] = useState("");
  const [editEnunciado, setEditEnunciado] = useState<string | null>(null);
  const [relacao, setRelacao] = useState("favoravel");
  const [justificativa, setJustificativa] = useState("");
  const [tipoNota, setTipoNota] = useState("observacao");
  const [nota, setNota] = useState("");
  const [verVersoes, setVerVersoes] = useState(false);
  const carregar = useCallback(() => api.get<typeof lista>(`/api/projetos/${projeto.id}/argumentos`).then(setLista).catch(avisarErro), [projeto.id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  const atualizar = (a: Argumento) => { setAtual(a); void carregar(); };
  return (
    <div className="duas-colunas banco">
      <section className="cartao">
        <form className="grade-form" onSubmit={async (e) => {
          e.preventDefault(); if (!enunciado.trim()) return;
          try { atualizar(await api.post<Argumento>(`/api/projetos/${projeto.id}/argumentos`, { enunciado: enunciado.trim() })); setEnunciado(""); } catch (err) { avisarErro(err); }
        }}>
          <label className="campo"><span>Enunciado do novo argumento</span>
            <textarea rows={2} value={enunciado} onChange={(e) => setEnunciado(e.target.value)} /></label>
          <div className="acoes"><button className="botao primario" type="submit">Criar argumento</button></div>
        </form>
        <div className="grupo-botoes pequeno margem-topo">
          <BotaoExportar url={`/api/projetos/${projeto.id}/argumentos/exportar?formato=docx`} rotulo="DOCX" discreto />
          <BotaoExportar url={`/api/projetos/${projeto.id}/argumentos/exportar?formato=md`} rotulo="Markdown" icone={false} discreto />
        </div>
        <ul className="lista-selecao">
          {lista?.map((a) => (
            <li key={a.id}><button className={`botao discreto${atual?.id === a.id ? " ativo" : ""}`} onClick={() => api.get<Argumento>(`/api/argumentos/${a.id}`).then(setAtual).catch(avisarErro)}>
              <span className="texto-truncado">{a.enunciado}</span>
              <span className="contagem" title="Evidências vinculadas: favoráveis / contrárias / contextuais / limitadoras (não indicam veracidade)">
                {a.contagens.favoravel}/{a.contagens.contraria}/{a.contagens.contextual}/{a.contagens.limitadora}
              </span>
            </button></li>
          ))}
          {lista?.length === 0 && <li className="subtitulo">Nenhum argumento.</li>}
        </ul>
      </section>
      <section className="cartao">
        {!atual ? <p className="subtitulo">Escolha um argumento para ver as evidências agrupadas por relação.</p> : (
          <>
            <div className="grupo-botoes">
              {editEnunciado === null ? (
                <h2 className="cresce">{atual.enunciado} <span className="subtitulo">versão {atual.versao}</span></h2>
              ) : (
                <form className="grade-form cresce" onSubmit={async (e) => {
                  e.preventDefault(); if (!editEnunciado.trim()) return;
                  try { atualizar(await api.put<Argumento>(`/api/argumentos/${atual.id}`, { enunciado: editEnunciado.trim(), observacoes: atual.observacoes })); setEditEnunciado(null); } catch (err) { avisarErro(err); }
                }}>
                  <label className="campo"><span>Enunciado</span><textarea rows={2} value={editEnunciado} onChange={(e) => setEditEnunciado(e.target.value)} autoFocus /></label>
                  <div className="acoes">
                    <button className="botao" type="button" onClick={() => setEditEnunciado(null)}>Cancelar</button>
                    <button className="botao primario" type="submit">Salvar</button>
                  </div>
                </form>
              )}
              {editEnunciado === null && <button className="botao-icone" aria-label="Editar enunciado" title="Editar enunciado" onClick={() => setEditEnunciado(atual.enunciado)}><Pencil aria-hidden size={14} /></button>}
              <button className="botao-icone" aria-label="Histórico do argumento" title="Histórico" onClick={() => setVerVersoes(true)}><History aria-hidden size={14} /></button>
              <select aria-label="Reutilizar em outro projeto" value="" onChange={async (e) => {
                if (!e.target.value) return;
                try { await api.post(`/api/argumentos/${atual.id}/reutilizar`, { projeto_id: e.target.value }); avisar("Cópia criada no outro projeto."); } catch (err) { avisarErro(err); }
              }}>
                <option value="">Reutilizar em…</option>
                {projetos.filter((p) => p.id !== projeto.id).map((p) => <option key={p.id} value={p.id}>{p.nome_curto ?? p.titulo}</option>)}
              </select>
              <button className="botao-icone" aria-label="Excluir argumento" onClick={async () => {
                if (!(await confirmar({ titulo: "Excluir argumento", mensagem: "O argumento, suas evidências vinculadas e notas serão excluídos. Os documentos não são alterados.", rotuloConfirmar: "Excluir", perigo: true }))) return;
                try { await api.del(`/api/argumentos/${atual.id}`); setAtual(null); void carregar(); } catch (err) { avisarErro(err); }
              }}><Trash2 aria-hidden size={14} /></button>
            </div>
            <div className="aviso informacao">{atual.aviso_contagem}</div>
            {RELACOES.map((rel) => (
              <div key={rel} className="grupo-evidencias">
                <h3>{REL_PLURAL[rel]} ({atual.contagens[rel] ?? 0})</h3>
                {(atual.evidencias[rel] ?? []).map((ev) => <ItemEvidencia key={ev.id} ev={ev} aoMudar={atualizar} aoRecarregar={() => api.get<Argumento>(`/api/argumentos/${atual.id}`).then(setAtual).catch(avisarErro)} />)}
              </div>
            ))}
            <details className="secao-compacta">
              <summary>Vincular evidência</summary>
              <div className="grade-form">
                <div className="linha-campos">
                  <label className="campo"><span>Relação com o argumento</span>
                    <select value={relacao} onChange={(e) => setRelacao(e.target.value)}>
                      {RELACOES.map((v) => <option key={v} value={v}>{REL_SINGULAR[v]}</option>)}
                    </select>
                  </label>
                  <label className="campo"><span>Justificativa do pesquisador (opcional)</span>
                    <input value={justificativa} onChange={(e) => setJustificativa(e.target.value)} /></label>
                </div>
                <SeletorFonte rotulo="Vincular" aoEnviar={async (fonte) => {
                  try { atualizar(await api.post<Argumento>(`/api/argumentos/${atual.id}/evidencias`, { relacao, fonte, nota: justificativa || null })); setJustificativa(""); } catch (e) { avisarErro(e); }
                }} />
              </div>
            </details>
            <h3>Notas do pesquisador</h3>
            <p className="subtitulo">Interpretações, hipóteses e lacunas ficam separadas das evidências.</p>
            <ul className="lista-compacta">
              {atual.notas.map((n) => <ItemNota key={n.id} n={n} aoMudar={atualizar} />)}
            </ul>
            <div className="linha-campos">
              <label className="campo estreito"><span>Tipo</span>
                <select value={tipoNota} onChange={(e) => setTipoNota(e.target.value)}>{Object.entries(ROTULOS_NOTA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>
              </label>
              <label className="campo"><span>Nota</span><input value={nota} onChange={(e) => setNota(e.target.value)} /></label>
            </div>
            <div className="acoes">
              <button className="botao" disabled={!nota.trim()} onClick={async () => {
                try { atualizar(await api.post<Argumento>(`/api/argumentos/${atual.id}/notas`, { tipo: tipoNota, texto: nota.trim() })); setNota(""); } catch (e) { avisarErro(e); }
              }}>Adicionar nota</button>
            </div>
            {verVersoes && (
              <ModalVersoes titulo="Histórico do argumento" url={`/api/argumentos/${atual.id}/versoes`} atual={atual.versao} aoFechar={() => setVerVersoes(false)}
                render={(dados) => {
                  const evs = (dados.evidencias as Record<string, Evidencia[]> | undefined) ?? {};
                  const notas = (dados.notas as Argumento["notas"] | undefined) ?? [];
                  return (
                    <>
                      <p><strong>{String(dados.enunciado ?? "")}</strong></p>
                      <ul className="lista-compacta">
                        {RELACOES.flatMap((rel) => (evs[rel] ?? []).map((ev) => (
                          <li key={ev.id}><span className="rotulo-natureza">{REL_SINGULAR[rel]}</span> {ev.fonte?.trecho ? `“${ev.fonte.trecho.slice(0, 160)}”` : "(sem trecho)"}{ev.nota ? ` · ${ev.nota}` : ""}</li>
                        )))}
                        {notas.map((n) => <li key={n.id} className="texto-pesquisador"><span className="rotulo-natureza">{ROTULOS_NOTA[n.tipo] ?? n.tipo}</span> {n.texto}</li>)}
                      </ul>
                    </>
                  );
                }} />
            )}
          </>
        )}
      </section>
    </div>
  );
}

function ItemEvidencia({ ev, aoMudar, aoRecarregar }: { ev: Evidencia; aoMudar: (a: Argumento) => void; aoRecarregar: () => void }) {
  const { avisarErro } = useEpisteme();
  const [editando, setEditando] = useState(false);
  const [relacao, setRelacao] = useState(ev.relacao);
  const [nota, setNota] = useState(ev.nota ?? "");
  return (
    <div className="fonte-celula">
      {ev.fonte?.trecho && <blockquote className="citacao-previa texto-documental">{ev.fonte.trecho}</blockquote>}
      {!editando && ev.nota && <p className="texto-pesquisador"><span className="rotulo-natureza">Justificativa do pesquisador</span><br />{ev.nota}</p>}
      {editando ? (
        <div className="grade-form">
          <div className="linha-campos">
            <label className="campo"><span>Relação com o argumento</span>
              <select value={relacao} onChange={(e) => setRelacao(e.target.value)}>{RELACOES.map((v) => <option key={v} value={v}>{REL_SINGULAR[v]}</option>)}</select>
            </label>
          </div>
          <label className="campo"><span>Justificativa do pesquisador{relacao !== ev.relacao ? " (recomendada ao reclassificar)" : ""}</span>
            <textarea rows={3} value={nota} onChange={(e) => setNota(e.target.value)} /></label>
          <div className="acoes">
            <button className="botao" onClick={() => { setEditando(false); setRelacao(ev.relacao); setNota(ev.nota ?? ""); }}>Cancelar</button>
            <button className="botao primario" onClick={async () => {
              try { aoMudar(await api.put<Argumento>(`/api/argumentos/evidencias/${ev.id}`, { relacao, nota })); setEditando(false); } catch (e) { avisarErro(e); }
            }}>Salvar</button>
          </div>
        </div>
      ) : (
        <>
          {ev.fonte && <FonteInfo f={ev.fonte} compacta integridade={ev.integridade} tipo="citacao_direta" aoMudar={aoRecarregar} />}
          <div className="grupo-botoes pequeno">
            <button className="botao discreto" onClick={() => setEditando(true)}><Pencil aria-hidden size={12} /> Reclassificar / justificar</button>
            <button className="botao discreto" onClick={async () => { try { aoMudar(await api.del<Argumento>(`/api/argumentos/evidencias/${ev.id}`)); } catch (e) { avisarErro(e); } }}>Desvincular</button>
          </div>
        </>
      )}
    </div>
  );
}

function ItemNota({ n, aoMudar }: { n: Argumento["notas"][number]; aoMudar: (a: Argumento) => void }) {
  const { avisarErro } = useEpisteme();
  const [editando, setEditando] = useState(false);
  const [tipo, setTipo] = useState(n.tipo);
  const [texto, setTexto] = useState(n.texto);
  if (!editando) {
    return (
      <li className="texto-pesquisador"><span className="chip">{ROTULOS_NOTA[n.tipo] ?? n.tipo}</span> {n.texto}{" "}
        <button className="botao discreto" onClick={() => setEditando(true)}>editar</button>
        <button className="botao discreto" onClick={async () => { try { aoMudar(await api.del<Argumento>(`/api/argumentos/notas/${n.id}`)); } catch (e) { avisarErro(e); } }}>remover</button>
      </li>
    );
  }
  return (
    <li>
      <div className="linha-campos">
        <label className="campo estreito"><span>Tipo</span>
          <select value={tipo} onChange={(e) => setTipo(e.target.value)}>{Object.entries(ROTULOS_NOTA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>
        </label>
        <label className="campo"><span>Nota</span><textarea rows={2} value={texto} onChange={(e) => setTexto(e.target.value)} /></label>
      </div>
      <div className="acoes">
        <button className="botao" onClick={() => setEditando(false)}>Cancelar</button>
        <button className="botao primario" disabled={!texto.trim()} onClick={async () => {
          try { aoMudar(await api.put<Argumento>(`/api/argumentos/notas/${n.id}`, { tipo, texto: texto.trim() })); setEditando(false); } catch (e) { avisarErro(e); }
        }}>Salvar</button>
      </div>
    </li>
  );
}
