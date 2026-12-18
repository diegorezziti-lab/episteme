// Abas Organização, Anotações e Detalhes técnicos do painel de propriedades (UX-009).
import { useCallback, useEffect, useMemo, useState } from "react";
import { CornerDownRight, RefreshCw, X } from "lucide-react";
import { api, formatarData, formatarTamanho } from "../api";
import { PainelOcr } from "./PainelOcr";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import { avisarAgrupadoresAlterados, useAgrupadores } from "../paginas/Biblioteca";
import type { Anotacao, CorDestaque, Destaque, Documento, IndexacaoDetalhe } from "../tipos";
import { colecoesEmOrdem } from "./LateralBiblioteca";
import { SeletorEtiquetas } from "./Etiquetas";
import { rotuloLocalEditorial } from "../util/paginacao";

const NOMES_COR: Record<string, string> = { amarelo: "Amarelo", verde: "Verde", azul: "Azul", rosa: "Rosa" };

/** Caminho completo de uma coleção (Superior › Inferior) para não confundir homônimos visuais. */
function caminho(id: string, porId: Map<string, { nome: string; pai_id?: string | null }>): string {
  const partes: string[] = [];
  let atual = porId.get(id);
  let guarda = 0;
  while (atual && guarda++ < 50) {
    partes.unshift(atual.nome);
    atual = atual.pai_id ? porId.get(atual.pai_id) : undefined;
  }
  return partes.join(" › ");
}

export function AbaOrganizacao({ documento, aoMudar }: { documento: Documento; aoMudar: () => Promise<void> }) {
  const { avisarErro } = useEpisteme();
  const { colecoes, etiquetas } = useAgrupadores();
  const [nova, setNova] = useState("");
  const porId = useMemo(() => new Map(colecoes.map((c) => [c.id, c])), [colecoes]);

  const vincular = async (tipo: "colecoes" | "etiquetas", id: string, incluir: boolean) => {
    try {
      if (incluir) await api.put(`/api/${tipo}/${id}/documentos/${documento.id}`);
      else await api.del(`/api/${tipo}/${id}/documentos/${documento.id}`);
      await aoMudar();
      avisarAgrupadoresAlterados();
    } catch (e) { avisarErro(e); }
  };

  return (
    <div>
      <h4>Coleções</h4>
      {documento.colecoes.length === 0 ? <p className="subtitulo">Este documento não está em nenhuma coleção.</p> : (
        <div className="linha-chips">
          {documento.colecoes.map((id) => (
            <span key={id} className="chip acento">
              {caminho(id, porId) || "(coleção)"}
              <button className="botao-icone" aria-label={`Retirar da coleção ${caminho(id, porId)}`} title="Retirar desta coleção (o documento não é excluído)" onClick={() => void vincular("colecoes", id, false)}><X aria-hidden size={11} /></button>
            </span>
          ))}
        </div>
      )}
      {colecoes.length > 0 ? (
        <div className="grupo-botoes" style={{ marginTop: 8 }}>
          <label htmlFor="adicionar-colecao" className="visualmente-oculto">Adicionar a uma coleção</label>
          <select id="adicionar-colecao" className="entrada" style={{ flex: 1 }} value={nova} onChange={(e) => setNova(e.target.value)}>
            <option value="">Adicionar a uma coleção…</option>
            {colecoesEmOrdem(colecoes).filter(({ c }) => !documento.colecoes.includes(c.id)).map(({ c, nivel }) => (
              <option key={c.id} value={c.id}>{"\u00a0\u00a0".repeat(nivel)}{c.nome}</option>
            ))}
          </select>
          <button className="botao" disabled={!nova} onClick={() => { void vincular("colecoes", nova, true); setNova(""); }}>Adicionar</button>
        </div>
      ) : <p className="subtitulo">Crie coleções na lateral da biblioteca.</p>}

      <h4 className="secao-compacta">Etiquetas</h4>
      <SeletorEtiquetas etiquetas={etiquetas} selecionadas={documento.etiquetas}
        aoAdicionar={(id) => vincular("etiquetas", id, true)} aoRemover={(id) => vincular("etiquetas", id, false)} />
      {documento.projetos.length > 0 && (
        <p className="subtitulo secao-compacta">Vinculado a {documento.projetos.length} projeto(s).</p>
      )}
    </div>
  );
}

interface Marcacoes { destaques: Destaque[]; anotacoes: Anotacao[] }

