// Evidências do projeto ativo (EVI-001..007): matrizes com rastreabilidade por célula, banco de
// conceitos e banco de argumentos. Nada é consolidado ou pontuado automaticamente.
import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, ArrowLeft, Copy, FileDown, History, Plus, Trash2 } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import {
  ROTULOS_ESTADO_REVISAO, ROTULOS_NATUREZA,
  type Argumento, type CelulaMatriz, type ColunaMatriz, type Conceito, type Matriz, type Projeto, type ResumoFichamento,
} from "../tipos";
import { FonteInfo } from "../componentes/FonteInfo";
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
              const n = await api.post<Matriz>(`/api/projetos/${projeto.id}/matrizes`, { titulo: titulo.trim(), modelo });
              avisar("Matriz criada."); irPara(`/evidencias/matrizes/${n.id}`);
            } catch (err) { avisarErro(err); }
          }}>
            <label htmlFor="nm-titulo">Título</label>
            <input id="nm-titulo" required value={titulo} onChange={(e) => setTitulo(e.target.value)} />
            <label htmlFor="nm-modelo">Modelo</label>
            <select id="nm-modelo" className="entrada" value={modelo} onChange={(e) => setModelo(e.target.value)}>
              {modelos.map((x) => <option key={x.id} value={x.id}>{x.nome}{x.sistema ? "" : " (próprio)"}</option>)}
            </select>
            {m && <p className="subtitulo">Colunas: {m.colunas.map((c) => c.nome).join(", ")}. Colunas podem ser alteradas depois.</p>}
            <div className="acoes"><button className="botao primario" type="submit">Criar</button></div>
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
  const [versoes, setVersoes] = useState<{ versao: number; motivo: string | null; criado_em: string }[] | null>(null);
  const carregar = useCallback(() => api.get<Matriz>(`/api/matrizes/${id}`).then(setM).catch(avisarErro), [id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  if (!m) return <p className="subtitulo">Carregando…</p>;

  const salvarCelula = async (lid: string, col: ColunaMatriz, dados: { valor?: unknown; natureza?: string; observacao?: string }, atual?: CelulaMatriz) => {
    try {
      setM(await api.put<Matriz>(`/api/matrizes/linhas/${lid}/celulas/${col.id}`, { valor: dados.valor !== undefined ? dados.valor : atual?.valor ?? null,
        natureza: dados.natureza, observacao: dados.observacao }));
    } catch (e) { avisarErro(e); }
  };
  const excluirLinha = async (lid: string) => {
    if (!(await confirmar({ titulo: "Excluir linha", mensagem: "A linha, suas células e vínculos de fonte serão excluídos. Documentos e fichamentos não são alterados.", rotuloConfirmar: "Excluir", perigo: true }))) return;
    try { setM(await api.del<Matriz>(`/api/matrizes/linhas/${lid}`)); } catch (e) { avisarErro(e); }
  };
  const sel = celulaAberta && m.linhas.find((l) => l.id === celulaAberta.linha);
  const colSel = celulaAberta && m.colunas.find((c) => c.id === celulaAberta.coluna);

  return (
    <>
      <div className="grupo-botoes" style={{ marginBottom: 4 }}>
        <a className="botao discreto" href="#/evidencias/matrizes"><ArrowLeft aria-hidden size={14} /> Matrizes</a>
        <h2 style={{ margin: 0 }}>{m.titulo}</h2><span className="subtitulo">versão {m.versao} · {m.linhas.length} linha(s)</span>
      </div>
      <div className="grupo-botoes" style={{ marginBottom: 8 }}>
        <button className="botao primario" onClick={() => setAddLinha(true)}><Plus aria-hidden size={14} /> Linha</button>
        <button className="botao" onClick={() => setEditandoColunas(true)}>Colunas</button>
        <a className="botao" href={`/api/matrizes/${m.id}/exportar?formato=xlsx`}><FileDown aria-hidden size={14} /> XLSX</a>
        <a className="botao" href={`/api/matrizes/${m.id}/exportar?formato=md`}>Markdown</a>
        <button className="botao" onClick={() => setReutilizando(true)}><Copy aria-hidden size={14} /> Reutilizar</button>
        <button className="botao" onClick={() => api.get<{ versoes: { versao: number; motivo: string | null; criado_em: string }[] }>(`/api/matrizes/${m.id}/versoes`).then((r) => setVersoes(r.versoes)).catch(avisarErro)}><History aria-hidden size={14} /> Versões</button>
        <button className="botao-icone" aria-label="Excluir matriz" title="Excluir matriz" onClick={async () => {
          if (!(await confirmar({ titulo: "Excluir matriz", mensagem: "A matriz e suas células serão excluídas. Documentos e fichamentos não são alterados.", rotuloConfirmar: "Excluir", perigo: true }))) return;
          try { await api.del(`/api/matrizes/${m.id}`); avisar("Matriz excluída."); irPara("/evidencias/matrizes"); } catch (e) { avisarErro(e); }
        }}><Trash2 aria-hidden size={15} /></button>
      </div>
      <p className="subtitulo"><AlertTriangle aria-hidden size={12} /> Células marcadas “sem fonte” têm conteúdo sem suporte documental registrado. Clique numa célula para editar, classificar e vincular fontes.</p>
      <div className="grade-matriz-rolagem">
        <table className="grade-matriz">
          <thead><tr><th className="col-acoes" />{m.colunas.map((c) => <th key={c.id} title={`Tipo: ${c.tipo}`}>{c.nome}</th>)}</tr></thead>
          <tbody>
            {m.linhas.map((l) => (
              <tr key={l.id}>
                <td className="col-acoes">
                  <button className="botao-icone" aria-label="Excluir linha" title="Excluir linha" onClick={() => void excluirLinha(l.id)}><Trash2 aria-hidden size={13} /></button>
                  {l.fichamento_id && <a href={`#/fichamentos/${l.fichamento_id}`} title="Linha criada a partir de um fichamento">fich.</a>}
                </td>
                {m.colunas.map((c) => {
                  const cel = l.celulas[c.id];
                  const aberta = celulaAberta?.linha === l.id && celulaAberta.coluna === c.id;
                  return (
                    <td key={c.id} className={`celula${aberta ? " aberta" : ""}${cel?.sem_suporte_documental ? " sem-suporte" : ""}`}
                      onClick={() => setCelulaAberta({ linha: l.id, coluna: c.id })} tabIndex={0}
                      onKeyDown={(e) => { if (e.key === "Enter") setCelulaAberta({ linha: l.id, coluna: c.id }); }}>
                      <div className="valor-celula">{cel ? (cel.exibicao ?? (c.tipo === "estado_revisao" ? ROTULOS_ESTADO_REVISAO[String(cel.valor)] : cel.valor) ?? "") : ""}</div>
                      {cel && (cel.fontes.length > 0 || cel.sem_suporte_documental || cel.natureza === "autoral") && (
                        <div className="marcas-celula">
                          {cel.fontes.length > 0 && <span className="chip">{cel.fontes.length} fonte{cel.fontes.length > 1 ? "s" : ""}</span>}
                          {cel.natureza === "autoral" && <span className="chip">autoral</span>}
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
          aoMudarMatriz={setM} aoFechar={() => setCelulaAberta(null)} />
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
              <li key={p.id}><button className="botao discreto" onClick={async () => {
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

function EditorCelula({ linhaId, coluna, celula, documentoLinha, aoSalvar, aoMudarMatriz, aoFechar }: {
  linhaId: string; coluna: ColunaMatriz; celula?: CelulaMatriz; documentoLinha: string | null;
  aoSalvar: (d: { valor?: unknown; natureza?: string; observacao?: string }) => void; aoMudarMatriz: (m: Matriz) => void; aoFechar: () => void;
}) {
  const { avisarErro } = useEpisteme();
  const [valor, setValor] = useState(celula?.valor == null ? "" : String(celula.valor));
  const [obs, setObs] = useState(celula?.observacao ?? "");
  const [versoes, setVersoes] = useState<{ versao: number; dados: { valor: unknown }; criado_em: string }[] | null>(null);
  const campoValor = () => {
    switch (coluna.tipo) {
      case "selecao":
        return <select className="entrada" value={valor} onChange={(e) => setValor(e.target.value)}><option value="">(vazio)</option>{(coluna.opcoes ?? []).map((o) => <option key={o}>{o}</option>)}</select>;
      case "estado_revisao":
        return <select className="entrada" value={valor} onChange={(e) => setValor(e.target.value)}><option value="">(vazio)</option>{Object.entries(ROTULOS_ESTADO_REVISAO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>;
      case "documento":
        return <SeletorDocumento valor={valor} aoMudar={setValor} />;
      case "numero":
        return <input inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} />;
      case "data":
        return <input value={valor} onChange={(e) => setValor(e.target.value)} placeholder="ex.: 2024 ou 2024-03-15" />;
      default:
        return <textarea rows={4} value={valor} onChange={(e) => setValor(e.target.value)} />;
    }
  };
  return (
    <aside className="cartao editor-celula" aria-label={`Célula ${coluna.nome}`}>
      <div className="grupo-botoes"><strong style={{ flex: 1 }}>{coluna.nome}</strong><button className="botao discreto" onClick={aoFechar}>Fechar</button></div>
      <div className="grade-form">
        <label>Valor</label>{campoValor()}
        <label>Natureza do conteúdo</label>
        <div className="grupo-radio">
          {Object.entries(ROTULOS_NATUREZA).map(([v, r]) => (
            <label key={v}><input type="radio" name="natureza" checked={(celula?.natureza ?? "nao_informada") === v}
              onChange={() => aoSalvar({ valor: valor === "" ? null : valor, natureza: v })} /> {r}</label>
          ))}
        </div>
        <label>Observação</label>
        <textarea rows={2} value={obs} onChange={(e) => setObs(e.target.value)} />
      </div>
      <div className="acoes">
        <button className="botao primario" onClick={() => aoSalvar({ valor: valor === "" ? null : valor, observacao: obs })}>Salvar célula</button>
        {celula && <button className="botao discreto" onClick={() => api.get<{ versoes: { versao: number; dados: { valor: unknown }; criado_em: string }[] }>(`/api/matrizes/celulas/${celula.id}/versoes`).then((r) => setVersoes(r.versoes)).catch(avisarErro)}>Versões da célula</button>}
      </div>
      {versoes && <ul className="lista-compacta">{versoes.length === 0 ? <li>Nenhuma versão anterior.</li> : versoes.map((v) => <li key={v.versao}>v{v.versao} · {formatarData(v.criado_em)} · {String(v.dados?.valor ?? "(vazio)")}</li>)}</ul>}
      {celula?.sem_suporte_documental && <div className="aviso atencao">Conteúdo sem fonte documental registrada. Vincule uma fonte ou classifique como autoral.</div>}
      <h3>Fontes ({celula?.fontes.length ?? 0})</h3>
      {(celula?.fontes ?? []).map((f) => (
        <div key={f.id} className="fonte-celula">
          {f.trecho && <blockquote className="citacao-previa">{f.trecho}</blockquote>}
          {f.nota && <p className="subtitulo">{f.nota}</p>}
          <FonteInfo f={f} compacta />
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

function AdicionarLinha({ matriz, projeto, aoFechar, aoAdicionar }: { matriz: Matriz; projeto: Projeto; aoFechar: () => void; aoAdicionar: (m: Matriz) => void }) {
  const { avisarErro } = useEpisteme();
  const [doc, setDoc] = useState("");
  const [fichs, setFichs] = useState<ResumoFichamento[]>([]);
  useEffect(() => {
    Promise.all([api.get<ResumoFichamento[]>(`/api/fichamentos?projeto_id=${projeto.id}`), api.get<ResumoFichamento[]>("/api/fichamentos?central=true")])
      .then(([a, b]) => setFichs([...a, ...b])).catch(avisarErro);
  }, [projeto.id, avisarErro]);
  return (
    <Modal titulo="Adicionar linha" aoFechar={aoFechar}>
      <h3>A partir de um documento</h3>
      <div className="grupo-botoes">
        <SeletorDocumento valor={doc} aoMudar={setDoc} rotuloVazio="(linha vazia)" />
        <button className="botao primario" onClick={async () => { try { aoAdicionar(await api.post<Matriz>(`/api/matrizes/${matriz.id}/linhas`, { documento_id: doc || null })); } catch (e) { avisarErro(e); } }}>Adicionar</button>
      </div>
      <h3>A partir de um fichamento</h3>
      <p className="subtitulo">Os campos do fichamento preenchem as colunas correspondentes, com as fontes copiadas. Nada é redigitado.</p>
      <ul className="lista-selecao">
        {fichs.length === 0 && <li className="subtitulo">Nenhum fichamento deste projeto ou da biblioteca central.</li>}
        {fichs.map((f) => (
          <li key={f.id}><button className="botao discreto" onClick={async () => {
            try { aoAdicionar(await api.post<Matriz>(`/api/matrizes/${matriz.id}/de-fichamento`, { fichamento_id: f.id })); } catch (e) { avisarErro(e); }
          }}>{f.titulo}{f.projeto_id ? "" : " (biblioteca central)"}</button></li>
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
const ROTULOS_NAT_DEF: Record<string, string> = { citacao_direta: "Citação direta", parafrase: "Paráfrase", autoral: "Formulação do pesquisador" };
const ROTULOS_REL: Record<string, string> = { convergencia: "Convergência", divergencia: "Divergência", complementaridade: "Complementaridade" };

function BancoConceitos({ projeto }: { projeto: Projeto }) {
  const { avisarErro, confirmar, projetos, avisar } = useEpisteme();
  const [lista, setLista] = useState<{ id: string; nome: string; num_definicoes: number; origem_conceito_id: string | null }[] | null>(null);
  const [atual, setAtual] = useState<Conceito | null>(null);
  const [nome, setNome] = useState("");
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
        <div className="grupo-botoes pequeno" style={{ marginTop: 8 }}>
          <a className="botao discreto" href={`/api/projetos/${projeto.id}/conceitos/exportar?formato=docx`}><FileDown aria-hidden size={13} /> DOCX</a>
          <a className="botao discreto" href={`/api/projetos/${projeto.id}/conceitos/exportar?formato=md`}>Markdown</a>
        </div>
        <ul className="lista-selecao">
          {lista?.map((c) => (
            <li key={c.id}><button className={`botao discreto${atual?.id === c.id ? " ativo" : ""}`} onClick={() => void abrir(c.id)}>{c.nome} <span className="contagem">{c.num_definicoes}</span></button></li>
          ))}
          {lista?.length === 0 && <li className="subtitulo">Nenhum conceito.</li>}
        </ul>
      </section>
      <section className="cartao">
        {!atual ? <p className="subtitulo">Escolha um conceito. Definições de autores diferentes ficam lado a lado; o sistema não as consolida.</p> : (
          <>
            <div className="grupo-botoes">
              <h2 style={{ flex: 1 }}>{atual.nome} <span className="subtitulo">versão {atual.versao}</span></h2>
              <select className="entrada" aria-label="Reutilizar em outro projeto" value="" onChange={async (e) => {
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
                    {(d.autor || d.ano) && <span className="chip">{[d.autor, d.ano].filter(Boolean).join(", ")}</span>}
                    {d.referencial && <span className="chip">{d.referencial}</span>}
                    <span style={{ flex: 1 }} />
                    <button className="botao-icone" aria-label="Excluir definição" onClick={async () => { try { atualizar(await api.del<Conceito>(`/api/definicoes/${d.id}`)); } catch (e) { avisarErro(e); } }}><Trash2 aria-hidden size={13} /></button>
                  </div>
                  {d.natureza === "citacao_direta" ? <blockquote className="citacao-previa">{d.fonte?.trecho ?? d.texto}</blockquote> : <p className="texto-autoral">{d.texto}</p>}
                  {d.observacoes && <p className="subtitulo">{d.observacoes}</p>}
                  {d.fonte ? <FonteInfo f={d.fonte} aoMudar={() => void abrir(atual.id)} /> : d.natureza !== "autoral" && <span className="chip atencao">sem fonte documental</span>}
                </li>
              ))}
            </ol>
            <NovaDefinicao conceito={atual} aoCriar={atualizar} />
            <h3>Relações entre definições</h3>
            <ul className="lista-compacta">
              {atual.relacoes.map((r) => {
                const rot = (did: string) => { const d = atual.definicoes.find((x) => x.id === did); return d ? [d.autor, d.ano].filter(Boolean).join(", ") || d.texto.slice(0, 40) : "?"; };
                return <li key={r.id}>{rot(r.origem_id)} ↔ {rot(r.destino_id)}: {ROTULOS_REL[r.tipo]}{r.nota ? ` · ${r.nota}` : ""}{" "}
                  <button className="botao discreto" onClick={async () => { try { atualizar(await api.del<Conceito>(`/api/relacoes-definicao/${r.id}`)); } catch (e) { avisarErro(e); } }}>remover</button></li>;
              })}
            </ul>
            {atual.definicoes.length >= 2 && <NovaRelacao conceito={atual} aoCriar={atualizar} />}
          </>
        )}
      </section>
    </div>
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
      <div className="grupo-botoes">
        <select className="entrada" value={natureza} onChange={(e) => setNatureza(e.target.value)} aria-label="Natureza da definição">
          {Object.entries(ROTULOS_NAT_DEF).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <input placeholder="Autor (como citado)" value={autor} onChange={(e) => setAutor(e.target.value)} style={{ width: 160 }} />
        <input placeholder="Ano" value={ano} onChange={(e) => setAno(e.target.value)} style={{ width: 70 }} />
        <input placeholder="Referencial teórico" value={referencial} onChange={(e) => setReferencial(e.target.value)} style={{ width: 170 }} />
      </div>
      {natureza !== "citacao_direta" && <textarea rows={3} placeholder="Texto da definição" value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Texto da definição" />}
      {natureza === "autoral"
        ? <button className="botao" disabled={!texto.trim()} onClick={() => void enviar(null)}>Adicionar</button>
        : <SeletorFonte exigirTrecho={natureza === "citacao_direta"} rotulo="Adicionar com fonte" aoEnviar={(f) => enviar({ ...f })} />}
    </details>
  );
}

function NovaRelacao({ conceito, aoCriar }: { conceito: Conceito; aoCriar: (c: Conceito) => void }) {
  const { avisarErro } = useEpisteme();
  const [a, setA] = useState(conceito.definicoes[0]?.id ?? "");
  const [b, setB] = useState(conceito.definicoes[1]?.id ?? "");
  const [tipo, setTipo] = useState("convergencia");
  const [nota, setNota] = useState("");
  const rot = (d: Conceito["definicoes"][number]) => [d.autor, d.ano].filter(Boolean).join(", ") || d.texto.slice(0, 50) || "definição";
  return (
    <div className="grupo-botoes pequeno">
      <select className="entrada" value={a} onChange={(e) => setA(e.target.value)} aria-label="Primeira definição">{conceito.definicoes.map((d) => <option key={d.id} value={d.id}>{rot(d)}</option>)}</select>
      <select className="entrada" value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo de relação">{Object.entries(ROTULOS_REL).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>
      <select className="entrada" value={b} onChange={(e) => setB(e.target.value)} aria-label="Segunda definição">{conceito.definicoes.map((d) => <option key={d.id} value={d.id}>{rot(d)}</option>)}</select>
      <input placeholder="Nota do pesquisador" value={nota} onChange={(e) => setNota(e.target.value)} />
      <button className="botao" disabled={!a || !b || a === b} onClick={async () => {
        try { aoCriar(await api.post<Conceito>(`/api/conceitos/${conceito.id}/relacoes`, { origem_id: a, destino_id: b, tipo, nota: nota || null })); setNota(""); } catch (e) { avisarErro(e); }
      }}>Relacionar</button>
    </div>
  );
}

// ---------------- argumentos ----------------
const ROTULOS_RELACAO: Record<string, string> = { favoravel: "Favoráveis", contraria: "Contrárias", contextual: "Contextuais", limitadora: "Limitadoras" };
const ROTULOS_NOTA: Record<string, string> = { observacao: "Observação", interpretacao: "Interpretação", hipotese: "Hipótese", lacuna: "Lacuna" };

function BancoArgumentos({ projeto }: { projeto: Projeto }) {
  const { avisarErro, confirmar, projetos, avisar } = useEpisteme();
  const [lista, setLista] = useState<{ id: string; enunciado: string; contagens: Record<string, number> }[] | null>(null);
  const [atual, setAtual] = useState<Argumento | null>(null);
  const [enunciado, setEnunciado] = useState("");
  const [relacao, setRelacao] = useState("favoravel");
  const [tipoNota, setTipoNota] = useState("observacao");
  const [nota, setNota] = useState("");
  const carregar = useCallback(() => api.get<typeof lista>(`/api/projetos/${projeto.id}/argumentos`).then(setLista).catch(avisarErro), [projeto.id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  const atualizar = (a: Argumento) => { setAtual(a); void carregar(); };
  return (
    <div className="duas-colunas banco">
      <section className="cartao">
        <form onSubmit={async (e) => {
          e.preventDefault(); if (!enunciado.trim()) return;
          try { atualizar(await api.post<Argumento>(`/api/projetos/${projeto.id}/argumentos`, { enunciado: enunciado.trim() })); setEnunciado(""); } catch (err) { avisarErro(err); }
        }}>
          <textarea rows={2} placeholder="Enunciado do argumento" value={enunciado} onChange={(e) => setEnunciado(e.target.value)} aria-label="Enunciado do novo argumento" />
          <button className="botao primario" type="submit">Criar argumento</button>
        </form>
        <div className="grupo-botoes pequeno" style={{ marginTop: 8 }}>
          <a className="botao discreto" href={`/api/projetos/${projeto.id}/argumentos/exportar?formato=docx`}><FileDown aria-hidden size={13} /> DOCX</a>
          <a className="botao discreto" href={`/api/projetos/${projeto.id}/argumentos/exportar?formato=md`}>Markdown</a>
        </div>
        <ul className="lista-selecao">
          {lista?.map((a) => (
            <li key={a.id}><button className={`botao discreto${atual?.id === a.id ? " ativo" : ""}`} onClick={() => api.get<Argumento>(`/api/argumentos/${a.id}`).then(setAtual).catch(avisarErro)}>
              <span className="texto-truncado">{a.enunciado}</span>
              <span className="contagem" title="Favoráveis / contrárias / contextuais / limitadoras">{a.contagens.favoravel}/{a.contagens.contraria}/{a.contagens.contextual}/{a.contagens.limitadora}</span>
            </button></li>
          ))}
          {lista?.length === 0 && <li className="subtitulo">Nenhum argumento.</li>}
        </ul>
      </section>
      <section className="cartao">
        {!atual ? <p className="subtitulo">Escolha um argumento para ver as evidências agrupadas por relação.</p> : (
          <>
            <div className="grupo-botoes">
              <h2 style={{ flex: 1 }}>{atual.enunciado}</h2>
              <select className="entrada" aria-label="Reutilizar em outro projeto" value="" onChange={async (e) => {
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
            {Object.entries(ROTULOS_RELACAO).map(([rel, rot]) => (
              <div key={rel} className="grupo-evidencias">
                <h3>{rot} ({atual.contagens[rel] ?? 0})</h3>
                {(atual.evidencias[rel] ?? []).map((ev) => (
                  <div key={ev.id} className="fonte-celula">
                    {ev.fonte?.trecho && <blockquote className="citacao-previa">{ev.fonte.trecho}</blockquote>}
                    {ev.nota && <p className="subtitulo">{ev.nota}</p>}
                    {ev.fonte && <FonteInfo f={ev.fonte} compacta />}
                    <button className="botao discreto" onClick={async () => { try { atualizar(await api.del<Argumento>(`/api/argumentos/evidencias/${ev.id}`)); } catch (e) { avisarErro(e); } }}>Desvincular</button>
                  </div>
                ))}
              </div>
            ))}
            <details className="secao-compacta">
              <summary>Vincular evidência</summary>
              <select className="entrada" value={relacao} onChange={(e) => setRelacao(e.target.value)} aria-label="Relação com o argumento">
                {Object.entries(ROTULOS_RELACAO).map(([v, r]) => <option key={v} value={v}>{r.replace(/s$/, "")}</option>)}
              </select>
              <SeletorFonte rotulo="Vincular" aoEnviar={async (fonte) => {
                try { atualizar(await api.post<Argumento>(`/api/argumentos/${atual.id}/evidencias`, { relacao, fonte })); } catch (e) { avisarErro(e); }
              }} />
            </details>
            <h3>Notas do pesquisador</h3>
            <p className="subtitulo">Interpretações, hipóteses e lacunas ficam separadas das evidências.</p>
            <ul className="lista-compacta">
              {atual.notas.map((n) => <li key={n.id}><span className="chip">{ROTULOS_NOTA[n.tipo] ?? n.tipo}</span> {n.texto}{" "}
                <button className="botao discreto" onClick={async () => { try { atualizar(await api.del<Argumento>(`/api/argumentos/notas/${n.id}`)); } catch (e) { avisarErro(e); } }}>remover</button></li>)}
            </ul>
            <div className="grupo-botoes">
              <select className="entrada" value={tipoNota} onChange={(e) => setTipoNota(e.target.value)} aria-label="Tipo de nota">{Object.entries(ROTULOS_NOTA).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>
              <input style={{ flex: 1 }} value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Nota" aria-label="Texto da nota" />
              <button className="botao" disabled={!nota.trim()} onClick={async () => {
                try { atualizar(await api.post<Argumento>(`/api/argumentos/${atual.id}/notas`, { tipo: tipoNota, texto: nota.trim() })); setNota(""); } catch (e) { avisarErro(e); }
              }}>Adicionar nota</button>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
