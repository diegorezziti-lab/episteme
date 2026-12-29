// Módulo de Investigação (006-B): investigações por projeto, estratégias de busca com expressões
// booleanas, escopo documental, execuções registradas (imutáveis), classificação manual dos
// resultados, registros derivados rastreáveis, área de trabalho e exportação.
// O sistema não conclui nem classifica: contagens são informativas; decisões são do pesquisador.
import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { Archive, ArchiveRestore, Copy, ExternalLink, History, Play, Plus, RotateCcw, Save, Search, Trash2 } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { irPara, linkDocumento } from "../rotas";
import {
  ROTULOS_EDITORIAL, ROTULOS_TIPO_DOCUMENTO, ROTULOS_TRECHO,
  type Agrupador, type Argumento, type CatalogoInvestigacao, type Conceito, type EscopoInvestigacao, type EstrategiaBusca,
  type ExecucaoBusca, type Fichamento, type Investigacao, type Matriz, type NotaInv, type ResultadoInv, type ResumoFichamento,
  type FiltrosRecuperacao, type Segmento, type ValidacaoExpressao, type VinculoInv,
} from "../tipos";
import { BotaoExportar } from "../componentes/Integridade";
import { BotaoCopiar, ChipTipoPagina, OpcoesRecuperacao, PreviaTrecho, ResumoRecuperacao, limparFiltros } from "../componentes/Recuperacao";
import { Modal } from "../componentes/FormularioProjeto";
import { useDocumentosResumo } from "../componentes/SeletorFonte";

type Aba = "delimitacao" | "estrategias" | "resultados" | "area" | "historico";
const ABAS: { id: Aba; rotulo: string }[] = [
  { id: "delimitacao", rotulo: "Delimitação e protocolo" },
  { id: "estrategias", rotulo: "Estratégias de busca" },
  { id: "resultados", rotulo: "Resultados" },
  { id: "area", rotulo: "Área de trabalho" },
  { id: "historico", rotulo: "Histórico" },
];

let cacheCatalogo: CatalogoInvestigacao | null = null;
const ROTULOS_ORIGEM: Record<string, string> = { lexical: "busca lexical", semantico: "busca semântica" };
const ROTULOS_MECANISMO: Record<string, string> = { lexical: "Lexical (booleana)", semantico: "Semântico (modelo local)", hibrido: "Híbrido (lexical + semântico)" };

function useCatalogo() {
  const [c, setC] = useState(cacheCatalogo);
  useEffect(() => {
    if (!cacheCatalogo) api.get<CatalogoInvestigacao>("/api/investigacoes/modelos").then((r) => { cacheCatalogo = r; setC(r); }).catch(() => undefined);
  }, []);
  return c;
}

function Trecho({ segs }: { segs: Segmento[] | null | undefined }) {
  return <span className="trecho">{(segs ?? []).map((s, i) => s.realce ? <mark key={i}>{s.texto}</mark> : <span key={i}>{s.texto}</span>)}</span>;
}

export function Investigacoes({ id, aba }: { id?: string; aba?: string }) {
  return id ? <DetalheInvestigacao key={id} id={id} aba={(ABAS.find((a) => a.id === aba)?.id) ?? "delimitacao"} /> : <ListaInvestigacoes />;
}

