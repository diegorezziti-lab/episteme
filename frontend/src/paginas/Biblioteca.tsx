import { useCallback, useEffect, useRef, useState } from "react";
import { BookOpen, Copy, FolderPlus, FolderMinus, Search, Tag, Trash2, Upload } from "lucide-react";
import { api, ErroApi } from "../api";
import { useEpisteme } from "../contexto";
import { irPara, linkBusca, linkDocumento } from "../rotas";
import { ROTULOS_INDEXACAO, ROTULOS_TIPO_DOCUMENTO, type Agrupador, type Documento, type ResultadoImportacao } from "../tipos";
import { ClassificarLote } from "../componentes/ClassificarLote";
import { GerenciarEtiquetas } from "../componentes/Etiquetas";
import { LateralBiblioteca } from "../componentes/LateralBiblioteca";
import { ImportarDestino, VincularProjetoLote, type DestinoImportacao } from "../componentes/ImportarDestino";

interface Filtros {
  escopo: "todos" | "projeto";
  colecao_id: string;
  etiqueta_id: string;
  autor: string;
  ano: string;
  tipo: string;
  incompletos: boolean;
  somente_diretos: boolean;
  ordem: string;
}

const FILTROS_PADRAO: Filtros = { escopo: "todos", colecao_id: "", etiqueta_id: "", autor: "", ano: "", tipo: "", incompletos: false, somente_diretos: false, ordem: "recentes" };

export function useAgrupadores() {
  const [colecoes, setColecoes] = useState<Agrupador[]>([]);
  const [etiquetas, setEtiquetas] = useState<Agrupador[]>([]);
  const recarregar = useCallback(async () => {
    const [c, e] = await Promise.all([api.get<Agrupador[]>("/api/colecoes"), api.get<Agrupador[]>("/api/etiquetas")]);
    setColecoes(c);
    setEtiquetas(e);
  }, []);
  useEffect(() => {
    void recarregar().catch(() => undefined);
    const ouvir = () => void recarregar().catch(() => undefined);
    window.addEventListener(EVENTO_AGRUPADORES, ouvir);
    return () => window.removeEventListener(EVENTO_AGRUPADORES, ouvir);
  }, [recarregar]);
  return { colecoes, etiquetas, recarregar };
}

/** Avisa todas as telas que coleções ou etiquetas mudaram. */
export const EVENTO_AGRUPADORES = "episteme:agrupadores";
export function avisarAgrupadoresAlterados() {
  window.dispatchEvent(new Event(EVENTO_AGRUPADORES));
}

/** Estado do texto do documento em linguagem clara (INT-004). Página sem texto não é
 * classificada como digitalizada: pode ser também em branco, capa ou ilustração. */
const CLASSE_PESQUISABILIDADE: Record<string, string> = {
  pesquisavel: "chip sucesso", parcial: "chip atencao", requer_ocr: "chip perigo", interrompida: "chip atencao", falha: "chip perigo",
  aguardando: "chip", indexando: "chip", sem_arquivo: "chip",
};

