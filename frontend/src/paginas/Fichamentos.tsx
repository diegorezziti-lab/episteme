// Fichamentos (FIC-001..006): lista com filtros e editor com campos da modalidade, itens tipados,
// fonte rastreável por item, versões, reutilização com origem e exportação DOCX/Markdown.
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Copy, History, NotebookPen, Plus, Trash2, X } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import {
  ROTULOS_ESTADO_REVISAO, ROTULOS_MODALIDADE, ROTULOS_TRECHO,
  type Fichamento, type ModeloFichamento, type ResumoFichamento, type TrechoFichamento,
} from "../tipos";
import { FonteInfo } from "../componentes/FonteInfo";
import { BotaoExportar } from "../componentes/Integridade";
import { Modal } from "../componentes/FormularioProjeto";
import { NovoFichamento } from "../componentes/NovoFichamento";
import { SeletorDocumento, SeletorFonte } from "../componentes/SeletorFonte";

export function Fichamentos({ id }: { id?: string }) {
  return id ? <EditorFichamento key={id} id={id} /> : <ListaFichamentos />;
}

function ListaFichamentos() {
  const { projetos, projetoAtivoId, avisarErro } = useEpisteme();
  const [escopo, setEscopo] = useState<string>(projetoAtivoId ?? "todos");
  const [modalidade, setModalidade] = useState("");
  const [estado, setEstado] = useState("");
  const [tema, setTema] = useState("");
  const [autor, setAutor] = useState("");
  const [q, setQ] = useState("");
  const [lista, setLista] = useState<ResumoFichamento[] | null>(null);
  const [criando, setCriando] = useState(false);

  const carregar = useCallback(() => {
    const p = new URLSearchParams();
    if (escopo === "central") p.set("central", "true");
    else if (escopo !== "todos") p.set("projeto_id", escopo);
    if (modalidade) p.set("modalidade", modalidade);
    if (estado) p.set("estado", estado);
    if (tema.trim()) p.set("tema", tema.trim());
    if (autor.trim()) p.set("autor", autor.trim());
    if (q.trim()) p.set("q", q.trim());
    api.get<ResumoFichamento[]>(`/api/fichamentos?${p}`).then(setLista).catch(avisarErro);
  }, [escopo, modalidade, estado, tema, autor, q, avisarErro]);
  useEffect(() => { const t = setTimeout(carregar, 250); return () => clearTimeout(t); }, [carregar]);

  const nomeProjeto = (pid: string | null) => pid ? (projetos.find((p) => p.id === pid)?.nome_curto ?? projetos.find((p) => p.id === pid)?.titulo ?? "projeto") : "Biblioteca central";

  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Fichamentos</h1>
          <div className="subtitulo">Registros de leitura ligados às fontes. Citações diretas são conferidas com o texto do documento; a conferência no original é do pesquisador.</div>
        </div>
        {escopo !== "todos" && escopo !== "central" && (
          <>
            <BotaoExportar url={`/api/projetos/${escopo}/fichamentos/exportar?formato=docx`} rotulo="Exportar projeto (DOCX)" />
            <BotaoExportar url={`/api/projetos/${escopo}/fichamentos/exportar?formato=md`} rotulo="Markdown" icone={false} />
          </>
        )}
        <button className="botao primario" onClick={() => setCriando(true)}><Plus aria-hidden size={14} /> Novo fichamento</button>
      </div>

      <div className="filtros">
        <select className="entrada" aria-label="Escopo" value={escopo} onChange={(e) => setEscopo(e.target.value)}>
          <option value="todos">Todos os fichamentos</option>
          <option value="central">Biblioteca central (sem projeto)</option>
          {projetos.map((p) => <option key={p.id} value={p.id}>Projeto: {p.nome_curto ?? p.titulo}</option>)}
        </select>
        <select className="entrada" aria-label="Modalidade" value={modalidade} onChange={(e) => setModalidade(e.target.value)}>
          <option value="">Todas as modalidades</option>
          {Object.entries(ROTULOS_MODALIDADE).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <select className="entrada" aria-label="Estado de revisão" value={estado} onChange={(e) => setEstado(e.target.value)}>
          <option value="">Todos os estados</option>
          {Object.entries(ROTULOS_ESTADO_REVISAO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <input aria-label="Tema" placeholder="Tema" value={tema} onChange={(e) => setTema(e.target.value)} style={{ flex: "0 1 160px" }} />
        <input aria-label="Autor" placeholder="Autor" value={autor} onChange={(e) => setAutor(e.target.value)} style={{ flex: "0 1 160px" }} />
        <input aria-label="Filtrar fichamentos por texto" placeholder="Filtrar fichamentos por texto" value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: 1, minWidth: 180 }} />
      </div>

      {lista === null ? <p className="subtitulo">Carregando…</p> : lista.length === 0 ? (
        <div className="estado-vazio">
          <NotebookPen aria-hidden />
          <p>Nenhum fichamento com estes filtros.</p>
          <p className="subtitulo">Crie um fichamento aqui ou selecione um trecho no visualizador e use “Fichar”.</p>
        </div>
      ) : (
        <table className="tabela">
          <thead><tr><th>Título</th><th>Modalidade</th><th>Documento</th><th>Itens</th><th>Estado</th><th>Escopo</th><th>Atualizado</th></tr></thead>
          <tbody>
            {lista.map((f) => (
              <tr key={f.id} onClick={() => irPara(`/fichamentos/${f.id}`)}>
                <td>
                  <a href={`#/fichamentos/${f.id}`}>{f.titulo}</a>
                  {f.temas.length > 0 && <div className="linha-chips">{f.temas.map((t) => <span key={t} className="chip">{t}</span>)}</div>}
                </td>
                <td>{ROTULOS_MODALIDADE[f.modalidade] ?? f.modalidade}</td>
                <td>{f.documento_titulo ?? "—"}</td>
                <td>{f.num_trechos}</td>
                <td><span className={`chip${f.estado_revisao === "revisado" ? " sucesso" : ""}`}>{ROTULOS_ESTADO_REVISAO[f.estado_revisao] ?? f.estado_revisao}</span></td>
                <td>{nomeProjeto(f.projeto_id)}{f.origem_fichamento_id && <span className="chip" title="Cópia reutilizada de outro fichamento">reutilizado</span>}</td>
                <td>{formatarData(f.atualizado_em)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {criando && <NovoFichamento aoFechar={() => setCriando(false)} />}
    </>
  );
}

function EditorFichamento({ id }: { id: string }) {
  const { projetos, avisar, avisarErro, confirmar } = useEpisteme();
  const [f, setF] = useState<Fichamento | null>(null);
  const [modelos, setModelos] = useState<ModeloFichamento[]>([]);
  const [campos, setCampos] = useState<Record<string, string>>({});
  const [titulo, setTitulo] = useState("");
  const [temas, setTemas] = useState("");
  const [alterado, setAlterado] = useState(false);
  const [novoTipo, setNovoTipo] = useState("citacao_direta");
  const [novoTexto, setNovoTexto] = useState("");
  const [tipoAutoral, setTipoAutoral] = useState("comentario_critico");
  const [versoes, setVersoes] = useState<VersaoFichamento[] | null>(null);
  const [reutilizando, setReutilizando] = useState(false);
  const [redacaoFonte, setRedacaoFonte] = useState("");
  const [novoTema, setNovoTema] = useState("");

  const aplicar = (n: Fichamento) => {
    setF(n); setCampos(n.campos ?? {}); setTitulo(n.titulo); setTemas(n.temas.join("; ")); setAlterado(false);
  };
  useEffect(() => {
    api.get<Fichamento>(`/api/fichamentos/${id}`).then(aplicar).catch(avisarErro);
    api.get<{ modelos: ModeloFichamento[] }>("/api/fichamentos/modelos").then((r) => setModelos(r.modelos)).catch(avisarErro);
  }, [id, avisarErro]);

  if (!f) return <p className="subtitulo">Carregando…</p>;
  const modelo = modelos.find((m) => m.id === f.modalidade) ?? modelos.find((m) => m.modalidade === f.modalidade);
  const definicoes = modelo?.campos ?? [];
  const extras = Object.keys(campos).filter((k) => !definicoes.some((d) => d.id === k));

  const salvar = async (extra: Record<string, unknown> = {}) => {
    try {
      aplicar(await api.put<Fichamento>(`/api/fichamentos/${f.id}`, {
        titulo, campos, temas: temas.split(/[;\n]/).map((t) => t.trim()).filter(Boolean), ...extra,
      }));
      avisar("Fichamento salvo (nova versão registrada).");
    } catch (e) { avisarErro(e); }
  };
  const mudarTrecho = async (t: TrechoFichamento, dados: Partial<{ tipo: string; texto: string; ordem: number }>) => {
    try { aplicar(await api.put<Fichamento>(`/api/fichamentos/trechos/${t.id}`, dados)); } catch (e) { avisarErro(e); }
  };
  const excluirTrecho = async (t: TrechoFichamento) => {
    if (!(await confirmar({ titulo: "Excluir item", mensagem: "O item e sua fonte saem deste fichamento. O documento original não é alterado.", rotuloConfirmar: "Excluir", perigo: true }))) return;
    try { aplicar(await api.del<Fichamento>(`/api/fichamentos/trechos/${t.id}`)); } catch (e) { avisarErro(e); }
  };
  const adicionarAutoral = async () => {
    if (!novoTexto.trim()) return;
    try { aplicar(await api.post<Fichamento>(`/api/fichamentos/${f.id}/trechos`, { tipo: tipoAutoral, texto: novoTexto.trim(), fonte: null })); setNovoTexto(""); }
    catch (e) { avisarErro(e); }
  };
  const excluir = async () => {
    if (!(await confirmar({ titulo: "Excluir fichamento", mensagem: "O fichamento e seus itens serão excluídos. Documentos, destaques e anotações não são alterados.", rotuloConfirmar: "Excluir", perigo: true }))) return;
    try { await api.del(`/api/fichamentos/${f.id}`); avisar("Fichamento excluído."); irPara("/fichamentos"); } catch (e) { avisarErro(e); }
  };

  return (
    <>
      <div className="cabecalho-pagina">
        <a className="botao discreto" href="#/fichamentos"><ArrowLeft aria-hidden size={14} /> Fichamentos</a>
        <div style={{ flex: 1 }}>
          <input aria-label="Título do fichamento" className="titulo-editavel" value={titulo} onChange={(e) => { setTitulo(e.target.value); setAlterado(true); }} />
          <div className="subtitulo">
            {ROTULOS_MODALIDADE[f.modalidade] ?? f.modalidade} · versão {f.versao} · {f.projeto_id ? `projeto ${projetos.find((p) => p.id === f.projeto_id)?.nome_curto ?? projetos.find((p) => p.id === f.projeto_id)?.titulo ?? ""}` : "biblioteca central"}
            {f.origem && <> · reutilizado de {f.origem.removido ? "fichamento excluído" : <a href={`#/fichamentos/${f.origem.id}`}>{f.origem.titulo}</a>}</>}
          </div>
        </div>
        <select className="entrada" style={{ width: "auto" }} aria-label="Estado de revisão" value={f.estado_revisao} onChange={(e) => void salvar({ estado_revisao: e.target.value })}>
          {Object.entries(ROTULOS_ESTADO_REVISAO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <BotaoExportar url={`/api/fichamentos/${f.id}/exportar?formato=docx`} rotulo="DOCX" />
        <BotaoExportar url={`/api/fichamentos/${f.id}/exportar?formato=md`} rotulo="Markdown" icone={false} />
        <button className="botao" onClick={() => setReutilizando(true)}><Copy aria-hidden size={14} /> Reutilizar</button>
        <button className="botao" onClick={() => api.get<{ versoes: VersaoFichamento[] }>(`/api/fichamentos/${f.id}/versoes`).then((r) => setVersoes(r.versoes)).catch(avisarErro)}>
          <History aria-hidden size={14} /> Versões
        </button>
        <button className="botao-icone" title="Excluir fichamento" aria-label="Excluir fichamento" onClick={() => void excluir()}><Trash2 aria-hidden size={15} /></button>
      </div>

      <div className="duas-colunas fichamento-editor">
        <section className="cartao">
          <h2>Documento e referência</h2>
          <SeletorDocumento valor={f.documento_id ?? ""} aoMudar={(v) => void salvar({ documento_id: v || null, motivo: "documento alterado" })} rotuloVazio="(fichamento sem documento)" />
          {f.referencia && (
            <div className={`aviso${f.referencia.completa ? "" : " atencao"}`} style={{ marginTop: 8 }}>
              <div className="referencia-abnt">{f.referencia.segmentos.map((s, i) => s.negrito ? <strong key={i}>{s.texto}</strong> : <span key={i}>{s.texto}</span>)}</div>
              {!f.referencia.completa && <div className="subtitulo">Referência incompleta; pendente: {f.referencia.pendencias.join("; ")}. A referência usa só metadados aprovados: revise-os no documento.</div>}
            </div>
          )}
          <h2 style={{ marginTop: 16 }}>Campos da modalidade</h2>
          <div className="grade-form">
            {definicoes.map((d) => (
              <CampoTexto key={d.id} id={d.id} rotulo={d.nome} valor={campos[d.id] ?? ""} aoMudar={(v) => { setCampos({ ...campos, [d.id]: v }); setAlterado(true); }} />
            ))}
            {extras.map((k) => (
              <CampoTexto key={k} id={k} rotulo={`${k} (campo de outra modalidade)`} valor={campos[k] ?? ""} aoMudar={(v) => { setCampos({ ...campos, [k]: v }); setAlterado(true); }} />
            ))}
            <label htmlFor="f-temas">Temas</label>
            <div className="linha-chips">
              {temas.split(/[;\n]/).map((t) => t.trim()).filter(Boolean).map((t) => (
                <span key={t} className="chip">{t} <button type="button" className="botao-icone" aria-label={`Remover tema ${t}`} onClick={() => {
                  setTemas(temas.split(/[;\n]/).map((x) => x.trim()).filter((x) => x && x !== t).join("; ")); setAlterado(true);
                }}><X aria-hidden size={11} /></button></span>
              ))}
            </div>
            <input id="f-temas" value={novoTema} placeholder="Novo tema e Enter (ou vários separados por ;)" onChange={(e) => setNovoTema(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && novoTema.trim()) {
                  e.preventDefault();
                  const atuais = temas.split(/[;\n]/).map((x) => x.trim()).filter(Boolean);
                  setTemas([...atuais, ...novoTema.split(";").map((x) => x.trim()).filter((x) => x && !atuais.includes(x))].join("; "));
                  setNovoTema(""); setAlterado(true);
                }
              }} />
          </div>
          <div className="acoes">
            <button className="botao primario" disabled={!alterado} onClick={() => void salvar()}>Salvar</button>
            {alterado && <span className="subtitulo">Alterações não salvas.</span>}
          </div>
        </section>

        <section className="cartao">
          <h2>Itens do fichamento ({f.trechos.length})</h2>
          <p className="subtitulo">Citação direta é texto do documento; os demais tipos são redação do pesquisador. A conferência automática não substitui a leitura no original.</p>
          <ol className="lista-trechos">
            {f.trechos.map((t, i) => (
              <ItemTrecho key={t.id} t={t} indice={i} primeiro={i === 0} ultimo={i === f.trechos.length - 1}
                aoMudar={(d) => void mudarTrecho(t, d)} aoExcluir={() => void excluirTrecho(t)}
                aoAtualizarFonte={() => api.get<Fichamento>(`/api/fichamentos/${f.id}`).then(aplicar).catch(avisarErro)} />
            ))}
          </ol>
          <details className="secao-compacta">
            <summary>Adicionar trecho com fonte</summary>
            <label className="campo">Tipo do item
              <select value={novoTipo} onChange={(e) => setNovoTipo(e.target.value)}>
                {Object.entries(ROTULOS_TRECHO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
              </select>
            </label>
            {novoTipo !== "citacao_direta" && (
              <label className="campo">Sua redação ({ROTULOS_TRECHO[novoTipo]?.toLowerCase()})
                <textarea className="texto-pesquisador" rows={4} value={redacaoFonte} onChange={(e) => setRedacaoFonte(e.target.value)} />
              </label>
            )}
            <SeletorFonte documentoInicial={f.documento_id} exigirTrecho={novoTipo === "citacao_direta"} rotulo="Adicionar"
              aoEnviar={async (fonte) => {
                if (novoTipo !== "citacao_direta" && !redacaoFonte.trim()) { avisarErro(new Error("Escreva a sua redação antes de adicionar.")); return; }
                try {
                  aplicar(await api.post<Fichamento>(`/api/fichamentos/${f.id}/trechos`, {
                    tipo: novoTipo, texto: novoTipo === "citacao_direta" ? "" : redacaoFonte.trim(), fonte,
                  }));
                  setRedacaoFonte("");
                } catch (e) { avisarErro(e); }
              }} />
          </details>
          <details className="secao-compacta">
            <summary>Adicionar texto do pesquisador (sem fonte)</summary>
            <label className="campo">Tipo do texto
              <select aria-label="Tipo do texto" value={tipoAutoral} onChange={(e) => setTipoAutoral(e.target.value)}>
                {Object.entries(ROTULOS_TRECHO).filter(([v]) => v !== "citacao_direta").map(([v, r]) => <option key={v} value={v}>{r}</option>)}
              </select>
            </label>
            <textarea className="texto-pesquisador" rows={4} value={novoTexto} onChange={(e) => setNovoTexto(e.target.value)} aria-label="Texto do pesquisador" />
            <div className="grupo-botoes"><button className="botao" disabled={!novoTexto.trim()} onClick={() => void adicionarAutoral()}>Adicionar</button></div>
          </details>
        </section>
      </div>

      {versoes && (
        <Modal titulo="Versões do fichamento" aoFechar={() => setVersoes(null)} largo>
          <p className="subtitulo">Cada gravação guarda o estado anterior, que pode ser consultado aqui. Versão atual: {f.versao}.</p>
          {versoes.length === 0 && <p>Nenhuma versão anterior.</p>}
          {versoes.map((v) => (
            <details key={v.versao} className="secao-compacta">
              <summary>Versão {v.versao} · {formatarData(v.criado_em)}{v.motivo ? ` · ${v.motivo}` : ""}</summary>
              <p><strong>{v.dados.titulo}</strong> · {ROTULOS_ESTADO_REVISAO[v.dados.estado_revisao] ?? v.dados.estado_revisao}{v.dados.temas?.length ? ` · temas: ${v.dados.temas.join(", ")}` : ""}</p>
              {Object.entries(v.dados.campos ?? {}).map(([k, val]) => <p key={k} className="texto-pesquisador"><span className="rotulo-natureza">{k}</span><br />{val}</p>)}
              <ol className="lista-compacta">
                {(v.dados.trechos ?? []).map((t, i) => (
                  <li key={i} className={t.tipo === "citacao_direta" ? "texto-documental" : "texto-pesquisador"}>
                    <span className="rotulo-natureza">{ROTULOS_TRECHO[t.tipo] ?? t.tipo}</span><br />{t.tipo === "citacao_direta" ? t.fonte?.trecho ?? t.texto : t.texto}
                  </li>
                ))}
              </ol>
            </details>
          ))}
        </Modal>
      )}
      {reutilizando && (
        <Modal titulo="Reutilizar em outro projeto" aoFechar={() => setReutilizando(false)}>
          <p className="subtitulo">Cria uma cópia independente com a origem registrada. Editar a cópia não altera este fichamento.</p>
          <ul className="lista-selecao">
            {projetos.filter((p) => p.id !== f.projeto_id).map((p) => (
              <li key={p.id}><button className="botao discreto" onClick={async () => {
                try { const n = await api.post<Fichamento>(`/api/fichamentos/${f.id}/reutilizar`, { projeto_id: p.id }); setReutilizando(false); avisar("Cópia criada."); irPara(`/fichamentos/${n.id}`); }
                catch (e) { avisarErro(e); }
              }}>{p.nome_curto ?? p.titulo}</button></li>
            ))}
          </ul>
        </Modal>
      )}
    </>
  );
}

interface VersaoFichamento {
  versao: number; motivo: string | null; criado_em: string;
  dados: { titulo: string; estado_revisao: string; temas?: string[]; campos?: Record<string, string>;
    trechos?: { tipo: string; texto: string; fonte: { trecho: string } | null }[] };
}

function CampoTexto({ id, rotulo, valor, aoMudar }: { id: string; rotulo: string; valor: string; aoMudar: (v: string) => void }) {
  return (
    <>
      <label htmlFor={`campo-${id}`}>{rotulo}</label>
      <textarea id={`campo-${id}`} rows={valor.length > 160 ? 4 : 2} value={valor} onChange={(e) => aoMudar(e.target.value)} />
    </>
  );
}

function ItemTrecho({ t, indice, primeiro, ultimo, aoMudar, aoExcluir, aoAtualizarFonte }: {
  t: TrechoFichamento; indice: number; primeiro: boolean; ultimo: boolean;
  aoMudar: (d: Partial<{ tipo: string; texto: string; ordem: number }>) => void; aoExcluir: () => void; aoAtualizarFonte: () => void;
}) {
  const [editando, setEditando] = useState(false);
  const textoAtual = t.tipo === "citacao_direta" ? (t.fonte?.trecho ?? t.texto) : t.texto;
  const [texto, setTexto] = useState(textoAtual);
  return (
    <li className={`item-trecho${t.autoral ? " autoral" : " citacao"}`}>
      <div className="rotulo-natureza">{t.autoral ? "Produção do pesquisador" : "Texto do documento (citação direta)"}</div>
      <div className="grupo-botoes pequeno">
        <select aria-label="Tipo do item" value={t.tipo} onChange={(e) => aoMudar({ tipo: e.target.value })} style={{ flex: "0 1 280px" }}>
          {Object.entries(ROTULOS_TRECHO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <span style={{ flex: 1 }} />
        <button className="botao discreto" disabled={primeiro} onClick={() => aoMudar({ ordem: indice - 1 })} aria-label="Mover para cima">↑</button>
        <button className="botao discreto" disabled={ultimo} onClick={() => aoMudar({ ordem: indice + 1 })} aria-label="Mover para baixo">↓</button>
        <button className="botao discreto" onClick={() => { setTexto(textoAtual); setEditando(!editando); }}>{editando ? "Cancelar" : "Editar"}</button>
        <button className="botao-icone" aria-label="Excluir item" title="Excluir item" onClick={aoExcluir}><Trash2 aria-hidden size={14} /></button>
      </div>
      {editando ? (
        <form onSubmit={(e) => { e.preventDefault(); setEditando(false); aoMudar({ texto }); }}>
          <textarea rows={4} value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Texto do item" autoFocus />
          {t.tipo === "citacao_direta" && <p className="subtitulo">Alterar o texto de uma citação direta refaz a conferência automática e desfaz a conferência humana.</p>}
          <button className="botao primario" type="submit">Salvar item</button>
        </form>
      ) : t.tipo === "citacao_direta" ? (
        <blockquote className="citacao-previa">{textoAtual}</blockquote>
      ) : (
        <p className="texto-autoral texto-pesquisador">{t.texto}</p>
      )}
      {t.fonte && t.tipo !== "citacao_direta" && t.fonte.trecho && (
        <details className="secao-compacta"><summary>Trecho do documento que apoia este item</summary><blockquote className="citacao-previa">{t.fonte.trecho}</blockquote></details>
      )}
      {t.fonte && <FonteInfo f={t.fonte} integridade={t.integridade} tipo={t.tipo === "citacao_direta" ? "citacao_direta" : "indireta"} aoMudar={() => aoAtualizarFonte()} />}
      {t.chamada && (
        <div className="subtitulo">Chamada: {t.chamada.texto}{t.chamada.pendencias.length > 0 && <> · <span className="texto-atencao">pendente: {t.chamada.pendencias.join("; ")}</span></>}</div>
      )}
    </li>
  );
}