// ============================================================== lista
function ListaInvestigacoes() {
  const { projetos, projetoAtivoId, avisarErro } = useEpisteme();
  const cat = useCatalogo();
  const [pid, setPid] = useState(projetoAtivoId ?? projetos[0]?.id ?? "");
  const [arquivadas, setArquivadas] = useState(false);
  const [lista, setLista] = useState<Investigacao[] | null>(null);
  const [criando, setCriando] = useState(false);
  useEffect(() => { if (!pid && projetos[0]) setPid(projetos[0].id); }, [pid, projetos]);
  const carregar = useCallback(() => {
    if (!pid) { setLista([]); return; }
    api.get<Investigacao[]>(`/api/projetos/${pid}/investigacoes?arquivadas=${arquivadas}`).then(setLista).catch(avisarErro);
  }, [pid, arquivadas, avisarErro]);
  useEffect(carregar, [carregar]);

  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Investigação</h1>
          <div className="subtitulo">Investigações do projeto: questão, estratégias de busca registradas, seleção documental e notas. O Episteme executa e registra as buscas; a análise e as conclusões são do pesquisador.</div>
        </div>
        <button className="botao primario" disabled={!pid} onClick={() => setCriando(true)}><Plus aria-hidden size={14} /> Nova investigação</button>
      </div>
      {projetos.length === 0 ? (
        <div className="estado-vazio"><Search aria-hidden /><p>Crie um projeto para registrar investigações.</p><a className="botao" href="#/projetos/novo">Novo projeto</a></div>
      ) : (
        <>
          <div className="filtros">
            <select className="entrada" aria-label="Projeto" value={pid} onChange={(e) => setPid(e.target.value)}>
              {projetos.map((p) => <option key={p.id} value={p.id}>Projeto: {p.nome_curto ?? p.titulo}</option>)}
            </select>
            <label className="caixa"><input type="checkbox" checked={arquivadas} onChange={(e) => setArquivadas(e.target.checked)} /> Incluir arquivadas</label>
          </div>
          {lista === null ? <p className="subtitulo">Carregando…</p> : lista.length === 0 ? (
            <div className="estado-vazio"><Search aria-hidden /><p>Nenhuma investigação neste projeto.</p></div>
          ) : (
            <table className="tabela">
              <thead><tr><th>Título</th><th>Modelo</th><th>Estado</th><th>Estratégias</th><th>Execuções</th><th>Atualizada</th></tr></thead>
              <tbody>
                {lista.map((i) => (
                  <tr key={i.id} onClick={() => irPara(`/investigacoes/${i.id}`)}>
                    <td><a href={`#/investigacoes/${i.id}`}>{i.titulo}</a>{i.arquivada && <span className="chip">arquivada</span>}
                      {i.questao && <div className="subtitulo">{i.questao.slice(0, 160)}</div>}</td>
                    <td>{i.modelo_nome}</td><td>{i.rotulo_estado}</td><td>{i.num_estrategias}</td><td>{i.num_execucoes}</td>
                    <td>{formatarData(i.atualizado_em)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
      {criando && cat && <NovaInvestigacao pid={pid} cat={cat} aoFechar={() => setCriando(false)} />}
    </>
  );
}

function NovaInvestigacao({ pid, cat, aoFechar }: { pid: string; cat: CatalogoInvestigacao; aoFechar: () => void }) {
  const { avisarErro } = useEpisteme();
  const [titulo, setTitulo] = useState("");
  const [modelo, setModelo] = useState("livre");
  const [questao, setQuestao] = useState("");
  const criar = async () => {
    try {
      const i = await api.post<Investigacao>(`/api/projetos/${pid}/investigacoes`, { titulo, modelo, questao: questao || null });
      aoFechar();
      irPara(`/investigacoes/${i.id}`);
    } catch (e) { avisarErro(e); }
  };
  return (
    <Modal titulo="Nova investigação" aoFechar={aoFechar}>
      <div className="grade-form">
        <label className="campo"><span>Título</span><input autoFocus value={titulo} onChange={(e) => setTitulo(e.target.value)} /></label>
        <label className="campo"><span>Modelo de registro</span>
          <select className="entrada" value={modelo} onChange={(e) => setModelo(e.target.value)}>
            {cat.modelos.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select>
        </label>
        <p className="subtitulo">{cat.aviso_modelo}</p>
        <label className="campo"><span>Questão de pesquisa (opcional)</span><textarea rows={3} value={questao} onChange={(e) => setQuestao(e.target.value)} /></label>
      </div>
      <div className="acoes margem-topo">
        <button className="botao" onClick={aoFechar}>Cancelar</button>
        <button className="botao primario" disabled={!titulo.trim()} onClick={() => { void criar(); }}>Criar</button>
      </div>
    </Modal>
  );
}

// ============================================================== detalhe
function DetalheInvestigacao({ id, aba }: { id: string; aba: Aba }) {
  const { projetos, avisar, avisarErro, confirmar } = useEpisteme();
  const [inv, setInv] = useState<Investigacao | null>(null);
  const [execAberta, setExecAberta] = useState<string | null>(null);
  const [reutilizando, setReutilizando] = useState(false);
  const carregar = useCallback(() => api.get<Investigacao>(`/api/investigacoes/${id}`).then(setInv).catch(avisarErro), [id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  if (!inv) return <p className="subtitulo">Carregando…</p>;
  const projeto = projetos.find((p) => p.id === inv.projeto_id);
  const abrirResultados = (xid: string) => { setExecAberta(xid); irPara(`/investigacoes/${id}/resultados`); };
  const arquivar = async () => {
    if (!inv.arquivada && !await confirmar({ titulo: "Arquivar a investigação?", mensagem: "Ela sai da lista principal, mas nada é apagado. Você pode desarquivá-la depois.", rotuloConfirmar: "Arquivar" })) return;
    try { setInv(await api.post<Investigacao>(`/api/investigacoes/${id}/arquivar`, { arquivada: !inv.arquivada })); } catch (e) { avisarErro(e); }
  };
  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <a className="link pequeno" href="#/investigacoes">← Investigações</a>
          <h1>{inv.titulo}</h1>
          <div className="subtitulo">
            Projeto: {projeto?.nome_curto ?? projeto?.titulo ?? "—"} · {inv.modelo_nome} · {inv.rotulo_estado} · versão {inv.versao}
            {inv.arquivada && <span className="chip">arquivada</span>}
            {inv.origem_investigacao_id && <span className="chip" title="Cópia reutilizada de outra investigação">reutilizada</span>}
          </div>
        </div>
        <BotaoExportar url={`/api/investigacoes/${id}/exportar?formato=docx`} rotulo="Exportar (DOCX)" />
        <BotaoExportar url={`/api/investigacoes/${id}/exportar?formato=md`} rotulo="Markdown" icone={false} />
        <button className="botao" onClick={() => setReutilizando(true)} title="Copiar para outro projeto"><Copy aria-hidden size={14} /> Reutilizar</button>
        <button className="botao discreto" onClick={() => { void arquivar(); }}>
          {inv.arquivada ? <><ArchiveRestore aria-hidden size={14} /> Desarquivar</> : <><Archive aria-hidden size={14} /> Arquivar</>}
        </button>
      </div>
      <div className="abas painel" role="tablist">
        {ABAS.map((a) => (
          <a key={a.id} role="tab" aria-selected={aba === a.id} className={`aba${aba === a.id ? " ativa" : ""}`} href={`#/investigacoes/${id}/${a.id}`}>{a.rotulo}</a>
        ))}
      </div>
      {aba === "delimitacao" && <Delimitacao inv={inv} aoSalvar={setInv} />}
      {aba === "estrategias" && <Estrategias inv={inv} aoMudar={carregar} aoExecutar={abrirResultados} />}
      {aba === "resultados" && <Resultados inv={inv} execInicial={execAberta} />}
      {aba === "area" && <AreaTrabalho inv={inv} />}
      {aba === "historico" && <Historico inv={inv} aoAbrir={abrirResultados} />}
      {reutilizando && (
        <Modal titulo="Reutilizar em outro projeto" aoFechar={() => setReutilizando(false)}>
          <p className="subtitulo">Cria uma cópia independente com a delimitação, o protocolo, as estratégias e as notas. Execuções, classificações e vínculos pertencem ao corpus deste projeto e não são copiados.</p>
          <div className="grupo-botoes">
            {projetos.filter((p) => p.id !== inv.projeto_id).map((p) => (
              <button key={p.id} className="botao" onClick={async () => {
                try {
                  const n = await api.post<Investigacao>(`/api/investigacoes/${id}/reutilizar`, { projeto_id: p.id });
                  setReutilizando(false); avisar("Cópia criada no outro projeto."); irPara(`/investigacoes/${n.id}`);
                } catch (e) { avisarErro(e); }
              }}>{p.nome_curto ?? p.titulo}</button>
            ))}
            {projetos.length < 2 && <span className="subtitulo">Não há outro projeto.</span>}
          </div>
        </Modal>
      )}
    </>
  );
}

// ------------------------------------------------------------------ delimitação e protocolo
function Delimitacao({ inv, aoSalvar }: { inv: Investigacao; aoSalvar: (i: Investigacao) => void }) {
  const { avisar, avisarErro } = useEpisteme();
  const cat = useCatalogo();
  const [d, setD] = useState(() => ({ ...inv, conceitos: inv.conceitos_centrais.join("; "), refs: inv.referenciais.join("; ") }));
  const campos = cat?.modelos.find((m) => m.id === d.modelo)?.campos.map((c) => ({ id: c, nome: cat.campos_protocolo[c] })) ?? inv.campos_protocolo;
  const mudar = (k: string, v: string) => setD((x) => ({ ...x, [k]: v }));
  const salvar = async () => {
    try {
      const r = await api.put<Investigacao>(`/api/investigacoes/${inv.id}`, {
        titulo: d.titulo, modelo: d.modelo, estado: d.estado, questao: d.questao, objetivo: d.objetivo, problema: d.problema,
        hipoteses: d.hipoteses, observacoes_metodologicas: d.observacoes_metodologicas, protocolo: d.protocolo,
        conceitos_centrais: d.conceitos.split(";").map((s) => s.trim()).filter(Boolean), referenciais: d.refs.split(";").map((s) => s.trim()).filter(Boolean),
      });
      aoSalvar(r); avisar(`Investigação salva (versão ${r.versao}).`);
    } catch (e) { avisarErro(e); }
  };
  return (
    <div className="cartao">
      <div className="linha-campos">
        <label className="campo"><span>Título</span><input value={d.titulo} onChange={(e) => mudar("titulo", e.target.value)} /></label>
        <label className="campo"><span>Modelo de registro</span>
          <select className="entrada" value={d.modelo} onChange={(e) => mudar("modelo", e.target.value)}>
            {cat?.modelos.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select>
        </label>
        <label className="campo"><span>Estado</span>
          <select className="entrada" value={d.estado} onChange={(e) => mudar("estado", e.target.value)}>
            {Object.entries(cat?.estados ?? {}).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
      </div>
      <p className="subtitulo">{inv.aviso_modelo}</p>
      <div className="texto-pesquisador margem-topo">
        <div className="rotulo-natureza">Texto do pesquisador</div>
        <label className="campo"><span>Questão de pesquisa</span><textarea rows={2} value={d.questao ?? ""} onChange={(e) => mudar("questao", e.target.value)} /></label>
        <div className="linha-campos">
          <label className="campo"><span>Objetivo</span><textarea rows={3} value={d.objetivo ?? ""} onChange={(e) => mudar("objetivo", e.target.value)} /></label>
          <label className="campo"><span>Problema investigado</span><textarea rows={3} value={d.problema ?? ""} onChange={(e) => mudar("problema", e.target.value)} /></label>
        </div>
        <label className="campo"><span>Hipóteses ou pressupostos (não são verificados pelo sistema)</span><textarea rows={3} value={d.hipoteses ?? ""} onChange={(e) => mudar("hipoteses", e.target.value)} /></label>
        <div className="linha-campos">
          <label className="campo"><span>Conceitos centrais (separados por ;)</span><input value={d.conceitos} onChange={(e) => mudar("conceitos", e.target.value)} /></label>
          <label className="campo"><span>Referenciais teóricos (separados por ;)</span><input value={d.refs} onChange={(e) => mudar("refs", e.target.value)} /></label>
        </div>
        <label className="campo"><span>Observações metodológicas</span><textarea rows={3} value={d.observacoes_metodologicas ?? ""} onChange={(e) => mudar("observacoes_metodologicas", e.target.value)} /></label>
      </div>
      <h3>Protocolo ({cat?.modelos.find((m) => m.id === d.modelo)?.nome})</h3>
      <p className="subtitulo">Campos em branco ficam como “não registrado”. Nenhum campo é preenchido automaticamente.</p>
      {campos.map((c) => (
        <label key={c.id} className="campo"><span>{c.nome}</span>
          <textarea rows={c.id === "sintese_autoral" ? 6 : 3} value={d.protocolo[c.id] ?? ""}
            onChange={(e) => setD((x) => ({ ...x, protocolo: { ...x.protocolo, [c.id]: e.target.value } }))} />
        </label>
      ))}
      <div className="acoes"><button className="botao primario" onClick={() => { void salvar(); }}><Save aria-hidden size={14} /> Salvar</button></div>
    </div>
  );
}

// ------------------------------------------------------------------ estratégias
function Estrategias({ inv, aoMudar, aoExecutar }: { inv: Investigacao; aoMudar: () => void; aoExecutar: (xid: string) => void }) {
  const { avisarErro } = useEpisteme();
  const [nome, setNome] = useState("");
  const criar = async () => {
    try { await api.post(`/api/investigacoes/${inv.id}/estrategias`, { nome: nome.trim() || `Estratégia ${(inv.estrategias?.length ?? 0) + 1}` }); setNome(""); aoMudar(); }
    catch (e) { avisarErro(e); }
  };
  return (
    <>
      <details className="ajuda-sintaxe">
        <summary>Como escrever a expressão</summary>
        <ul>
          <li><code>policial AND estresse</code> (ou <code>E</code>, ou só um espaço): as duas palavras na mesma página.</li>
          <li><code>police OR policial</code> (ou <code>OU</code>): qualquer uma.</li>
          <li><code>policial NOT militar</code> (ou <code>NÃO</code>, ou <code>-militar</code>): exclui páginas com a segunda palavra.</li>
          <li><code>"saúde mental"</code>: frase exata. <code>psicol*</code>: palavras que começam assim.</li>
          <li>Parênteses agrupam: <code>("saúde mental" OR "mental health") AND (policial OR police)</code>. Sem parênteses, NOT vale primeiro, depois AND, depois OR.</li>
          <li>Operadores só em MAIÚSCULAS; em minúsculas são palavras comuns. Acentos e maiúsculas não importam na comparação.</li>
          <li>Sinônimos e traduções entram apenas se você os escrever: não há expansão automática nem busca semântica.</li>
        </ul>
      </details>
      {(inv.estrategias ?? []).map((e) => <CartaoEstrategia key={`${e.id}-${e.versao}`} inv={inv} e={e} aoMudar={aoMudar} aoExecutar={aoExecutar} />)}
      <div className="grupo-botoes margem-topo">
        <input aria-label="Nome da nova estratégia" placeholder="Nome da nova estratégia" value={nome} onChange={(ev) => setNome(ev.target.value)} />
        <button className="botao" onClick={() => { void criar(); }}><Plus aria-hidden size={14} /> Nova estratégia</button>
      </div>
    </>
  );
}

function useValidacao(expressao: string) {
  const [v, setV] = useState<ValidacaoExpressao | null>(null);
  useEffect(() => {
    if (!expressao.trim()) { setV(null); return; }
    const t = setTimeout(() => { api.post<ValidacaoExpressao>("/api/investigacoes/validar-expressao", { expressao }).then(setV).catch(() => setV(null)); }, 250);
    return () => clearTimeout(t);
  }, [expressao]);
  return v;
}

function CartaoEstrategia({ inv, e, aoMudar, aoExecutar }: { inv: Investigacao; e: EstrategiaBusca; aoMudar: () => void; aoExecutar: (xid: string) => void }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const cat = useCatalogo();
  const [nome, setNome] = useState(e.nome);
  const [expressao, setExpressao] = useState(e.expressao);
  const [termos, setTermos] = useState<Record<string, string>>(() => Object.fromEntries(Object.entries(e.termos).map(([k, v]) => [k, v.join("\n")])));
  const [escopo, setEscopo] = useState<EscopoInvestigacao>(e.escopo);
  const [notas, setNotas] = useState(e.notas ?? "");
  const [previa, setPrevia] = useState<{ texto: string; documentos_no_escopo: number; excluidos_sem_ano: number; excluidos_sem_tipo: number; aviso_cobertura: string | null } | null>(null);
  const [executando, setExecutando] = useState(false);
  const [mecanismo, setMecanismo] = useState<EstrategiaBusca["mecanismo"]>(e.mecanismo ?? "lexical");
  const [consultaSem, setConsultaSem] = useState(e.parametros?.consulta_semantica ?? "");
  const [k, setK] = useState(String(e.parametros?.k ?? ""));
  const [filtros, setFiltros] = useState<FiltrosRecuperacao>(e.parametros?.filtros ?? {});
  const v = useValidacao(mecanismo === "semantico" ? "" : expressao);
  const mecs = cat?.mecanismos ?? [];
  const mecAtual = mecs.find((m) => m.nome === mecanismo);
  const parametros = { ...(consultaSem.trim() && mecanismo === "hibrido" ? { consulta_semantica: consultaSem.trim() } : {}), ...(k && mecanismo !== "lexical" ? { k: Number(k) } : {}),
    ...(Object.keys(limparFiltros(filtros, mecanismo)).length ? { filtros: limparFiltros(filtros, mecanismo) } : {}) };
  const alterado = nome !== e.nome || expressao !== e.expressao || notas !== (e.notas ?? "") || JSON.stringify(escopo) !== JSON.stringify(e.escopo)
    || mecanismo !== (e.mecanismo ?? "lexical") || JSON.stringify(parametros) !== JSON.stringify(e.parametros ?? {})
    || JSON.stringify(Object.fromEntries(Object.entries(termos).map(([k, t]) => [k, t.split("\n").map((s) => s.trim()).filter(Boolean)])).valueOf()) !== JSON.stringify(e.termos);
  const salvar = async () => {
    await api.put(`/api/estrategias/${e.id}`, {
      nome, expressao, notas: notas || null, escopo, mecanismo, parametros,
      termos: Object.fromEntries(Object.entries(termos).map(([k, t]) => [k, t.split("\n").map((s) => s.trim()).filter(Boolean)])),
    });
  };
  const executar = async () => {
    setExecutando(true);
    try {
      if (alterado) await salvar();
      const x = await api.post<ExecucaoBusca>(`/api/estrategias/${e.id}/executar`);
      avisar(`Execução registrada: ${x.total_paginas} página(s) em ${x.total_documentos} documento(s).`);
      aoMudar(); aoExecutar(x.id);
    } catch (err) { avisarErro(err); } finally { setExecutando(false); }
  };
  const excluir = async () => {
    if (!await confirmar({ titulo: "Excluir a estratégia?", mensagem: "As execuções já registradas continuam no histórico, com a expressão e o escopo usados.", rotuloConfirmar: "Excluir" })) return;
    try { await api.del(`/api/estrategias/${e.id}`); aoMudar(); } catch (err) { avisarErro(err); }
  };
  return (
    <section className="cartao secao" aria-label={`Estratégia ${e.nome}`}>
      <div className="cabecalho-estrategia">
        <label className="campo"><span>Nome da estratégia (rótulo seu; não entra na busca)</span><input aria-label="Nome" value={nome} onChange={(ev) => setNome(ev.target.value)} /></label>
        <div className="estado-estrategia" role="status">
          <span className={`chip${alterado ? " atencao" : ""}`}>{alterado ? "alterações não salvas" : `versão ${e.versao} salva`}</span>
          <span className="subtitulo">{e.ultima_execucao ? `última execução ${formatarData(e.ultima_execucao.criado_em)} (${e.ultima_execucao.total_paginas} pág.)` : "nunca executada"}</span>
        </div>
      </div>
      <div className="linha-campos">
        <label className="campo"><span>Mecanismo de recuperação</span>
          <select className="entrada" aria-label="Mecanismo de recuperação" value={mecanismo} onChange={(ev) => setMecanismo(ev.target.value as EstrategiaBusca["mecanismo"])}>
            {(mecs.length ? mecs : [{ nome: "lexical", rotulo: "Lexical", disponivel: true, motivo: null }]).map((m) => (
              <option key={m.nome} value={m.nome}>{ROTULOS_MECANISMO[m.nome] ?? m.nome}{m.disponivel ? "" : " (indisponível)"}</option>
            ))}
          </select>
        </label>
        {mecanismo !== "lexical" && <label className="campo estreito"><span>Trechos semânticos (k)</span>
          <input inputMode="numeric" aria-label="Número de trechos semânticos" placeholder="200" value={k} onChange={(ev) => setK(ev.target.value.replace(/\D/g, "").slice(0, 4))} /></label>}
      </div>
      {mecAtual && !mecAtual.disponivel && <div className="aviso atencao" role="note">{mecAtual.rotulo}: indisponível ({mecAtual.motivo}). A busca lexical continua disponível. Veja Configurações → Desempenho e busca semântica.</div>}
      <label className="campo"><span>{mecanismo === "semantico" ? "Consulta em linguagem natural (o que é pesquisado)" : "Expressão de busca (o que é pesquisado)"}</span>
        <textarea rows={2} className={`campo-expressao${mecanismo === "semantico" ? "" : " mono"}`} aria-label="Expressão de busca" value={expressao}
          onChange={(ev) => setExpressao(ev.target.value.replace(/\n/g, " "))}
          onKeyDown={(ev) => { if (ev.key === "Enter") { ev.preventDefault(); if ((ev.ctrlKey || ev.metaKey) && expressao.trim() && !(v != null && !v.valida) && !executando) void executar(); } }}
          placeholder={mecanismo === "semantico" ? "estratégias de enfrentamento do estresse em policiais" : '("saúde mental" OR "mental health") AND (policial OR police)'} />
        <span className="subtitulo">Ctrl+Enter executa e registra (cada execução fica no histórico).</span>
      </label>
      {mecanismo === "hibrido" && <label className="campo"><span>Consulta semântica (opcional; em branco, usa os termos da expressão sem operadores)</span>
        <textarea rows={2} className="campo-expressao" aria-label="Consulta semântica da busca híbrida" value={consultaSem} onChange={(ev) => setConsultaSem(ev.target.value.replace(/\n/g, " "))}
          onKeyDown={(ev) => { if (ev.key === "Enter") ev.preventDefault(); }} /></label>}
      {mecanismo !== "lexical" && <p className="subtitulo">A busca semântica devolve os trechos mais próximos da consulta segundo o modelo local. Proximidade não é prova, causalidade, qualidade metodológica nem grau de confiança. Os trechos são sempre literais e levam à página do PDF.</p>}
      {v && (v.valida
        ? <><p className="subtitulo" role="status">Interpretação: <span className="mono">{v.expressao_fts}</span></p>
          {v.aviso_operadores && <p className="aviso informacao" role="note">{v.aviso_operadores}</p>}
          {v.funcionais && v.funcionais.length > 0 && !filtros.ignorar_funcionais && <p className="subtitulo" role="note">Palavras funcionais exigidas na busca: {v.funcionais.join(", ")}. Cada termo é contado separadamente; para não exigi-las em consultas naturais, use “Ignorar palavras funcionais” nas opções de recuperação.</p>}</>
        : <div className="aviso erro" role="alert">{v.erro}{v.posicao != null && <div className="mono" style={{ whiteSpace: "pre" }}>{expressao}{"\n"}{" ".repeat(Math.max(0, v.posicao))}^</div>}</div>)}
      <OpcoesRecuperacao f={filtros} aoMudar={setFiltros} mecanismo={mecanismo} />
      <details>
        <summary>Termos planejados (registro; não alteram a busca sozinhos)</summary>
        <div className="linha-campos margem-topo">
          {Object.entries(cat?.listas_termos ?? {}).map(([k, rot]) => (
            <label key={k} className="campo"><span>{rot} (um por linha)</span>
              <textarea rows={3} value={termos[k] ?? ""} onChange={(ev) => setTermos((t) => ({ ...t, [k]: ev.target.value }))} />
            </label>
          ))}
        </div>
      </details>
      <EditorEscopo escopo={escopo} aoMudar={(s) => { setEscopo(s); setPrevia(null); }} />
      <label className="campo margem-topo"><span>Notas da estratégia</span><textarea rows={2} value={notas} onChange={(ev) => setNotas(ev.target.value)} /></label>
      {previa && (
        <div className="resumo-destino" role="status">
          Escopo: {previa.texto} — <strong>{previa.documentos_no_escopo}</strong> documento(s).
          {previa.excluidos_sem_ano > 0 && ` ${previa.excluidos_sem_ano} documento(s) sem ano aprovado ficaram fora do período.`}
          {previa.excluidos_sem_tipo > 0 && ` ${previa.excluidos_sem_tipo} documento(s) sem tipo aprovado ficaram fora do filtro de tipo.`}
          {previa.aviso_cobertura && <div className="aviso atencao margem-topo">{previa.aviso_cobertura}</div>}
        </div>
      )}
      <div className="acoes margem-topo">
        <button className="botao discreto" onClick={() => { void excluir(); }}><Trash2 aria-hidden size={14} /> Excluir</button>
        <button className="botao" onClick={async () => { try { setPrevia(await api.post(`/api/estrategias/${e.id}/escopo/previa`, { escopo })); } catch (err) { avisarErro(err); } }}>Prévia do escopo</button>
        <button className="botao" disabled={!alterado} onClick={async () => { try { await salvar(); avisar("Estratégia salva (nova versão)."); aoMudar(); } catch (err) { avisarErro(err); } }}><Save aria-hidden size={14} /> Salvar</button>
        <button className="botao primario" disabled={executando || !expressao.trim() || (v != null && !v.valida)} onClick={() => { void executar(); }}>
          <Play aria-hidden size={14} /> {executando ? "Executando…" : "Executar e registrar"}
        </button>
      </div>
      <HistoricoEstrategia e={e} aoMudar={aoMudar} alterado={alterado} />
      <p className="subtitulo">Cada execução fica registrada com a expressão, o escopo, a data, o mecanismo (e, no semântico, o modelo, a revisão e a segmentação) e a identificação do corpus. Execuções anteriores nunca são alteradas. ({inv.titulo})</p>
    </section>
  );
}

interface VersaoEstrategia { versao: number; motivo: string | null; criado_em: string; dados: { nome?: string; expressao?: string; mecanismo?: string; notas?: string | null; escopo?: { base?: string } ; parametros?: { consulta_semantica?: string; k?: number } | null } }

/** 006-D: histórico de versões da estratégia, com restauração explícita (gera nova versão; nada é apagado). */
function HistoricoEstrategia({ e, aoMudar, alterado }: { e: EstrategiaBusca; aoMudar: () => void; alterado: boolean }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [versoes, setVersoes] = useState<VersaoEstrategia[] | null>(null);
  const abrir = async (aberto: boolean) => {
    if (!aberto || versoes) return;
    try { setVersoes((await api.get<{ versoes: VersaoEstrategia[] }>(`/api/estrategias/${e.id}/versoes`)).versoes); } catch (err) { avisarErro(err); }
  };
  const restaurar = async (v: VersaoEstrategia) => {
    if (!await confirmar({
      titulo: `Restaurar a versão ${v.versao}?`,
      mensagem: `O conteúdo da versão ${v.versao} passa a ser a versão ${e.versao + 1}. A versão atual (${e.versao}) fica no histórico e as execuções já registradas não mudam.${alterado ? " Alterações ainda não salvas neste cartão serão descartadas." : ""}`,
      rotuloConfirmar: "Restaurar como nova versão",
    })) return;
    try { await api.post(`/api/estrategias/${e.id}/restaurar?versao=${v.versao}`); avisar(`Versão ${v.versao} restaurada como versão ${e.versao + 1}.`); aoMudar(); } catch (err) { avisarErro(err); }
  };
  return (
    <details className="margem-topo" onToggle={(ev) => void abrir((ev.target as HTMLDetailsElement).open)}>
      <summary><History aria-hidden size={14} /> Histórico de versões (atual: {e.versao})</summary>
      {versoes === null ? <p className="subtitulo">Carregando…</p> : versoes.length === 0 ? <p className="subtitulo">Nenhuma versão anterior.</p> : (
        <ol className="lista-versoes">
          {versoes.map((v) => (
            <li key={v.versao}>
              <div><strong>Versão {v.versao}</strong> · {formatarData(v.criado_em)} · {v.motivo ?? "edição"}</div>
              <div className="subtitulo">{v.dados.nome} · mecanismo {v.dados.mecanismo ?? "lexical"} · escopo {v.dados.escopo?.base ?? "—"}{v.dados.parametros?.k ? ` · k = ${v.dados.parametros.k}` : ""}</div>
              <code className="mono quebra">{v.dados.expressao}</code>
              {v.dados.parametros?.consulta_semantica && <div className="subtitulo">Consulta semântica: {v.dados.parametros.consulta_semantica}</div>}
              <div><button className="botao pequeno discreto" onClick={() => void restaurar(v)}><RotateCcw aria-hidden size={13} /> Restaurar como nova versão</button></div>
            </li>
          ))}
        </ol>
      )}
    </details>
  );
}

function EditorEscopo({ escopo, aoMudar }: { escopo: EscopoInvestigacao; aoMudar: (e: EscopoInvestigacao) => void }) {
  const [colecoes, setColecoes] = useState<Agrupador[]>([]);
  const [etiquetas, setEtiquetas] = useState<Agrupador[]>([]);
  const [filtroDoc, setFiltroDoc] = useState("");
  const docs = useDocumentosResumo();
  useEffect(() => {
    Promise.all([api.get<Agrupador[]>("/api/colecoes"), api.get<Agrupador[]>("/api/etiquetas")]).then(([c, e]) => { setColecoes(c); setEtiquetas(e); }).catch(() => undefined);
  }, []);
  const alternar = (k: "colecoes" | "etiquetas" | "documentos" | "tipos", v: string) =>
    aoMudar({ ...escopo, [k]: escopo[k].includes(v) ? escopo[k].filter((x) => x !== v) : [...escopo[k], v] });
  const docsFiltrados = docs.filter((d) => escopo.documentos.includes(d.id) || (filtroDoc.trim() && d.nome.toLowerCase().includes(filtroDoc.toLowerCase()))).slice(0, 40);
  return (
    <details open={escopo.base === "biblioteca" || escopo.colecoes.length + escopo.etiquetas.length + escopo.documentos.length + escopo.tipos.length > 0 || !!escopo.ano_inicio || !!escopo.ano_fim}>
      <summary>Escopo documental</summary>
      <div className="grade-form margem-topo">
        <div className="grupo-radio" role="radiogroup" aria-label="Universo da busca">
          <label className="caixa"><input type="radio" checked={escopo.base === "projeto"} onChange={() => aoMudar({ ...escopo, base: "projeto" })} /> Documentos do projeto</label>
          <label className="caixa"><input type="radio" checked={escopo.base === "biblioteca"} onChange={() => aoMudar({ ...escopo, base: "biblioteca" })} /> Biblioteca inteira</label>
        </div>
        <p className="subtitulo">Os filtros abaixo se somam (o documento precisa atender a todos).</p>
        {colecoes.length > 0 && <div><span className="rotulo-natureza">Coleções</span><div className="linha-chips">
          {colecoes.map((c) => <button key={c.id} type="button" className={`chip alternavel${escopo.colecoes.includes(c.id) ? " marcado" : ""}`} aria-pressed={escopo.colecoes.includes(c.id)} onClick={() => alternar("colecoes", c.id)}>{c.nome}</button>)}
        </div>
          <label className="caixa"><input type="checkbox" checked={escopo.incluir_subcolecoes} onChange={(e) => aoMudar({ ...escopo, incluir_subcolecoes: e.target.checked })} /> incluir subcoleções</label></div>}
        {etiquetas.length > 0 && <div><span className="rotulo-natureza">Etiquetas</span><div className="linha-chips">
          {etiquetas.map((c) => <button key={c.id} type="button" className={`chip alternavel${escopo.etiquetas.includes(c.id) ? " marcado" : ""}`} aria-pressed={escopo.etiquetas.includes(c.id)} onClick={() => alternar("etiquetas", c.id)}>{c.nome}</button>)}
        </div></div>}
        <div><span className="rotulo-natureza">Tipos de documento (metadados aprovados)</span><div className="linha-chips">
          {Object.entries(ROTULOS_TIPO_DOCUMENTO).map(([k, r]) => <button key={k} type="button" className={`chip alternavel${escopo.tipos.includes(k) ? " marcado" : ""}`} aria-pressed={escopo.tipos.includes(k)} onClick={() => alternar("tipos", k)}>{r}</button>)}
        </div></div>
        <div className="linha-campos">
          <label className="campo estreito"><span>Ano inicial</span><input inputMode="numeric" value={escopo.ano_inicio ?? ""} onChange={(e) => aoMudar({ ...escopo, ano_inicio: e.target.value.replace(/\D/g, "").slice(0, 4) || null })} /></label>
          <label className="campo estreito"><span>Ano final</span><input inputMode="numeric" value={escopo.ano_fim ?? ""} onChange={(e) => aoMudar({ ...escopo, ano_fim: e.target.value.replace(/\D/g, "").slice(0, 4) || null })} /></label>
        </div>
        <div>
          <span className="rotulo-natureza">Documentos selecionados ({escopo.documentos.length})</span>
          <input aria-label="Procurar documento para o escopo" placeholder="Procurar documento pelo título" value={filtroDoc} onChange={(e) => setFiltroDoc(e.target.value)} />
          <ul className="lista-compacta" style={{ listStyle: "none", paddingLeft: 0 }}>
            {docsFiltrados.map((d) => <li key={d.id}><label className="caixa"><input type="checkbox" checked={escopo.documentos.includes(d.id)} onChange={() => alternar("documentos", d.id)} /> {d.nome}</label></li>)}
          </ul>
        </div>
      </div>
    </details>
  );
}

// ------------------------------------------------------------------ resultados
interface RespostaResultados {
  execucao: ExecucaoBusca; total: number; contagem_classes: Record<string, number>; aviso_contagens: string;
  resultados?: ResultadoInv[]; grupos?: { documento_id: string; titulo: string | null; paginas_encontradas: number; paginas_omitidas?: number; paginas: ResultadoInv[] }[];
  total_documentos?: number; deslocamento?: number; limite?: number;
}
const POR_PAGINA = 100;
const chaveResultado = (r: ResultadoInv) => r.id ?? `${r.documento_id}:${r.pagina}`;

const ROTULO_MECANISMO: Record<string, string> = { lexical: "lexical", semantico: "semântico", hibrido: "híbrido" };
const rotuloExecucao = (x: ExecucaoBusca) => `${formatarData(x.criado_em)} · ${x.estrategia_nome} (v${x.estrategia_versao}) · ${ROTULO_MECANISMO[x.mecanismo] ?? x.mecanismo} · ${x.total_paginas} pág. em ${x.total_documentos} doc.`;

function ResumoExecucao({ x }: { x: ExecucaoBusca }) {
  const cob = x.parametros?.cobertura_semantica;
  return (
    <div className="resumo-destino resumo-execucao">
      <dl className="propriedades grade-propriedades">
        <dt>Estratégia</dt><dd><strong>{x.estrategia_nome}</strong> (versão {x.estrategia_versao}){x.reexecucao_de && " · reexecução"}</dd>
        <dt>Expressão pesquisada</dt><dd><code className="mono quebra">{x.expressao}</code></dd>
        {x.parametros?.consulta_semantica && x.mecanismo === "hibrido" && <><dt>Consulta semântica</dt><dd>“{x.parametros.consulta_semantica}”</dd></>}
        <dt>Mecanismo</dt><dd>{ROTULO_MECANISMO[x.mecanismo] ?? x.mecanismo}{x.parametros?.k ? ` · k = ${x.parametros.k} trechos semânticos candidatos` : ""}</dd>
        <dt>Executada em</dt><dd>{formatarData(x.criado_em)}</dd>
        <dt>Escopo</dt><dd>{x.escopo_texto} — {x.documentos_no_escopo ?? "?"} documento(s)</dd>
        <dt>Encontradas</dt><dd>{x.total_paginas} página(s) em {x.total_documentos} documento(s){x.truncada ? `; esta execução é anterior à 006-C e guardou só as ${x.resultados_guardados} mais bem pontuadas` : ""}</dd>
      </dl>
      {cob && cob.documentos_indexados < cob.documentos_no_escopo && <div className="aviso atencao margem-topo" role="note">Índice semântico incompleto: {cob.documentos_indexados} de {cob.documentos_no_escopo} documento(s) do escopo estavam indexados. Documentos não indexados não aparecem na parte semântica.</div>}
      {x.corpus_mudou && <div className="aviso informacao margem-topo" role="note">O corpus deste escopo mudou desde esta execução (documentos novos, removidos ou reindexados). Os resultados abaixo são o registro histórico; reexecute para comparar.</div>}
      {x.aviso_cobertura && <div className="aviso atencao margem-topo" role="note">{x.aviso_cobertura}</div>}
      {x.parametros?.filtros && <p className="margem-topo"><strong>Opções de recuperação registradas:</strong> {(x.parametros.filtragem?.descricao ?? []).join("; ") || "nenhuma ativa"}.</p>}
      <ResumoRecuperacao filtragem={x.parametros?.filtragem} funcionais={x.parametros?.palavras_funcionais} diagnostico={x.parametros?.diagnostico} mecanismo={x.mecanismo} historico />
      <details className="margem-topo">
        <summary>Registro técnico da execução</summary>
        {x.instantaneo_parcial && <p className="subtitulo">Todas as {x.total_paginas} páginas estão acessíveis. As {x.resultados_guardados} primeiras têm trecho gravado no momento da execução; as demais têm o trecho recuperado ao abrir, a partir do texto atual, com a comparação página a página e os mecanismos que as encontraram; ao classificar ou vincular uma delas, o trecho é preservado nesse momento e marcado como tal.</p>}
        {(x.registro ?? []).map((sec) => (
          <div key={sec.titulo} className="margem-topo">
            <h4 className="subtitulo-secao">{sec.titulo}</h4>
            <dl className="propriedades grade-propriedades">
              {sec.campos.map((c) => <Fragment key={c.rotulo}><dt>{c.rotulo}</dt><dd className="quebra">{c.valor}</dd></Fragment>)}
            </dl>
          </div>
        ))}
        <p className="subtitulo margem-topo">É o mesmo registro que vai para a exportação DOCX/Markdown; nada é recalculado com o corpus atual.</p>
      </details>
    </div>
  );
}

function Resultados({ inv, execInicial }: { inv: Investigacao; execInicial: string | null }) {
  const { avisarErro } = useEpisteme();
  const cat = useCatalogo();
  const [execs, setExecs] = useState<ExecucaoBusca[] | null>(null);
  const [xid, setXid] = useState<string | null>(execInicial);
  const [outra, setOutra] = useState("");
  const [classe, setClasse] = useState("");
  const [agrupar, setAgrupar] = useState(true);
  const [dados, setDados] = useState<RespostaResultados | null>(null);
  const [detalhe, setDetalhe] = useState<ExecucaoBusca | null>(null);
  const [derivando, setDerivando] = useState<ResultadoInv | null>(null);
  const [desloc, setDesloc] = useState(0);
  const [docFiltro, setDocFiltro] = useState<{ id: string; titulo: string | null } | null>(null);
  useEffect(() => { setDesloc(0); }, [xid, agrupar, classe, docFiltro]);
  useEffect(() => {
    api.get<ExecucaoBusca[]>(`/api/investigacoes/${inv.id}/execucoes`).then((l) => { setExecs(l); setXid((x) => x ?? l[0]?.id ?? null); }).catch(avisarErro);
  }, [inv.id, avisarErro]);
  const carregar = useCallback(() => {
    if (!xid) return;
    const emGrupo = agrupar && !docFiltro;
    const p = new URLSearchParams({ agrupar: String(emGrupo), limite: String(emGrupo ? 25 : POR_PAGINA), deslocamento: String(desloc) });
    if (classe) p.set("classe", classe);
    if (docFiltro) p.set("documento_id", docFiltro.id);
    api.get<RespostaResultados>(`/api/execucoes/${xid}/resultados?${p}`).then(setDados).catch(avisarErro);
    api.get<ExecucaoBusca>(`/api/execucoes/${xid}`).then(setDetalhe).catch(() => undefined);
  }, [xid, agrupar, classe, desloc, docFiltro, avisarErro]);
  useEffect(carregar, [carregar]);
  if (execs === null) return <p className="subtitulo">Carregando…</p>;
  if (execs.length === 0) return <div className="estado-vazio"><Search aria-hidden /><p>Nenhuma execução registrada. Execute uma estratégia na aba “Estratégias de busca”.</p></div>;
  const linhas = dados?.grupos ? dados.grupos.flatMap((g) => g.paginas) : dados?.resultados ?? [];
  return (
    <>
      <div className="barra-execucao">
        <label className="opcao-barra seletor-execucao"><span>Execução ({execs.length})</span>
          <select className="entrada" aria-label="Execução" value={xid ?? ""} title={execs.find((x) => x.id === xid) ? rotuloExecucao(execs.find((x) => x.id === xid)!) : undefined} onChange={(e) => setXid(e.target.value)}>
            {execs.map((x) => <option key={x.id} value={x.id} title={`${rotuloExecucao(x)} — ${x.expressao}`}>{rotuloExecucao(x)}</option>)}
          </select>
        </label>
        {execs.length > 1 && (
          <label className="opcao-barra seletor-execucao"><span>Comparar com</span>
            <select className="entrada" aria-label="Comparar com" value={outra} onChange={(e) => setOutra(e.target.value)}>
              <option value="">— nenhuma —</option>
              {execs.filter((x) => x.id !== xid).map((x) => <option key={x.id} value={x.id} title={`${rotuloExecucao(x)} — ${x.expressao}`}>{rotuloExecucao(x)}</option>)}
            </select>
          </label>
        )}
      </div>
      <div className="filtros">
        <div className="alternador" role="radiogroup" aria-label="Organização dos resultados">
          <label className={`chip alternavel${agrupar ? " marcado" : ""}`}><input type="radio" className="oculto-acessivel" name="organizacao-resultados" checked={agrupar} onChange={() => setAgrupar(true)} />Agrupar por documento</label>
          <label className={`chip alternavel${!agrupar ? " marcado" : ""}`}><input type="radio" className="oculto-acessivel" name="organizacao-resultados" checked={!agrupar} onChange={() => setAgrupar(false)} />Relevância global</label>
        </div>
        <select className="entrada" aria-label="Filtrar por classificação" value={classe} onChange={(e) => setClasse(e.target.value)}>
          <option value="">Todas as classificações</option>
          {Object.entries(cat?.classes ?? {}).map(([k, r]) => <option key={k} value={k}>{r}</option>)}
        </select>
      </div>
      {detalhe && <ResumoExecucao x={detalhe} />}
      {outra && xid && <Comparacao iid={inv.id} a={xid} b={outra} />}
      {dados && (
        <>
          <p className="subtitulo margem-topo">
            {Object.entries(dados.contagem_classes).map(([k, n]) => `${cat?.classes[k] ?? k}: ${n}`).join(" · ")}. {dados.aviso_contagens}
          </p>
          {docFiltro && <p className="resumo-destino">Mostrando todas as páginas de <strong>{docFiltro.titulo ?? "(sem título)"}</strong> nesta execução. <button className="link" onClick={() => setDocFiltro(null)}>Voltar a todos os documentos</button></p>}
          <Paginacao total={dados.grupos ? dados.total_documentos ?? 0 : dados.total} desloc={desloc} limite={dados.limite ?? POR_PAGINA} unidade={dados.grupos ? "documento(s)" : "página(s)"} aoMudar={setDesloc} />
          {linhas.length === 0 ? <p className="subtitulo">Nenhuma página nesta seleção.</p> : dados.grupos ? dados.grupos.map((g) => (
            <section key={g.documento_id} className="grupo-busca">
              <header><a className="resultado-titulo" href={linkDocumento(g.documento_id)}>{g.titulo ?? "(sem título)"}</a><span className="subtitulo">{g.paginas_encontradas} página(s)</span></header>
              <ol className="resultados-busca">{g.paginas.map((r) => <ItemResultado key={chaveResultado(r)} r={r} inv={inv} termos={detalhe?.expressao ?? ""} aoMudar={carregar} aoDerivar={setDerivando} />)}</ol>
              {(g.paginas_omitidas ?? 0) > 0 && <button className="link pequeno" onClick={() => setDocFiltro({ id: g.documento_id, titulo: g.titulo })}>Ver todas as {g.paginas_encontradas} páginas deste documento</button>}
            </section>
          )) : (
            <ol className="resultados-busca">{linhas.map((r) => <ItemResultado key={chaveResultado(r)} r={r} inv={inv} mostrarTitulo={!docFiltro} termos={detalhe?.expressao ?? ""} aoMudar={carregar} aoDerivar={setDerivando} />)}</ol>
          )}
          <Paginacao total={dados.grupos ? dados.total_documentos ?? 0 : dados.total} desloc={desloc} limite={dados.limite ?? POR_PAGINA} unidade={dados.grupos ? "documento(s)" : "página(s)"} aoMudar={setDesloc} />
        </>
      )}
      {derivando && <ModalDerivar inv={inv} r={derivando} aoFechar={() => setDerivando(null)} />}
    </>
  );
}

function Paginacao({ total, desloc, limite, unidade, aoMudar }: { total: number; desloc: number; limite: number; unidade: string; aoMudar: (d: number) => void }) {
  if (total <= limite) return null;
  return (
    <nav className="grupo-botoes pequeno margem-topo" aria-label="Paginação dos resultados">
      <button className="botao pequeno" disabled={desloc === 0} onClick={() => aoMudar(Math.max(0, desloc - limite))}>Anteriores</button>
      <span className="subtitulo" role="status">{desloc + 1}–{Math.min(total, desloc + limite)} de {total} {unidade}</span>
      <button className="botao pequeno" disabled={desloc + limite >= total} onClick={() => aoMudar(desloc + limite)}>Próximos</button>
    </nav>
  );
}

function termosDestaque(expressao: string): string {
  return expressao.replace(/\b(AND|OR|NOT|E|OU|NÃO|NAO)\b/g, " ").replace(/[()*]/g, " ").replace(/(^|\s)-/g, " ").replace(/\s+/g, " ").trim();
}

function ItemResultado({ r, inv, termos, mostrarTitulo, aoMudar, aoDerivar }: {
  r: ResultadoInv; inv: Investigacao; termos: string; mostrarTitulo?: boolean; aoMudar: () => void; aoDerivar: (r: ResultadoInv) => void;
}) {
  const { avisarErro } = useEpisteme();
  const cat = useCatalogo();
  const [contexto, setContexto] = useState(false);
  const [classe, setClasse] = useState(r.classificacao.classe);
  const [justificativa, setJustificativa] = useState(r.classificacao.justificativa ?? "");
  const [nota, setNota] = useState(r.classificacao.nota ?? "");
  const ed = r.pagina_editorial ?? {};
  const pendente = classe !== r.classificacao.classe || justificativa !== (r.classificacao.justificativa ?? "") || nota !== (r.classificacao.nota ?? "");
  const registrar = async () => {
    try {
      await api.put(`/api/investigacoes/${inv.id}/classificacoes`, { documento_id: r.documento_id, pagina: r.pagina, classe, justificativa: justificativa || null, nota: nota || null, resultado_id: r.id, execucao_id: r.id ? undefined : r.execucao_id });
      aoMudar();
    } catch (e) { avisarErro(e); }
  };
  const link = linkDocumento(r.documento_id, r.pagina, termosDestaque(termos));
  return (
    <li>
      {mostrarTitulo && <a className="resultado-titulo" href={link} title={r.titulo ?? undefined}>{r.titulo ?? "(sem título)"}</a>}
      <a className="chip" href={link} title="Página física: posição no arquivo PDF">pág. física {r.pagina}</a>{" "}
      <span className={`chip${ed.confirmada ? " sucesso" : ""}`} title="Página editorial">{ed.inicio ? `p. ${ed.inicio}${ed.fim ? `–${ed.fim}` : ""} (editorial${ed.confirmada ? "" : ", não confirmada"})` : `editorial: ${ROTULOS_EDITORIAL[ed.origem ?? ""] ?? "não identificada"}`}</span>{" "}
      <ChipTipoPagina t={r.tipo_pagina} />{" "}
      {r.origem_texto === "ocr" && <span className="chip atencao" title="Texto reconhecido por OCR: pode conter erros">texto de OCR</span>}{" "}
      {r.ocorrencias != null && <span className="chip" title="Contagem por termo: cada termo encontrado conta uma ocorrência; não é o número de vezes que a expressão inteira aparece.">{r.ocorrencias} ocorrência(s) dos termos</span>}{" "}
      {r.recuperacao?.origens && r.recuperacao.origens.length > 0 && <span className="chip" title="Mecanismos que encontraram esta página">encontrada por: {r.recuperacao.origens.map((o) => ROTULOS_ORIGEM[o] ?? o).join(" e ")}</span>}{" "}
      {r.recuperacao?.segmento?.similaridade != null && <span className="chip" title="Similaridade de cosseno entre a consulta e o trecho, segundo o modelo. Serve só para ordenar; não é probabilidade, prova nem grau de confiança.">similaridade {r.recuperacao.segmento.similaridade.toFixed(3)}</span>}{" "}
      {r.recuperacao?.segmento && r.recuperacao.segmento.pagina_fim !== r.pagina && <span className="chip" title="O trecho começa nesta página e continua na seguinte">trecho continua na pág. física {r.recuperacao.segmento.pagina_fim}</span>}{" "}
      {r.preservado_apos_execucao ? (
        <span className={`chip${r.texto_igual_ao_da_execucao === false ? " atencao" : ""}`} title="Página fora do instantâneo das primeiras páginas: o trecho foi preservado quando o pesquisador a selecionou, não no momento da execução">
          trecho preservado em {r.preservado_em ? formatarData(r.preservado_em) : "data não registrada"}{r.texto_igual_ao_da_execucao === false ? "; o texto da página já tinha mudado desde a execução" : r.texto_igual_ao_da_execucao ? " (texto igual ao da execução)" : ""}
        </span>
      ) : r.instantaneo === false && (
        <span className={`chip${r.texto_igual_ao_da_execucao === false ? " atencao" : ""}`} title="Página fora do instantâneo detalhado: o trecho foi recuperado agora, a partir do texto atual, e não fica gravado até o pesquisador selecioná-la">
          {r.texto_igual_ao_da_execucao === false ? `trecho recuperado agora; o texto ${r.comparacao_texto === "página" ? "desta página" : "do documento"} mudou desde a execução`
            : r.texto_igual_ao_da_execucao ? `trecho recuperado agora (texto ${r.comparacao_texto === "página" ? "da página" : "do documento"} igual ao da execução)` : "trecho recuperado agora (sem comparação disponível)"}
        </span>
      )}{" "}
      {r.posicao_na_execucao != null && <span className="chip" title="Posição desta página na ordem original da execução">posição {r.posicao_na_execucao}</span>}{" "}
      {r.aviso_trecho && <div className="aviso atencao" role="note">{r.aviso_trecho}</div>}
      <span className={`chip${classe === "excluido" ? " perigo" : classe === "pendente" ? "" : " acento"}`}>{cat?.classes[r.classificacao.classe] ?? r.classificacao.rotulo}</span>
      <div className="texto-documental margem-topo"><PreviaTrecho segs={r.trecho}><Trecho segs={r.trecho} /></PreviaTrecho></div>
      <div className="grupo-botoes pequeno">
        {r.contexto && r.contexto.length > 0 && <button className="link pequeno" aria-expanded={contexto} onClick={() => setContexto((c) => !c)}>{contexto ? "Menos contexto" : "Mais contexto"}</button>}
        <a className="link pequeno" href={link}><ExternalLink aria-hidden size={12} /> Abrir no PDF</a>
        <BotaoCopiar segs={r.trecho} />
        <button className="link pequeno" onClick={() => aoDerivar(r)}>Usar este resultado…</button>
      </div>
      {contexto && <p className="texto-pagina">…<Trecho segs={r.contexto} />…</p>}
      <div className="linha-campos margem-topo">
        <label className="campo"><span>Classificação do pesquisador</span>
          <select className="entrada" aria-label={`Classificação da página ${r.pagina}`} value={classe} onChange={(e) => setClasse(e.target.value)}>
            {Object.entries(cat?.classes ?? {}).map(([k, rot]) => <option key={k} value={k}>{rot}</option>)}
          </select>
        </label>
        {classe === "excluido" && <label className="campo"><span>Justificativa da exclusão (obrigatória)</span><input aria-label="Justificativa da exclusão" value={justificativa} onChange={(e) => setJustificativa(e.target.value)} /></label>}
        <label className="campo"><span>Comentário</span><input aria-label="Comentário do pesquisador" value={nota} onChange={(e) => setNota(e.target.value)} /></label>
      </div>
      {pendente && <button className="botao pequeno" disabled={classe === "excluido" && !justificativa.trim()} onClick={() => { void registrar(); }}>Registrar classificação</button>}
    </li>
  );
}

type GrupoComparacao = "so_a" | "so_b" | "ambas";
interface RespostaComparacao {
  a: ExecucaoBusca; b: ExecucaoBusca; aviso: string;
  paginas: { ambas: number; so_a: number; so_b: number };
  documentos: { ambas: number; so_a: number; so_b: number };
  totais: { paginas_a: number; paginas_b: number; documentos_a: number; documentos_b: number };
  documentos_com_paginas: { ambas: number; so_a: number; so_b: number };
  diferencas: { campo: string; a: unknown; b: unknown; grupo?: string; tipo?: "configuracao" | "corpus" | "diagnostico"; indisponivel?: boolean }[];
}
const GRUPOS_DIF: [string, string, string | null][] = [
  ["configuracao", "Configuração da estratégia e do mecanismo", null],
  ["corpus", "Corpus e cobertura", "O corpus ou a cobertura mudou entre as execuções: parte da diferença nos resultados pode vir dos documentos disponíveis, e não da estratégia."],
  ["diagnostico", "Diagnóstico registrado", "Descreve o que cada execução devolveu; não indica qual é melhor."],
];
interface DocComparado { documento_id: string; titulo: string | null; total_paginas: number; paginas: { pagina: number; posicao_a: number | null; posicao_b: number | null }[] }
const ROTULO_GRUPO: Record<GrupoComparacao, string> = { so_a: "Só na execução A", so_b: "Só na execução B", ambas: "Nas duas execuções" };
const POR_PAGINA_COMPARACAO = 20;
const valorDif = (v: unknown) => v == null || v === "" ? "—" : String(v);

function Comparacao({ iid, a, b }: { iid: string; a: string; b: string }) {
  const { avisarErro } = useEpisteme();
  const [c, setC] = useState<RespostaComparacao | null>(null);
  const [grupo, setGrupo] = useState<GrupoComparacao>("so_a");
  useEffect(() => { setC(null); api.get<RespostaComparacao>(`/api/investigacoes/${iid}/comparar?a=${a}&b=${b}&listas=false`).then(setC).catch(avisarErro); }, [iid, a, b, avisarErro]);
  if (!c) return <p className="subtitulo margem-topo">Comparando…</p>;
  const n = { so_a: c.paginas.so_a, so_b: c.paginas.so_b, ambas: c.paginas.ambas };
  const nd = c.documentos_com_paginas;
  return (
    <section className="cartao margem-topo comparacao" aria-label="Comparação entre execuções">
      <h3>Comparação entre execuções</h3>
      <dl className="propriedades grade-propriedades">
        <dt>A (selecionada)</dt><dd>{rotuloExecucao(c.a)}</dd>
        <dt>B (comparada)</dt><dd>{rotuloExecucao(c.b)}</dd>
      </dl>
      <table className="tabela-resumo margem-topo">
        <thead><tr><th></th><th scope="col">Páginas</th><th scope="col">Documentos com essas páginas</th></tr></thead>
        <tbody>
          <tr><th scope="row">Nas duas</th><td>{c.paginas.ambas}</td><td>{nd.ambas}</td></tr>
          <tr><th scope="row">Só em A</th><td>{c.paginas.so_a}</td><td>{nd.so_a}</td></tr>
          <tr><th scope="row">Só em B</th><td>{c.paginas.so_b}</td><td>{nd.so_b}</td></tr>
          <tr><th scope="row">Total</th><td>A: {c.totais.paginas_a} · B: {c.totais.paginas_b}</td><td>A: {c.totais.documentos_a} · B: {c.totais.documentos_b} (documentos inteiros só em A: {c.documentos.so_a}; só em B: {c.documentos.so_b})</td></tr>
        </tbody>
      </table>
      <p className="subtitulo">{c.aviso}</p>
      {c.diferencas.length > 0 ? (
        <details className="margem-topo" open>
          <summary>Diferenças entre os registros das execuções ({c.diferencas.length})</summary>
          {GRUPOS_DIF.map(([tipo, titulo, nota]) => {
            const ds = c.diferencas.filter((d) => (d.tipo ?? "configuracao") === tipo);
            if (!ds.length) return null;
            return (
              <div key={tipo} className="margem-topo">
                <h4 className="subtitulo-secao">{titulo} ({ds.length})</h4>
                {nota && <p className="aviso atencao" role="note">{nota}</p>}
                <table className="tabela-resumo"><thead><tr><th scope="col">Item</th><th scope="col">Execução A</th><th scope="col">Execução B</th></tr></thead>
                  <tbody>{ds.map((d) => <tr key={`${d.grupo}-${d.campo}`}><th scope="row">{d.campo}{d.grupo && <span className="subtitulo"> · {d.grupo}</span>}</th><td className="quebra">{valorDif(d.a)}</td><td className="quebra">{valorDif(d.b)}</td></tr>)}</tbody></table>
              </div>
            );
          })}
          {c.diferencas.some((d) => d.indisponivel) && <p className="subtitulo">“não registrado nesta execução” indica campo que a versão que gravou a execução não registrava; não significa que o valor era diferente.</p>}
        </details>
      ) : <p className="subtitulo">As duas execuções têm os mesmos parâmetros registrados e o mesmo corpus.</p>}
      <div className="alternador margem-topo" role="tablist" aria-label="Grupo da comparação">
        {(Object.keys(ROTULO_GRUPO) as GrupoComparacao[]).map((g) => <button key={g} role="tab" aria-selected={grupo === g} className={`chip alternavel${grupo === g ? " marcado" : ""}`} onClick={() => setGrupo(g)}>{ROTULO_GRUPO[g]} ({n[g]} pág., {nd[g]} doc.)</button>)}
      </div>
      <GrupoComparado iid={iid} a={a} b={b} grupo={grupo} key={`${a}-${b}-${grupo}`} />
    </section>
  );
}

function GrupoComparado({ iid, a, b, grupo }: { iid: string; a: string; b: string; grupo: GrupoComparacao }) {
  const { avisarErro } = useEpisteme();
  const [desloc, setDesloc] = useState(0);
  const [r, setR] = useState<{ total_paginas: number; total_documentos: number; documentos: DocComparado[] } | null>(null);
  useEffect(() => {
    api.get<typeof r>(`/api/investigacoes/${iid}/comparar/grupo?a=${a}&b=${b}&grupo=${grupo}&limite=${POR_PAGINA_COMPARACAO}&deslocamento=${desloc}`).then(setR).catch(avisarErro);
  }, [iid, a, b, grupo, desloc, avisarErro]);
  if (!r) return <p className="subtitulo">Carregando…</p>;
  if (r.total_paginas === 0) return <p className="estado-vazio-curto" role="status">{grupo === "ambas" ? "Nenhuma página é comum às duas execuções." : `Nenhuma página aparece ${grupo === "so_a" ? "só na execução A" : "só na execução B"}: ${grupo === "so_a" ? "tudo o que A encontrou também está em B" : "tudo o que B encontrou também está em A"}.`}</p>;
  return (
    <>
      <p className="subtitulo">{r.total_paginas} página(s) em {r.total_documentos} documento(s), na ordem de relevância da execução {grupo === "so_b" ? "B" : "A"}.</p>
      <Paginacao total={r.total_documentos} desloc={desloc} limite={POR_PAGINA_COMPARACAO} unidade="documento(s)" aoMudar={setDesloc} />
      <ul className="lista-comparacao">
        {r.documentos.map((d) => (
          <li key={d.documento_id}>
            <details>
              <summary><span className="titulo-longo" title={d.titulo ?? undefined}>{d.titulo ?? "(sem título)"}</span> <span className="chip">{d.total_paginas} página(s)</span></summary>
              <ul className="linha-chips margem-topo">
                {d.paginas.map((p) => <li key={p.pagina}><a className="chip" href={linkDocumento(d.documento_id, p.pagina)} title={`Abrir no PDF. Posição na execução A: ${p.posicao_a ?? "—"}; na B: ${p.posicao_b ?? "—"}`}>pág. física {p.pagina}</a></li>)}
              </ul>
            </details>
          </li>
        ))}
      </ul>
      <Paginacao total={r.total_documentos} desloc={desloc} limite={POR_PAGINA_COMPARACAO} unidade="documento(s)" aoMudar={setDesloc} />
    </>
  );
}

// ------------------------------------------------------------------ registros derivados
type Destino = "anotacao" | "fichamento_novo" | "fichamento" | "definicao" | "evidencia" | "celula" | "destaque";
const DESTINOS: Record<Destino, string> = {
  anotacao: "Anotação na página", fichamento_novo: "Novo fichamento", fichamento: "Item em fichamento existente",
  definicao: "Definição no banco de conceitos", evidencia: "Evidência no banco de argumentos", celula: "Fonte em célula de matriz",
  destaque: "Vincular destaque já feito no visualizador",
};

function ModalDerivar({ inv, r, aoFechar }: { inv: Investigacao; r: ResultadoInv; aoFechar: () => void }) {
  const { avisar, avisarErro } = useEpisteme();
  const [destino, setDestino] = useState<Destino>("fichamento_novo");
  const [trecho, setTrecho] = useState(r.trecho_sugerido ?? "");
  const [editorial, setEditorial] = useState("");
  const [texto, setTexto] = useState("");
  const [tipoItem, setTipoItem] = useState("citacao_direta");
  const [relacao, setRelacao] = useState("favoravel");
  const [alvo, setAlvo] = useState("");
  const [coluna, setColuna] = useState("");
  const [opcoes, setOpcoes] = useState<{ id: string; nome: string }[]>([]);
  const [matriz, setMatriz] = useState<Matriz | null>(null);
  const [salvando, setSalvando] = useState(false);
  useEffect(() => {
    setAlvo(""); setOpcoes([]); setMatriz(null);
    const pid = inv.projeto_id;
    const carregar: Partial<Record<Destino, () => Promise<{ id: string; nome: string }[]>>> = {
      fichamento: () => api.get<ResumoFichamento[]>(`/api/fichamentos?projeto_id=${pid}`).then((l) => l.map((f) => ({ id: f.id, nome: f.titulo }))),
      definicao: () => api.get<Conceito[]>(`/api/projetos/${pid}/conceitos`).then((l) => l.map((c) => ({ id: c.id, nome: c.nome }))),
      evidencia: () => api.get<Argumento[]>(`/api/projetos/${pid}/argumentos`).then((l) => l.map((a) => ({ id: a.id, nome: a.enunciado }))),
      celula: () => api.get<Matriz[]>(`/api/projetos/${pid}/matrizes`).then((l) => l.map((m) => ({ id: m.id, nome: m.titulo }))),
      destaque: () => api.get<{ id: string; pagina: number; trecho: string }[]>(`/api/documentos/${r.documento_id}/destaques?projeto_id=${pid}`)
        .then((l) => l.filter((h) => h.pagina === r.pagina).map((h) => ({ id: h.id, nome: h.trecho || "(destaque sem texto)" }))),
    };
    carregar[destino]?.().then(setOpcoes).catch(avisarErro);
  }, [destino, inv.projeto_id, r.documento_id, r.pagina, avisarErro]);
  useEffect(() => {
    if (destino !== "celula" || !alvo) { setMatriz(null); return; }
    api.get<Matriz>(`/api/matrizes/${alvo}`).then((m) => { setMatriz(m); setColuna(m.colunas.find((c) => c.tipo !== "documento")?.id ?? ""); }).catch(avisarErro);
  }, [destino, alvo, avisarErro]);
  const fonte = { documento_id: r.documento_id, pagina: r.pagina, trecho: trecho.trim(), pagina_editorial: editorial.trim() || null };
  const vincular = (tipo: string, registro_id: string) => api.post(`/api/investigacoes/${inv.id}/vinculos`, r.id
    ? { tipo, registro_id, resultado_id: r.id }
    : { tipo, registro_id, execucao_id: r.execucao_id, documento_id: r.documento_id, pagina: r.pagina });
  const novoId = <T extends { id: string }>(antes: T[], depois: T[]) => depois.find((d) => !antes.some((a) => a.id === d.id))?.id;
  const salvar = async () => {
    setSalvando(true);
    try {
      if (destino === "anotacao") {
        const a = await api.post<{ id: string }>(`/api/documentos/${r.documento_id}/anotacoes`, { pagina: r.pagina, texto, projeto_id: inv.projeto_id });
        await vincular("anotacao", a.id);
      } else if (destino === "fichamento_novo") {
        const f = await api.post<Fichamento>("/api/fichamentos", { projeto_id: inv.projeto_id, modalidade: "citacoes", documento_id: r.documento_id,
          trechos: [{ tipo: tipoItem, texto: tipoItem === "citacao_direta" ? "" : texto, fonte }] });
        await vincular("fichamento_trecho", f.trechos[0].id);
      } else if (destino === "fichamento") {
        const antes = await api.get<Fichamento>(`/api/fichamentos/${alvo}`);
        const f = await api.post<Fichamento>(`/api/fichamentos/${alvo}/trechos`, { tipo: tipoItem, texto: tipoItem === "citacao_direta" ? "" : texto, fonte });
        const nid = novoId(antes.trechos, f.trechos); if (nid) await vincular("fichamento_trecho", nid);
      } else if (destino === "definicao") {
        const antes = await api.get<Conceito>(`/api/conceitos/${alvo}`);
        const c = await api.post<Conceito>(`/api/conceitos/${alvo}/definicoes`, { natureza: tipoItem === "citacao_direta" ? "citacao_direta" : "parafrase", texto: tipoItem === "citacao_direta" ? trecho : texto, fonte });
        const nid = novoId(antes.definicoes, c.definicoes); if (nid) await vincular("definicao", nid);
      } else if (destino === "evidencia") {
        const plano = (a: Argumento) => Object.values(a.evidencias).flat();
        const antes = await api.get<Argumento>(`/api/argumentos/${alvo}`);
        const a = await api.post<Argumento>(`/api/argumentos/${alvo}/evidencias`, { relacao, fonte, nota: texto || null });
        const nid = novoId(plano(antes), plano(a)); if (nid) await vincular("evidencia", nid);
      } else if (destino === "celula" && matriz) {
        let m = matriz;
        let linha = m.linhas.find((l) => l.documento_id === r.documento_id);
        if (!linha) { m = await api.post<Matriz>(`/api/matrizes/${m.id}/linhas`, { documento_id: r.documento_id }); linha = m.linhas.find((l) => l.documento_id === r.documento_id); }
        if (!linha) throw new Error("Não foi possível criar a linha do documento na matriz.");
        m = await api.post<Matriz>(`/api/matrizes/linhas/${linha.id}/celulas/${coluna}/fontes`, { fonte, nota: texto || null });
        const cel = m.linhas.find((l) => l.id === linha!.id)?.celulas[coluna];
        if (cel) await vincular("celula", cel.id);
      } else if (destino === "destaque") {
        await vincular("destaque", alvo);
      }
      avisar("Registro criado e vinculado à investigação (com a estratégia e a execução de origem).");
      aoFechar();
    } catch (e) { avisarErro(e); } finally { setSalvando(false); }
  };
  const precisaAlvo = ["fichamento", "definicao", "evidencia", "celula", "destaque"].includes(destino);
  const usaTrecho = destino !== "anotacao" && destino !== "destaque";
  const direta = (destino === "fichamento_novo" || destino === "fichamento" || destino === "definicao") && tipoItem === "citacao_direta";
  const podeSalvar = !salvando && (!precisaAlvo || !!alvo) && (destino !== "celula" || !!coluna)
    && (destino !== "anotacao" || !!texto.trim()) && (!direta || !!trecho.trim()) && (!usaTrecho || direta || destino === "evidencia" || destino === "celula" || !!texto.trim());
  return (
    <Modal titulo="Usar este resultado" aoFechar={aoFechar} largo>
      <div className="resumo-destino">
        <strong>{r.titulo ?? r.documento_id}</strong> · página física {r.pagina}
        <div className="subtitulo">A fonte é registrada pelo componente comum de fontes: documento, página e trecho vêm do resultado, sem redigitar. O trecho é conferido automaticamente com o texto do documento; citações diretas seguem as regras de integridade.</div>
      </div>
      <div className="grade-form margem-topo">
        <label className="campo"><span>Criar</span>
          <select className="entrada" value={destino} onChange={(e) => setDestino(e.target.value as Destino)}>
            {Object.entries(DESTINOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        {destino === "destaque" && <p className="subtitulo">Destaques são feitos sobre o PDF. <a href={linkDocumento(r.documento_id, r.pagina, r.trecho_sugerido ?? undefined)}>Abra a página no visualizador</a>, crie o destaque e volte aqui para vinculá-lo.</p>}
        {precisaAlvo && (
          <label className="campo"><span>{destino === "fichamento" ? "Fichamento" : destino === "definicao" ? "Conceito" : destino === "evidencia" ? "Argumento" : destino === "celula" ? "Matriz" : "Destaque desta página"}</span>
            <select className="entrada" value={alvo} onChange={(e) => setAlvo(e.target.value)}>
              <option value="">{opcoes.length ? "(escolha)" : "(nenhum disponível neste projeto)"}</option>
              {opcoes.map((o) => <option key={o.id} value={o.id}>{o.nome.length > 100 ? o.nome.slice(0, 99) + "…" : o.nome}</option>)}
            </select>
          </label>
        )}
        {destino === "celula" && matriz && (
          <label className="campo"><span>Coluna</span>
            <select className="entrada" value={coluna} onChange={(e) => setColuna(e.target.value)}>
              {matriz.colunas.filter((c) => c.tipo !== "documento").map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
            </select>
          </label>
        )}
        {(destino === "fichamento_novo" || destino === "fichamento" || destino === "definicao") && (
          <label className="campo"><span>Natureza</span>
            <select className="entrada" value={tipoItem} onChange={(e) => setTipoItem(e.target.value)}>
              {Object.entries(ROTULOS_TRECHO).filter(([k]) => destino !== "definicao" || k === "citacao_direta" || k === "parafrase").map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        )}
        {destino === "evidencia" && (
          <label className="campo"><span>Relação com o argumento</span>
            <select className="entrada" value={relacao} onChange={(e) => setRelacao(e.target.value)}>
              <option value="favoravel">Favorável</option><option value="contraria">Contrária</option><option value="contextual">Contextual</option><option value="limitadora">Limitadora</option>
            </select>
          </label>
        )}
        {usaTrecho && (
          <div className="texto-documental">
            <div className="rotulo-natureza">Trecho do documento</div>
            <textarea aria-label="Trecho do documento" rows={3} value={trecho} onChange={(e) => setTrecho(e.target.value)} />
            <label className="campo"><span>Página editorial confirmada para o trecho (opcional)</span><input value={editorial} onChange={(e) => setEditorial(e.target.value)} placeholder="ex.: 45" /></label>
          </div>
        )}
        {!direta && destino !== "destaque" && (
          <div className="texto-pesquisador">
            <div className="rotulo-natureza">Texto do pesquisador</div>
            <textarea aria-label="Texto do pesquisador" rows={3} value={texto} onChange={(e) => setTexto(e.target.value)}
              placeholder={destino === "anotacao" ? "Anotação" : destino === "evidencia" || destino === "celula" ? "Nota (opcional)" : "Paráfrase, síntese ou comentário"} />
          </div>
        )}
      </div>
      <div className="acoes margem-topo">
        <button className="botao" onClick={aoFechar}>Cancelar</button>
        <button className="botao primario" disabled={!podeSalvar} onClick={() => { void salvar(); }}>{destino === "destaque" ? "Vincular" : "Criar e vincular"}</button>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ área de trabalho
interface Area {
  investigacao: Investigacao; selecionados: ResultadoInv[]; excluidos: ResultadoInv[];
  vinculos: Record<"fichamentos" | "conceitos" | "argumentos" | "matrizes" | "destaques_anotacoes", VinculoInv[]>;
  notas: NotaInv[]; contagem_classes: Record<string, number>; aviso_contagens: string;
}
const GRUPOS_VINCULO: { id: keyof Area["vinculos"]; rotulo: string }[] = [
  { id: "fichamentos", rotulo: "Fichamentos" }, { id: "conceitos", rotulo: "Conceitos" }, { id: "argumentos", rotulo: "Argumentos" },
  { id: "matrizes", rotulo: "Matrizes" }, { id: "destaques_anotacoes", rotulo: "Destaques e anotações" },
];

function linkVinculo(v: VinculoInv): string | null {
  const g = v.registro ?? {};
  if (g.fichamento_id) return `#/fichamentos/${g.fichamento_id}`;
  if (g.conceito_id) return "#/evidencias/conceitos";
  if (g.argumento_id) return "#/evidencias/argumentos";
  if (g.matriz_id) return `#/evidencias/matrizes/${g.matriz_id}`;
  if (v.documento_id) return linkDocumento(v.documento_id, v.pagina ?? undefined);
  return null;
}

function AreaTrabalho({ inv }: { inv: Investigacao }) {
  const { avisarErro, confirmar } = useEpisteme();
  const cat = useCatalogo();
  const [a, setA] = useState<Area | null>(null);
  const [tipo, setTipo] = useState("duvida");
  const [texto, setTexto] = useState("");
  const carregar = useCallback(() => { api.get<Area>(`/api/investigacoes/${inv.id}/area`).then(setA).catch(avisarErro); }, [inv.id, avisarErro]);
  useEffect(carregar, [carregar]);
  const porTipo = useMemo(() => {
    const m: Record<string, NotaInv[]> = {};
    for (const n of a?.notas ?? []) (m[n.tipo] ??= []).push(n);
    return m;
  }, [a]);
  if (!a) return <p className="subtitulo">Carregando…</p>;
  return (
    <div className="duas-colunas">
      <div>
        <section className="cartao">
          <div className="rotulo-natureza">Texto do pesquisador</div>
          <h2 style={{ marginTop: 4 }}>{inv.questao || "Questão de pesquisa ainda não registrada"}</h2>
          {inv.objetivo && <p><strong>Objetivo:</strong> {inv.objetivo}</p>}
          {inv.hipoteses && <p><strong>Hipóteses (não verificadas pelo sistema):</strong> {inv.hipoteses}</p>}
          <p className="subtitulo">Estratégias: {(inv.estrategias ?? []).map((e) => e.nome).join(", ") || "nenhuma"}.</p>
        </section>
        <section className="cartao secao">
          <h3>Resultados selecionados</h3>
          <p className="subtitulo">{Object.entries(a.contagem_classes).map(([k, n]) => `${cat?.classes[k] ?? k}: ${n}`).join(" · ") || "Nenhuma classificação registrada"}. {a.aviso_contagens}</p>
          {a.selecionados.length === 0 ? <p className="subtitulo">Classifique resultados como relevantes, contextuais ou para aprofundamento.</p> : (
            <ul className="resultados-busca">
              {a.selecionados.map((r) => (
                <li key={`${r.documento_id}-${r.pagina}`}>
                  <a className="resultado-titulo" href={linkDocumento(r.documento_id, r.pagina)}>{r.titulo ?? r.documento_id}</a>
                  <span className="chip">pág. física {r.pagina}</span> <span className="chip acento">{r.classificacao.rotulo}</span>
                  {r.trecho && <div className="texto-documental margem-topo"><Trecho segs={r.trecho} /></div>}
                  {r.classificacao.nota && <div className="texto-pesquisador margem-topo">{r.classificacao.nota}</div>}
                </li>
              ))}
            </ul>
          )}
          {a.excluidos.length > 0 && (
            <details className="margem-topo"><summary>Excluídos ({a.excluidos.length}) e justificativas</summary>
              <ul className="lista-compacta">{a.excluidos.map((r) => <li key={`${r.documento_id}-${r.pagina}`}>{r.titulo ?? r.documento_id}, pág. física {r.pagina}: {r.classificacao.justificativa}</li>)}</ul>
            </details>
          )}
        </section>
        <section className="cartao secao">
          <h3>Registros vinculados</h3>
          {GRUPOS_VINCULO.map((g) => a.vinculos[g.id].length > 0 && (
            <div key={g.id}>
              <span className="rotulo-natureza">{g.rotulo}</span>
              <ul className="lista-compacta">
                {a.vinculos[g.id].map((v) => {
                  const l = linkVinculo(v);
                  return (
                    <li key={v.id}>
                      {l ? <a href={l}>{v.registro?.titulo ?? v.tipo}</a> : (v.registro?.titulo ?? "(registro removido)")}
                      {v.pagina && <span className="subtitulo"> · pág. física {v.pagina}</span>}
                      <button className="botao-icone" aria-label="Desvincular" title="Desvincular (o registro não é apagado)" onClick={async () => {
                        if (!await confirmar({ titulo: "Desvincular?", mensagem: "O registro continua no seu módulo; só o vínculo com a investigação é removido.", rotuloConfirmar: "Desvincular" })) return;
                        try { await api.del(`/api/investigacoes/vinculos/${v.id}`); carregar(); } catch (e) { avisarErro(e); }
                      }}><Trash2 aria-hidden size={13} /></button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
          {GRUPOS_VINCULO.every((g) => a.vinculos[g.id].length === 0) && <p className="subtitulo">Use “Usar este resultado…” na aba Resultados para criar fichamentos, definições, evidências ou fontes de matriz a partir de um resultado.</p>}
        </section>
      </div>
      <div>
        <section className="cartao">
          <h3>Notas, dúvidas e contrapontos</h3>
          <p className="subtitulo">Registre também contradições, lacunas e interpretações alternativas: elas fazem parte da investigação.</p>
          <div className="grade-form">
            <select className="entrada" aria-label="Tipo de nota" value={tipo} onChange={(e) => setTipo(e.target.value)}>
              {Object.entries(cat?.tipos_nota ?? {}).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <textarea aria-label="Texto da nota" rows={3} value={texto} onChange={(e) => setTexto(e.target.value)} />
            <button className="botao" disabled={!texto.trim()} onClick={async () => {
              try { await api.post(`/api/investigacoes/${inv.id}/notas`, { tipo, texto }); setTexto(""); carregar(); } catch (e) { avisarErro(e); }
            }}><Plus aria-hidden size={14} /> Adicionar nota</button>
          </div>
          {Object.entries(porTipo).map(([t, ns]) => (
            <div key={t} className="margem-topo">
              <span className="rotulo-natureza">{cat?.tipos_nota[t] ?? t}</span>
              <ul className="lista-compacta" style={{ listStyle: "none", paddingLeft: 0 }}>
                {ns.map((n) => (
                  <li key={n.id} className="texto-pesquisador" style={{ marginBottom: 6, opacity: n.resolvida ? 0.6 : 1 }}>
                    {n.texto}
                    <div className="grupo-botoes pequeno">
                      {(t === "duvida" || t === "pendencia") && <label className="caixa"><input type="checkbox" checked={n.resolvida} onChange={async (e) => {
                        try { await api.put(`/api/investigacoes/notas/${n.id}`, { resolvida: e.target.checked }); carregar(); } catch (err) { avisarErro(err); }
                      }} /> resolvida</label>}
                      <button className="link pequeno" onClick={async () => { try { await api.del(`/api/investigacoes/notas/${n.id}`); carregar(); } catch (err) { avisarErro(err); } }}>Excluir</button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ histórico
interface Versoes { versao_atual: number; versoes: { versao: number; motivo: string | null; criado_em: string; dados: Record<string, unknown> }[] }

function Historico({ inv, aoAbrir }: { inv: Investigacao; aoAbrir: (xid: string) => void }) {
  const { avisar, avisarErro } = useEpisteme();
  const [execs, setExecs] = useState<ExecucaoBusca[] | null>(null);
  const [versoes, setVersoes] = useState<Versoes | null>(null);
  const carregar = useCallback(() => {
    api.get<ExecucaoBusca[]>(`/api/investigacoes/${inv.id}/execucoes`).then(setExecs).catch(avisarErro);
    api.get<Versoes>(`/api/investigacoes/${inv.id}/versoes`).then(setVersoes).catch(avisarErro);
  }, [inv.id, avisarErro]);
  useEffect(carregar, [carregar]);
  return (
    <>
      <section className="cartao">
        <h3><History aria-hidden size={16} /> Execuções registradas</h3>
        <p className="subtitulo">Registros imutáveis. Reexecutar usa a mesma expressão e a mesma definição de escopo daquela execução e cria um registro novo; o anterior não muda.</p>
        {execs === null ? <p className="subtitulo">Carregando…</p> : execs.length === 0 ? <p className="subtitulo">Nenhuma execução.</p> : (
          <table className="tabela">
            <thead><tr><th>Data</th><th>Estratégia</th><th>Expressão</th><th>Escopo</th><th>Resultados</th><th>Corpus</th><th /></tr></thead>
            <tbody>
              {execs.map((x) => (
                <tr key={x.id} style={{ cursor: "default" }}>
                  <td>{formatarData(x.criado_em)}{x.reexecucao_de && <span className="chip">reexecução</span>}</td>
                  <td>{x.estrategia_nome} (v{x.estrategia_versao}){!x.estrategia_id && <span className="chip" title="A estratégia foi excluída; o registro permanece">excluída</span>}</td>
                  <td className="mono">{x.expressao}</td>
                  <td>{x.escopo_texto}</td>
                  <td>{x.total_paginas} pág. / {x.total_documentos} doc.{x.aviso_cobertura && <span className="chip atencao" title={x.aviso_cobertura}>corpus parcial</span>}</td>
                  <td className="mono" title={x.corpus?.assinatura}>{x.corpus?.assinatura.slice(0, 10)}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="botao discreto" onClick={() => aoAbrir(x.id)}>Abrir</button>
                    <button className="botao discreto" onClick={async () => {
                      try { const n = await api.post<ExecucaoBusca>(`/api/execucoes/${x.id}/reexecutar`); avisar(`Reexecução registrada: ${n.total_paginas} página(s).`); carregar(); } catch (e) { avisarErro(e); }
                    }}><RotateCcw aria-hidden size={13} /> Reexecutar</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <section className="cartao secao">
        <h3>Versões da delimitação</h3>
        {!versoes || versoes.versoes.length === 0 ? <p className="subtitulo">Sem versões anteriores (versão atual: {inv.versao}).</p> : (
          <ul className="lista-compacta">
            {versoes.versoes.map((v) => (
              <li key={v.versao}>Versão {v.versao} · {formatarData(v.criado_em)} · {v.motivo}
                <details><summary>ver dados</summary><pre className="mono" style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(v.dados, null, 2)}</pre></details>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