export function SeloIndexacao({ d }: { d: Documento }) {
  const p = d.pesquisabilidade;
  if (p) {
    const total = p.total_paginas ?? d.num_paginas;
    let rotulo = p.rotulo;
    if (p.estado === "indexando" && total) rotulo = `Indexando ${p.paginas_processadas}/${total}`;
    const dica = [
      total != null ? `Páginas: ${total} no total; ${p.paginas_pesquisaveis} pesquisáveis; ${p.paginas_sem_texto} sem texto pesquisável.` : "",
      p.paginas_ocr ? `${p.paginas_ocr} página(s) com texto de OCR (confira citações no original).` : "",
      p.estado === "requer_ocr" ? "Nenhuma página tem camada de texto: o documento não aparece na busca. O OCR local pode ser solicitado na aba técnica do documento." : "",
      p.estado === "parcial" ? "Páginas sem texto (digitalizadas, em branco, capa ou ilustração) não aparecem na busca." : "",
      d.indexacao?.mensagem ?? "",
    ].filter(Boolean).join(" ");
    return (
      <span className={CLASSE_PESQUISABILIDADE[p.estado] ?? "chip"} title={dica || undefined}>
        {rotulo}{(p.estado === "parcial") && total ? ` · ${p.paginas_pesquisaveis}/${total} pág.` : ""}
      </span>
    );
  }
  const ix = d.indexacao;
  if (!ix) return <span className="chip">Não indexado</span>;
  const total = ix.total_paginas ?? d.num_paginas;
  let rotulo = ROTULOS_INDEXACAO[ix.estado] ?? ix.estado;
  let classe = "chip";
  if (ix.estado === "processando" && total) rotulo = `Indexando ${ix.paginas_processadas}/${total}`;
  if (ix.estado === "cancelado") rotulo = total ? `Interrompida em ${ix.paginas_processadas}/${total}` : rotulo;
  if (ix.estado === "concluido") {
    classe = ix.paginas_sem_texto || ix.paginas_problema ? "chip atencao" : "chip sucesso";
    rotulo = ix.paginas_sem_texto ? `Pesquisável · ${ix.paginas_sem_texto} pág. sem texto` : "Pesquisável";
  }
  if (ix.estado === "erro") classe = "chip perigo";
  const dica = [
    ix.mensagem,
    ix.estado === "concluido" ? "Indexação concluída." : ix.estado === "cancelado" ? "As páginas já processadas são pesquisáveis; as demais não." : "",
    ix.paginas_sem_texto ? `${ix.paginas_sem_texto} página(s) sem camada de texto (digitalizada, em branco, capa ou ilustração): não aparecem na busca.` : "",
    ix.paginas_problema ? `${ix.paginas_problema} página(s) com extração duvidosa.` : "",
  ].filter(Boolean).join(" ");
  return <span className={classe} title={dica || undefined}>{rotulo}</span>;
}