export function AbaAnotacoes({ documento }: { documento: Documento }) {
  const { avisar, avisarErro, projetoAtivoId, projetos } = useEpisteme();
  const [dados, setDados] = useState<Marcacoes | null>(null);
  const [cores, setCores] = useState<CorDestaque[]>([]);
  const [filtro, setFiltro] = useState("");
  const projeto = projetos.find((p) => p.id === projetoAtivoId) ?? null;

  const carregar = useCallback(() => {
    const q = projeto ? `?projeto_id=${encodeURIComponent(projeto.id)}` : "";
    api.get<Marcacoes>(`/api/documentos/${documento.id}/marcacoes${q}`).then(setDados).catch(avisarErro);
  }, [documento.id, projeto, avisarErro]);
  useEffect(() => { carregar(); }, [carregar]);
  useEffect(() => { api.get<CorDestaque[]>("/api/destaques/cores").then(setCores).catch(() => setCores([])); }, []);

  if (!dados) return <p className="subtitulo">Carregando…</p>;
  const significado = (cor: string) => cores.find((c) => c.cor === cor)?.significado || NOMES_COR[cor] || cor;
  const reutilizados = new Set(dados.destaques.map((h) => h.origem_destaque_id).filter(Boolean) as string[]);
  const anotReutilizadas = new Set(dados.anotacoes.map((a) => a.origem_anotacao_id).filter(Boolean) as string[]);
  const destaques = dados.destaques.filter((h) => !filtro || h.cor === filtro);
  const avulsas = dados.anotacoes.filter((a) => !a.destaque_id);
  const anotDe = (hid: string) => dados.anotacoes.filter((a) => a.destaque_id === hid);

  const reutilizar = async (tipo: "destaques" | "anotacoes", id: string) => {
    if (!projeto) return;
    try {
      await api.post(`/api/${tipo}/${id}/reutilizar`, { projeto_id: projeto.id });
      avisar(`Reutilizado no projeto “${projeto.titulo}”, com vínculo à marcação original da biblioteca.`);
      carregar();
    } catch (e) { avisarErro(e); }
  };

  const escopo = (projetoId: string | null) => projetoId ? <span className="chip">Projeto</span> : <span className="chip acento">Biblioteca</span>;

  return (
    <div>
      <p className="subtitulo">
        Destaques e anotações da biblioteca central{projeto ? ` e do projeto ativo “${projeto.titulo}”` : ""}.
        Nada é compartilhado automaticamente: use “Reutilizar no projeto” para levar uma marcação da biblioteca ao projeto ativo, mantendo o vínculo com a original.
      </p>
      <div className="grupo-botoes" role="group" aria-label="Filtrar por cor">
        <button className="chip alternavel" aria-pressed={!filtro} onClick={() => setFiltro("")}>Todas ({dados.destaques.length})</button>
        {cores.map((c) => {
          const n = dados.destaques.filter((h) => h.cor === c.cor).length;
          return (
            <button key={c.cor} className={`chip alternavel${filtro === c.cor ? " marcado" : ""}`} aria-pressed={filtro === c.cor} onClick={() => setFiltro(filtro === c.cor ? "" : c.cor)}>
              <span className={`amostra cor-${c.cor}`} style={{ width: 10, height: 10 }} aria-hidden /> {significado(c.cor)} ({n})
            </button>
          );
        })}
      </div>
      {destaques.length === 0 && avulsas.length === 0 && <p className="subtitulo secao-compacta">Nenhuma marcação{filtro ? " com esta cor" : ""}.</p>}
      <ul className="lista-destaques secao-compacta">
        {destaques.map((h) => {
          const local = rotuloLocalEditorial(h.local_editorial);
          return (
            <li key={h.id}>
              <div className="cabecalho-destaque">
                <span className={`amostra cor-${h.cor}`} style={{ width: 12, height: 12 }} title={significado(h.cor)} aria-label={`Cor: ${significado(h.cor)}`} />
                <a href={linkDocumento(documento.id, h.pagina)}>Página física {h.pagina}</a>
                {escopo(h.projeto_id)}
              </div>
              <div className="subtitulo">Página editorial: {local.confiavel ? local.texto : <em>{local.texto}</em>}</div>
              <blockquote className="trecho-original">{h.trecho}</blockquote>
              {h.origem_destaque_id && <div className="subtitulo"><CornerDownRight aria-hidden size={12} /> Reutilizado de um destaque da biblioteca central.</div>}
              {anotDe(h.id).map((a) => (
                <div key={a.id} className="anotacao"><div className="rotulo-autoria">Anotação do pesquisador · {formatarData(a.criado_em)}</div><div className="anotacao-texto">{a.texto}</div></div>
              ))}
              {projeto && h.projeto_id === null && (
                reutilizados.has(h.id)
                  ? <span className="chip sucesso">Já reutilizado no projeto ativo</span>
                  : <button className="botao discreto" onClick={() => void reutilizar("destaques", h.id)}>Reutilizar no projeto</button>
              )}
            </li>
          );
        })}
      </ul>
      {avulsas.length > 0 && !filtro && (
        <>
          <h4>Anotações de página</h4>
          <ul className="lista-destaques">
            {avulsas.map((a) => (
              <li key={a.id}>
                <div className="cabecalho-destaque">
                  {a.pagina ? <a href={linkDocumento(documento.id, a.pagina)}>Página física {a.pagina}</a> : <span>Documento</span>}
                  {escopo(a.projeto_id)}
                </div>
                <div className="anotacao-texto">{a.texto}</div>
                {a.origem && (
                  <div className="subtitulo">
                    <CornerDownRight aria-hidden size={12} /> Reutilizada da biblioteca central
                    {a.origem.existe ? (a.origem.texto_original_atual_difere ? " (a original foi alterada depois)" : "") : " (a original foi excluída)"}.
                  </div>
                )}
                {projeto && a.projeto_id === null && (
                  anotReutilizadas.has(a.id)
                    ? <span className="chip sucesso">Já reutilizada no projeto ativo</span>
                    : <button className="botao discreto" onClick={() => void reutilizar("anotacoes", a.id)}>Reutilizar no projeto</button>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

const ROTULOS_SITUACAO: Record<string, string> = {
  concluida: "Concluída: todas as páginas têm texto pesquisável.",
  concluida_com_paginas_sem_texto: "Concluída, com páginas que não puderam ser pesquisadas.",
  em_andamento: "Em andamento.",
  cancelado: "Interrompida.",
  erro: "Falhou.",
  sem_registro: "Ainda não indexado.",
};

function ListaPaginas({ documento, paginas }: { documento: Documento; paginas: number[] }) {
  const [todas, setTodas] = useState(false);
  const vis = todas ? paginas : paginas.slice(0, 30);
  return (
    <div className="lista-paginas">
      {vis.map((n) => <a key={n} className="chip" href={linkDocumento(documento.id, n)} title={`Abrir a página física ${n}`}>{n}</a>)}
      {paginas.length > 30 && <button className="botao discreto" onClick={() => setTodas((v) => !v)}>{todas ? "menos" : `+${paginas.length - 30}`}</button>}
    </div>
  );
}

export function AbaDetalhesTecnicos({ documento, aoMudar }: { documento: Documento; aoMudar: () => Promise<void> }) {
  const { avisar, avisarErro } = useEpisteme();
  const [det, setDet] = useState<IndexacaoDetalhe | null>(null);
  const ix = documento.indexacao;
  useEffect(() => {
    api.get<IndexacaoDetalhe>(`/api/documentos/${documento.id}/indexacao`).then(setDet).catch(() => setDet(null));
  }, [documento.id, ix?.estado, ix?.paginas_processadas]);

  return (
    <div>
      <dl className="propriedades">
        <dt>Tamanho</dt><dd>{formatarTamanho(documento.tamanho)}</dd>
        <dt>SHA-256 (identidade do original)</dt><dd className="mono">{documento.sha256 ?? "—"}</dd>
        <dt>Importado em</dt><dd>{formatarData(documento.criado_em)}</dd>
        <dt>Extração de texto</dt><dd>{ix?.extrator ?? "—"}{ix?.mensagem ? ` · ${ix.mensagem}` : ""}</dd>
      </dl>
      {det && (
        <section className="secao-compacta" aria-labelledby="titulo-indexacao">
          <h4 id="titulo-indexacao">Indexação</h4>
          <p>{ROTULOS_SITUACAO[det.situacao] ?? det.situacao}</p>
          <dl className="propriedades">
            <dt>Páginas</dt>
            <dd>{det.total_paginas ?? "—"} no arquivo · {det.paginas_processadas} processadas · {det.paginas_pesquisaveis} pesquisáveis
              {det.paginas_nao_processadas ? ` · ${det.paginas_nao_processadas} ainda não processadas` : ""}</dd>
            {det.paginas_sem_texto.length > 0 && (<>
              <dt>Sem camada de texto ({det.paginas_sem_texto.length})</dt>
              <dd><ListaPaginas documento={documento} paginas={det.paginas_sem_texto} /></dd>
            </>)}
            {det.paginas_com_problema.length > 0 && (<>
              <dt>Extração duvidosa ({det.paginas_com_problema.length})</dt>
              <dd><ListaPaginas documento={documento} paginas={det.paginas_com_problema} /></dd>
            </>)}
            <dt>Hifenização de fim de linha</dt>
            <dd>{det.hifenizacoes_presumidas} unidas por presunção · {det.hifenizacoes_ambiguas} ambíguas</dd>
          </dl>
          {det.motivos.length > 0 && <ul className="lista-compacta subtitulo">{det.motivos.map((m) => <li key={m}>{m}</li>)}</ul>}
        </section>
      )}
      <PainelOcr documento={documento} aoMudar={aoMudar} />
      <button
        className="botao discreto secao-compacta"
        title="Apaga apenas o texto extraído e extrai de novo. O PDF original não é tocado."
        onClick={() => api.post(`/api/documentos/${documento.id}/reindexar`).then(() => { avisar("Reindexação enfileirada."); void aoMudar(); }).catch(avisarErro)}
      >
        <RefreshCw aria-hidden /> Reindexar texto
      </button>
    </div>
  );
}