export function Biblioteca({ selecionado, aoSelecionar }: { selecionado: Documento | null; aoSelecionar: (d: Documento | null) => void }) {
  const { avisar, avisarErro, confirmar, projetoAtivoId, recarregarProjetos } = useEpisteme();
  const [docs, setDocs] = useState<Documento[] | null>(null);
  const [filtros, setFiltros] = useState<Filtros>(FILTROS_PADRAO);
  const [importando, setImportando] = useState(false);
  const [resultados, setResultados] = useState<ResultadoImportacao[] | null>(null);
  const [texto, setTexto] = useState("");
  const [marcados, setMarcados] = useState<Set<string>>(new Set());
  const [gerenciar, setGerenciar] = useState(false);
  const [lote, setLote] = useState<"adicionar" | "remover" | null>(null);
  const [loteProjeto, setLoteProjeto] = useState<{ acao: "adicionar" | "remover"; docs: string[] } | null>(null);
  const [pendentesImportacao, setPendentesImportacao] = useState<File[] | null>(null);
  const [total, setTotal] = useState<number | null>(null);
  const entrada = useRef<HTMLInputElement>(null);
  const { colecoes, etiquetas, recarregar: recarregarAgrupadores } = useAgrupadores();

  const definir = <K extends keyof Filtros>(k: K, v: Filtros[K]) => setFiltros((f) => ({ ...f, [k]: v }));

  const carregar = useCallback(async () => {
    try {
      const p = new URLSearchParams({ ordem: filtros.ordem });
      if (filtros.escopo === "projeto" && projetoAtivoId) p.set("projeto_id", projetoAtivoId);
      for (const k of ["colecao_id", "etiqueta_id", "autor", "ano", "tipo"] as const) if (filtros[k]) p.set(k, filtros[k]);
      if (filtros.incompletos) p.set("incompletos", "true");
      if (filtros.colecao_id && filtros.somente_diretos) p.set("somente_diretos", "true");
      let lista: Documento[];
      try {
        lista = await api.get<Documento[]>(`/api/documentos?${p}`);
      } catch (e) {
        // BIB-011: filtro por coleção/etiqueta que deixou de existir (ex.: etiqueta incorporada numa unificação)
        if (e instanceof ErroApi && e.status === 404 && (filtros.colecao_id || filtros.etiqueta_id)) {
          avisar("A coleção ou etiqueta filtrada não existe mais (pode ter sido unificada ou excluída). O filtro foi limpo.", "atencao");
          setFiltros((f) => ({ ...f, colecao_id: "", etiqueta_id: "" }));
          return;
        }
        throw e;
      }
      setDocs(lista);
      const semFiltro = filtros.escopo === "todos" && !filtros.colecao_id && !filtros.etiqueta_id && !filtros.autor && !filtros.ano && !filtros.tipo && !filtros.incompletos;
      if (semFiltro) setTotal(lista.length);
    } catch (e) { avisarErro(e); }
  }, [filtros, projetoAtivoId, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  useEffect(() => { if (!projetoAtivoId) definir("escopo", "todos"); }, [projetoAtivoId]);
  // Atualiza o estado de indexação enquanto houver documentos na fila
  const emAndamento = (docs ?? []).some((d) => d.indexacao && ["pendente", "processando"].includes(d.indexacao.estado));
  const interrompidos = (docs ?? []).filter((d) => d.indexacao && ["cancelado", "erro"].includes(d.indexacao.estado)).length;
  useEffect(() => {
    if (!emAndamento) return;
    const t = window.setInterval(() => void carregar(), 2500);
    return () => window.clearInterval(t);
  }, [emAndamento, carregar]);
  // Mantém o painel coerente com a lista (ex.: progresso da indexação)
  useEffect(() => {
    if (!selecionado || !docs) return;
    const atual = docs.find((d) => d.id === selecionado.id);
    if (atual && JSON.stringify(atual) !== JSON.stringify(selecionado)) aoSelecionar(atual);
  }, [docs]); // eslint-disable-line react-hooks/exhaustive-deps
  // Mantém a lista coerente com edições feitas no painel de propriedades
  useEffect(() => {
    if (selecionado) setDocs((ds) => ds?.map((d) => (d.id === selecionado.id ? selecionado : d)) ?? ds);
  }, [selecionado]);

  const escolherArquivos = (arquivos: FileList | null) => {
    if (!arquivos || arquivos.length === 0) return;
    setPendentesImportacao(Array.from(arquivos));
    if (entrada.current) entrada.current.value = "";
  };

  const importar = async (arquivos: File[], destino: DestinoImportacao) => {
    setPendentesImportacao(null);
    const fd = new FormData();
    for (const a of arquivos) fd.append("arquivos", a, a.name);
    if (destino.projeto_id) fd.append("projeto_id", destino.projeto_id);
    if (destino.colecao_id) fd.append("colecoes", destino.colecao_id);
    if (destino.etiqueta_id) fd.append("etiquetas", destino.etiqueta_id);
    setImportando(true);
    setResultados(null);
    try {
      const r = await api.post<{ resultados: ResultadoImportacao[] }>("/api/documentos/importar", fd);
      setResultados(r.resultados);
      const ok = r.resultados.filter((x) => x.status !== "erro").length;
      avisar(`${ok} de ${r.resultados.length} arquivo(s) processado(s). A indexação do texto segue em segundo plano.`, ok === r.resultados.length ? "sucesso" : "atencao");
      await carregar();
      await recarregarProjetos();
    } catch (e) {
      avisarErro(e);
    } finally {
      setImportando(false);
      if (entrada.current) entrada.current.value = "";
    }
  };

  const excluir = async (d: Documento) => {
    const nome = d.metadados.titulo ?? d.nome_original ?? "documento";
    const ok = await confirmar({
      titulo: "Excluir documento da biblioteca?",
      mensagem: `"${nome}" será removido da biblioteca central${d.projetos.length ? ` e de ${d.projetos.length} projeto(s)` : ""}, junto com metadados, texto indexado, destaques e anotações. A cópia guardada pelo Episteme será apagada (o arquivo que você importou, na pasta de origem, não é afetado).`,
      rotuloConfirmar: "Excluir documento",
      perigo: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/documentos/${d.id}?confirmar=true`);
      if (selecionado?.id === d.id) aoSelecionar(null);
      avisar("Documento excluído.");
      await carregar();
      await recarregarProjetos();
    } catch (e) { avisarErro(e); }
  };

  const alternarVinculo = async (d: Documento) => {
    if (!projetoAtivoId) return;
    const vinculado = d.projetos.includes(projetoAtivoId);
    try {
      if (vinculado) await api.del(`/api/projetos/${projetoAtivoId}/documentos/${d.id}`);
      else await api.put(`/api/projetos/${projetoAtivoId}/documentos/${d.id}`);
      avisar(vinculado ? "Removido do projeto ativo." : "Adicionado ao projeto ativo.");
      await carregar();
      await recarregarProjetos();
      const atualizado = await api.get<Documento>(`/api/documentos/${d.id}`);
      if (selecionado?.id === d.id) aoSelecionar(atualizado);
    } catch (e) { if (!(e instanceof ErroApi && e.status === 404)) avisarErro(e); }
  };

  const alternarMarcado = (id: string) =>
    setMarcados((m) => { const n = new Set(m); if (n.has(id)) n.delete(id); else n.add(id); return n; });

  const termo = texto.trim().toLocaleLowerCase("pt-BR");
  const visiveis = (docs ?? []).filter((d) =>
    !termo ||
    [d.metadados.titulo, d.nome_exibicao, d.nome_original, ...(d.metadados.autores ?? []), d.metadados.ano]
      .some((v) => v?.toLocaleLowerCase("pt-BR").includes(termo)),
  );
  const nomeColecao = (id: string) => colecoes.find((c) => c.id === id)?.nome;
  const etiqueta = (id: string) => etiquetas.find((c) => c.id === id);
  const filtrosAtivos = JSON.stringify({ ...filtros, ordem: "", escopo: "", somente_diretos: false }) !== JSON.stringify({ ...FILTROS_PADRAO, ordem: "", escopo: "" });

  const colecaoAtual = colecoes.find((c) => c.id === filtros.colecao_id);
  const etiquetaAtual = etiquetas.find((c) => c.id === filtros.etiqueta_id);
  return (
    <div className="biblioteca-com-lateral">
      <LateralBiblioteca
        colecoes={colecoes} etiquetas={etiquetas} totalDocumentos={total}
        colecaoSelecionada={filtros.colecao_id} etiquetaSelecionada={filtros.etiqueta_id}
        aoSelecionarColecao={(id) => definir("colecao_id", id)} aoSelecionarEtiqueta={(id) => definir("etiqueta_id", id)}
        aoGerenciarEtiquetas={() => setGerenciar(true)}
        aoMudar={() => { avisarAgrupadoresAlterados(); void recarregarAgrupadores(); void carregar(); }}
      />
      <div className="biblioteca-principal">
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Biblioteca{colecaoAtual ? <span className="contexto-titulo"> · {colecaoAtual.nome}</span> : null}{etiquetaAtual ? <span className="contexto-titulo"> · #{etiquetaAtual.nome}</span> : null}</h1>
          <div className="subtitulo">
            Os originais são preservados sem alteração. O texto é extraído para a busca, sem modificar o PDF. O destino de cada importação é escolhido antes de confirmar.
          </div>
        </div>
        <input ref={entrada} id="entrada-pdf" type="file" accept="application/pdf,.pdf" multiple hidden onChange={(e) => escolherArquivos(e.target.files)} />
        <button className="botao primario" onClick={() => entrada.current?.click()} disabled={importando}>
          <Upload aria-hidden /> {importando ? "Importando…" : "Importar PDFs"}
        </button>
      </div>

      <div className="filtros" role="group" aria-label="Filtros da biblioteca">
        <select aria-label="Escopo" className="entrada" value={filtros.escopo} onChange={(e) => definir("escopo", e.target.value as Filtros["escopo"])}>
          <option value="todos">Todos os documentos</option>
          <option value="projeto" disabled={!projetoAtivoId}>Somente do projeto ativo</option>
        </select>
        <select aria-label="Tipo de documento" className="entrada" value={filtros.tipo} onChange={(e) => definir("tipo", e.target.value)}>
          <option value="">Todos os tipos</option>
          {Object.entries(ROTULOS_TIPO_DOCUMENTO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
        <input aria-label="Autor" type="search" placeholder="Autor" value={filtros.autor} onChange={(e) => definir("autor", e.target.value)} style={{ maxWidth: 150 }} />
        <input aria-label="Ano" type="search" placeholder="Ano" value={filtros.ano} onChange={(e) => definir("ano", e.target.value)} style={{ maxWidth: 80 }} />
        <label className="caixa"><input type="checkbox" checked={filtros.incompletos} onChange={(e) => definir("incompletos", e.target.checked)} /> Metadados incompletos</label>
        <select aria-label="Ordenar por" className="entrada" value={filtros.ordem} onChange={(e) => definir("ordem", e.target.value)}>
          <option value="recentes">Mais recentes</option>
          <option value="antigos">Mais antigos</option>
          <option value="titulo">Título (A–Z)</option>
          <option value="autor">Primeiro autor (A–Z)</option>
          <option value="ano">Ano (mais novo)</option>
        </select>
        {filtros.colecao_id && (
          <label className="caixa" title="Por padrão, uma coleção inclui os documentos das subcoleções (cada documento contado uma vez).">
            <input type="checkbox" checked={filtros.somente_diretos} onChange={(e) => definir("somente_diretos", e.target.checked)} /> Somente vinculados diretamente
          </label>
        )}
        {filtrosAtivos && <button className="botao discreto" onClick={() => setFiltros({ ...FILTROS_PADRAO, escopo: filtros.escopo, ordem: filtros.ordem })}>Limpar filtros</button>}
      </div>
      <div className="grupo-botoes" style={{ marginBottom: 12 }}>
        <label htmlFor="filtro-lista" className="visualmente-oculto">Filtrar a lista de documentos por título, autor, ano ou nome de arquivo (não busca no conteúdo)</label>
        <input id="filtro-lista" type="search" style={{ maxWidth: 340 }} value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Filtrar documentos (título, autor, arquivo)" />
        <span className="subtitulo">Filtra só a lista, pelos metadados.</span>
        {texto.trim() && (
          <button className="botao discreto" onClick={() => irPara(linkBusca(texto.trim(), filtros.escopo === "projeto" ? "projeto" : "biblioteca").slice(1))}>
            <Search aria-hidden size={14} /> Buscar “{texto.trim()}” no conteúdo {filtros.escopo === "projeto" ? "do projeto" : "da biblioteca"}
          </button>
        )}
      </div>
      {marcados.size > 0 && (
        <div className="barra-lote" role="toolbar" aria-label="Ações para os documentos selecionados">
          <strong>{marcados.size} selecionado(s)</strong>
          <button className="botao" onClick={() => setLote("adicionar")}><Tag aria-hidden /> Adicionar a coleções / etiquetas</button>
          <button className="botao" onClick={() => setLote("remover")}><FolderMinus aria-hidden /> Remover de coleções / etiquetas</button>
          <button className="botao" onClick={() => setLoteProjeto({ acao: "adicionar", docs: [...marcados] })}><FolderPlus aria-hidden /> Vincular a projeto</button>
          <button className="botao" onClick={() => setLoteProjeto({ acao: "remover", docs: [...marcados] })}><FolderMinus aria-hidden /> Desvincular de projeto</button>
          <button className="botao" onClick={() => irPara(linkBusca("", "documentos", [...marcados]).slice(1))}><Search aria-hidden /> Buscar no conteúdo dos selecionados</button>
          <button className="botao discreto" onClick={() => setMarcados(new Set())}>Limpar seleção</button>
        </div>
      )}

      {(emAndamento || interrompidos > 0) && (
        <div className="aviso informacao linha-status" role="status">
          {emAndamento ? (
            <>
              <span>Extraindo o texto dos PDFs em segundo plano, página por página. Você pode continuar trabalhando.</span>
              <button className="botao" onClick={() => api.post("/api/indexacao/cancelar").then(() => { avisar("Indexação interrompida. O texto já extraído foi mantido."); void carregar(); }).catch(avisarErro)}>Interromper indexação</button>
            </>
          ) : (
            <>
              <span>{interrompidos} documento(s) com indexação interrompida ou com erro. O texto já extraído foi mantido.</span>
              <button className="botao" onClick={() => api.post("/api/indexacao/retomar").then(() => { avisar("Indexação retomada."); void carregar(); }).catch(avisarErro)}>Retomar indexação</button>
            </>
          )}
        </div>
      )}

      {resultados && (
        <div className="aviso informacao" role="status">
          <strong>Resultado da importação</strong>
          <ul style={{ margin: "6px 0 0", paddingLeft: 20 }}>
            {resultados.map((r, i) => (
              <li key={i}>
                {r.nome}: {r.status === "importado" ? `importado (${r.num_paginas} pág.)` : r.status === "duplicado" ? "já existia" : "erro"}
                {r.mensagem ? ` — ${r.mensagem}` : ""}
              </li>
            ))}
          </ul>
          <button className="botao discreto" onClick={() => setResultados(null)}>Fechar</button>
        </div>
      )}

      {docs === null ? (
        <p className="subtitulo">Carregando…</p>
      ) : visiveis.length === 0 ? (
        <div className="estado-vazio">
          <BookOpen aria-hidden />
          <p>{docs.length === 0 && !filtrosAtivos ? "Nenhum documento nesta visualização." : "Nenhum documento corresponde aos filtros."}</p>
          {docs.length === 0 && !filtrosAtivos && <button className="botao primario" onClick={() => entrada.current?.click()}>Importar PDFs</button>}
        </div>
      ) : (
        <table className="tabela densa" aria-label="Documentos">
          <thead>
            <tr><th style={{ width: 28 }}>
              <input type="checkbox" aria-label="Selecionar todos os documentos desta visualização"
                checked={visiveis.length > 0 && visiveis.every((d) => marcados.has(d.id))}
                ref={(el) => { if (el) el.indeterminate = visiveis.some((d) => marcados.has(d.id)) && !visiveis.every((d) => marcados.has(d.id)); }}
                onChange={(e) => setMarcados(e.target.checked ? new Set([...marcados, ...visiveis.map((d) => d.id)]) : new Set([...marcados].filter((id) => !visiveis.some((d) => d.id === id))))} />
            </th><th>Título / arquivo</th><th>Autores</th><th>Ano</th><th>Pág.</th><th>Texto</th><th></th></tr>
          </thead>
          <tbody>
            {visiveis.map((d) => (
              <tr
                key={d.id}
                aria-selected={selecionado?.id === d.id}
                tabIndex={0}
                onClick={() => aoSelecionar(d)}
                onDoubleClick={() => irPara(linkDocumento(d.id).slice(1))}
                onKeyDown={(e) => { if (e.key === "Enter") irPara(linkDocumento(d.id).slice(1)); if (e.key === " ") { e.preventDefault(); aoSelecionar(d); } }}
              >
                <td onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" aria-label={`Selecionar ${d.metadados.titulo ?? d.nome_original ?? "documento"}`} checked={marcados.has(d.id)} onChange={() => alternarMarcado(d.id)} />
                </td>
                <td>
                  {d.metadados.titulo ?? (d.nome_exibicao
                    ? <span title="Sem título aprovado: o nome do arquivo é usado só para exibição e nunca como título.">{d.nome_exibicao} <span className="chip">nome provisório</span></span>
                    : <span className="vazio-campo">(sem título)</span>)}
                  <div className="subtitulo linha-chips">
                    {(d.metadados.titulo || !d.nome_exibicao) && <span>{d.nome_original}</span>}
                    {d.campos_faltantes.length > 0 && <span className="chip atencao" title={`Faltam: ${d.campos_faltantes.join(", ")}`}>Metadados incompletos</span>}
                    {d.sugestoes_pendentes > 0 && <span className="chip acento" title="Sugestões extraídas do arquivo aguardando sua revisão">{d.sugestoes_pendentes} sugestão(ões)</span>}
                    {(d.alertas ?? []).length > 0 && <span className="chip atencao" title={(d.alertas ?? []).join(" ")}>Revisar páginas</span>}
                    {d.possiveis_duplicatas.length > 0 && <span className="chip atencao" title="Mesmo DOI ou ISBN de outro documento. Nada é unido ou apagado automaticamente."><Copy aria-hidden size={11} /> Possível duplicata</span>}
                    {d.colecoes.map((c) => <span key={c} className="chip">{nomeColecao(c)}</span>)}
                    {d.etiquetas.map((id) => { const e = etiqueta(id); return e ? <span key={id} className={`chip etiqueta-${e.cor}`}>{e.nome}</span> : null; })}
                  </div>
                </td>
                <td>{d.metadados.autores?.join("; ") ?? <span className="vazio-campo">—</span>}</td>
                <td>{d.metadados.ano ?? <span className="vazio-campo">—</span>}</td>
                <td>{d.num_paginas ?? "—"}</td>
                <td><SeloIndexacao d={d} /></td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  <a className="botao discreto" href={linkDocumento(d.id)} onClick={(e) => e.stopPropagation()}>Abrir</a>
                  {projetoAtivoId && (
                    <button className="botao discreto" onClick={(e) => { e.stopPropagation(); void alternarVinculo(d); }} title={d.projetos.includes(projetoAtivoId) ? "Remover do projeto ativo (o documento continua na biblioteca)" : "Adicionar ao projeto ativo"}>
                      <FolderPlus aria-hidden /> {d.projetos.includes(projetoAtivoId) ? "Remover do projeto" : "Ao projeto"}
                    </button>
                  )}
                  <button className="botao discreto perigo" aria-label={`Excluir ${d.nome_original ?? "documento"}`} title="Excluir documento" onClick={(e) => { e.stopPropagation(); void excluir(d); }}>
                    <Trash2 aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="subtitulo" style={{ marginTop: 8 }}>{visiveis.length} documento(s) nesta visualização{colecaoAtual ? (filtros.somente_diretos ? " (somente os vinculados diretamente a esta coleção)" : " (incluindo subcoleções; cada documento contado uma vez)") : ""}.</p>
      {gerenciar && <GerenciarEtiquetas etiquetas={etiquetas} aoFechar={() => { setGerenciar(false); void carregar(); }} aoMudar={() => { avisarAgrupadoresAlterados(); void carregar(); }} />}
      {pendentesImportacao && (
        <ImportarDestino arquivos={pendentesImportacao} colecoes={colecoes} etiquetas={etiquetas}
          aoFechar={() => setPendentesImportacao(null)} aoConfirmar={(d) => void importar(pendentesImportacao, d)} />
      )}
      {loteProjeto && (
        <VincularProjetoLote documentos={loteProjeto.docs} acao={loteProjeto.acao} aoFechar={() => setLoteProjeto(null)} aoConcluir={() => void carregar()} />
      )}
      {lote && (
        <ClassificarLote documentos={[...marcados]} colecoes={colecoes} etiquetas={etiquetas} acaoInicial={lote}
          aoFechar={() => setLote(null)} aoConcluir={() => { avisarAgrupadoresAlterados(); void carregar(); }} />
      )}
      </div>
    </div>
  );
}
