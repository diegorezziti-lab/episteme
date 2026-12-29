import { useEffect, useState, type FormEvent } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { AlertTriangle, TextSearch } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { irPara, linkBusca, linkDocumento } from "../rotas";
import { ROTULOS_INDEXACAO, type FiltrosRecuperacao, type RespostaBusca, type ResultadoBusca, type Segmento } from "../tipos";
import { BotaoCopiar, ChipTipoPagina, OpcoesRecuperacao, PreviaTrecho, ResumoRecuperacao, limparFiltros } from "../componentes/Recuperacao";

const CHAVE_FILTROS = "episteme.busca.filtros";
const lerFiltros = (): FiltrosRecuperacao => { try { return JSON.parse(sessionStorage.getItem(CHAVE_FILTROS) ?? "{}"); } catch { return {}; } };

const POR_PAGINA = 50;

export function Trecho({ segmentos }: { segmentos: Segmento[] }) {
  return (
    <span className="trecho">
      {segmentos.map((s, i) => (s.realce ? <mark key={i}>{s.texto}</mark> : <span key={i}>{s.texto}</span>))}
    </span>
  );
}

const ROTULO_MODO: Record<string, string> = {
  exata: "Busca por frase exata: só entram páginas com a sequência exata de palavras",
  palavras: "Busca por palavras: a página precisa conter as palavras, em qualquer ordem",
  misto: "Busca combinada: frase exata e palavras avulsas",
};

const CHAVE_LEITURA = "episteme.busca.formatoLeitura";

/** Trechos ampliados de uma página ("Mais contexto"). UX-017: o formato de leitura une quebras de
 * linha internas só para apresentação; o texto bruto continua disponível e não é validação literal. */
function MaisContexto({ r, q }: { r: ResultadoBusca; q: string }) {
  const [dados, setDados] = useState<{ chave: string; trechos: Segmento[][]; aviso: string | null; origem_texto: string } | null>(null);
  const [aberto, setAberto] = useState(false);
  const [leitura, setLeitura] = useState(() => localStorage.getItem(CHAVE_LEITURA) !== "0");
  const { avisarErro } = useEpisteme();
  const carregar = async (lt: boolean) => {
    try {
      const d = await api.get<{ trechos: Segmento[][]; aviso: string | null; origem_texto: string }>(
        `/api/busca/contexto?documento_id=${encodeURIComponent(r.documento_id)}&pagina=${r.pagina}&q=${encodeURIComponent(q)}&leitura=${lt}`);
      setDados({ ...d, chave: String(lt) });
      return true;
    } catch (e) { avisarErro(e); return false; }
  };
  const alternar = async () => {
    if (!aberto && dados?.chave !== String(leitura) && !(await carregar(leitura))) return;
    setAberto((v) => !v);
  };
  const mudarFormato = async (lt: boolean) => {
    setLeitura(lt); localStorage.setItem(CHAVE_LEITURA, lt ? "1" : "0");
    await carregar(lt);
  };
  return (
    <>
      <button className="link pequeno" aria-expanded={aberto} onClick={() => void alternar()}>{aberto ? "Menos contexto" : "Mais contexto"}</button>
      {aberto && dados && (
        <div className="texto-pagina" style={{ marginTop: 4 }}>
          <div className="grupo-botoes pequeno">
            <label className="caixa"><input type="checkbox" checked={leitura} onChange={(e) => void mudarFormato(e.target.checked)} /> Formato de leitura</label>
            <span className="subtitulo">{leitura ? dados.aviso ?? "" : "Texto bruto do índice, com as quebras de linha originais."}</span>
          </div>
          {dados.trechos.length === 0 ? "Sem trecho disponível." : dados.trechos.map((t, i) => <p key={i} className={leitura ? "texto-leitura" : undefined}>…<Trecho segmentos={t} />…</p>)}
        </div>
      )}
    </>
  );
}

/** INT-005: página física sempre; página editorial só como informada, com a origem. */
function ChipEditorial({ r }: { r: ResultadoBusca }) {
  const e = r.pagina_editorial;
  if (!e) return null;
  if (e.origem === "pesquisador") return <span className="chip sucesso" title="Página editorial confirmada pelo pesquisador">p. {e.inicio} (editorial)</span>;
  if (e.origem === "ambigua") return <span className="chip atencao" title="Página dupla: a página editorial do trecho precisa ser confirmada">pp. {e.inicio}–{e.fim}? (editorial não confirmada)</span>;
  if (e.origem === "sem_numero") return <span className="chip" title="O pesquisador indicou que esta página não tem numeração editorial">sem numeração editorial</span>;
  if (e.origem === "declarada_arquivo") return <span className="chip" title="Rótulo gravado no PDF; não foi conferido como página editorial">rótulo do PDF: {e.inicio} (não conferido)</span>;
  return <span className="chip" title="Paginação editorial ainda não cadastrada para este documento">editorial não identificada</span>;
}

const ROTULO_ORIGEM: Record<string, string> = { lexical: "lexical", semantico: "semântico" };

function LinhaResultado({ r, q, mostrarTitulo }: { r: ResultadoBusca; q: string; mostrarTitulo: boolean }) {
  return (
    <li>
      {mostrarTitulo && <a className="resultado-titulo" href={linkDocumento(r.documento_id, r.pagina, q)} title={r.titulo ?? undefined}>{r.titulo ?? "(sem título)"}</a>}
      <a className="chip" href={linkDocumento(r.documento_id, r.pagina, q)} title="Página física: posição no arquivo PDF">pág. física {r.pagina}</a>
      <ChipEditorial r={r} />
      <ChipTipoPagina t={r.tipo_pagina} />
      {r.origens && <span className="chip" title="Mecanismo(s) que encontraram esta página">encontrada por: {r.origens.map((o) => ROTULO_ORIGEM[o] ?? o).join(" + ")}</span>}
      {r.similaridade != null && <span className="chip" title="Similaridade de cosseno do trecho com a consulta. Indica só a ordem de proximidade segundo o modelo; não é grau de confiança nem relevância científica.">similaridade {r.similaridade.toFixed(3)}</span>}
      {r.continua_na_pagina != null && <span className="chip" title="O trecho começa nesta página e termina na seguinte">continua na pág. {r.continua_na_pagina}</span>}
      {r.ocorrencias != null && <span className="chip" title={`Contagem por termo: cada palavra (ou frase entre aspas) encontrada conta uma ocorrência; não é o número de vezes que a consulta inteira aparece.${r.por_termo ? " " + r.por_termo.map((t) => `${t.texto}: ${t.ocorrencias}`).join(" · ") : ""}`}>{r.ocorrencias} ocorrência(s) dos termos</span>}
      {r.sequencia_exata != null && r.sequencia_exata > 0 && <span className="chip acento" title="Além das palavras, a página contém a sequência exata digitada">contém a sequência exata</span>}
      {r.origem_texto === "ocr" && <span className="chip atencao" title="Texto reconhecido por OCR: pode conter erros. Confira citações no original.">texto de OCR</span>}
      {r.somente_variante && <span className="chip atencao" title="A página foi encontrada por uma forma alternativa de hifenização registrada no índice (ex.: palavra unida ou separada no fim da linha). Confira no original.">encontrada por forma alternativa</span>}
      <PreviaTrecho segs={r.trecho}><Trecho segmentos={r.trecho} /></PreviaTrecho>
      <div className="grupo-botoes pequeno"><MaisContexto r={r} q={q} /><BotaoCopiar segs={r.trecho} /></div>
    </li>
  );
}

const ROTULO_MECANISMO: Record<string, string> = {
  lexical: "Lexical (palavras escritas)",
  semantico: "Semântica (modelo local)",
  hibrido: "Híbrida (lexical + semântica)",
};

export function Busca({ q, escopo: escopoRota, docs, agrupar = false, ordem = "relevancia", grupos = "relevancia", mecanismo = "lexical", k }: { q: string; escopo?: string; docs?: string[]; agrupar?: boolean; ordem?: string; grupos?: string; mecanismo?: string; k?: number }) {
  const { avisarErro, projetos, projetoAtivoId } = useEpisteme();
  const [mec, setMec] = useState(mecanismo);
  const [kTexto, setKTexto] = useState(k ? String(k) : "");
  const [semantica, setSemantica] = useState<{ disponivel: boolean; motivo: string | null } | null>(null);
  useEffect(() => { api.get<{ disponivel: boolean; motivo: string | null }>("/api/semantica").then(setSemantica).catch(() => setSemantica(null)); }, []);
  useEffect(() => { setMec(mecanismo); setKTexto(k ? String(k) : ""); }, [mecanismo, k]);
  const [consulta, setConsulta] = useState(q);
  const [filtrosEd, setFiltrosEd] = useState<FiltrosRecuperacao>(lerFiltros);
  const [filtros, setFiltros] = useState<FiltrosRecuperacao>(() => limparFiltros(lerFiltros(), mecanismo));
  const escopoInicial = docs?.length ? "documentos" : escopoRota ?? (projetoAtivoId ? "projeto" : "biblioteca");
  const [escopo, setEscopo] = useState(escopoInicial);
  const [resp, setResp] = useState<RespostaBusca | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [deslocamento, setDeslocamento] = useState(0);
  const [carregando, setCarregando] = useState(false);
  const projetoAtivo = projetos.find((p) => p.id === projetoAtivoId);
  // UX-016: grupos recolhidos ficam guardados para a mesma busca (ao voltar de um documento)
  const chaveRecolhidos = `episteme.busca.recolhidos:${q}`;
  const [recolhidos, setRecolhidos] = useState<Set<string>>(() => { try { return new Set(JSON.parse(sessionStorage.getItem(chaveRecolhidos) ?? "[]")); } catch { return new Set(); } });
  const salvarRecolhidos = (n: Set<string>) => { setRecolhidos(n); sessionStorage.setItem(chaveRecolhidos, JSON.stringify([...n])); };

  useEffect(() => { setConsulta(q); setEscopo(escopoInicial); setDeslocamento(0); }, [q, escopoRota, docs?.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!q.trim()) { setResp(null); return; }
    if (escopo === "projeto" && !projetoAtivoId) { setEscopo("biblioteca"); return; }
    let vivo = true;
    setCarregando(true);
    setErro(null);
    api.post<RespostaBusca>("/api/busca", {
      consulta: q, escopo, projeto_id: escopo === "projeto" ? projetoAtivoId : null,
      documentos: escopo === "documentos" ? docs : null, deslocamento, limite: POR_PAGINA, agrupar, ordem, ordenar_grupos: grupos,
      mecanismo, k: mecanismo !== "lexical" && k ? k : null, ...limparFiltros(filtros, mecanismo),
    }).then(
      (r) => { if (vivo) setResp(r); },
      (e) => { if (vivo) { setResp(null); setErro((e as Error).message); } },
    ).finally(() => { if (vivo) setCarregando(false); });
    return () => { vivo = false; };
  }, [q, escopo, projetoAtivoId, docs?.join(","), deslocamento, agrupar, ordem, grupos, mecanismo, k, JSON.stringify(filtros), avisarErro]); // eslint-disable-line react-hooks/exhaustive-deps

  // Opções de exibição ficam no endereço (preservadas ao voltar de um documento)
  const mudarExibicao = (o: { agrupar?: boolean; ordem?: string; grupos?: string }) => {
    setDeslocamento(0);
    irPara(linkBusca(q, escopo, escopo === "documentos" ? docs : undefined, { agrupar, ordem, grupos, mecanismo, k, ...o }).slice(1));
  };

  const kNum = kTexto ? Math.min(2000, Math.max(1, Number(kTexto))) : undefined;
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    const f = limparFiltros(filtrosEd, mec);
    sessionStorage.setItem(CHAVE_FILTROS, JSON.stringify(f));
    setFiltros(f);
    setDeslocamento(0);
    if (consulta.trim()) irPara(linkBusca(consulta.trim(), escopo, escopo === "documentos" ? docs : undefined, { agrupar, ordem, grupos, mecanismo: mec, k: kNum }).slice(1));
  };
  const semanticaPedida = mec !== "lexical";

  const cob = resp?.cobertura;
  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Busca no conteúdo</h1>
          <div className="subtitulo">
            Pesquisa no texto extraído dos PDFs (não filtra a lista de documentos: para isso, use o filtro da Biblioteca). A busca lexical, padrão, encontra as palavras escritas, ignorando acentos e maiúsculas; use aspas para a frase exata. As buscas semântica e híbrida são opcionais e dependem do modelo local.
          </div>
        </div>
      </div>
      <form className="barra-busca" onSubmit={enviar}>
        <div className="barra-busca-consulta">
          <label htmlFor="consulta-busca" className="visualmente-oculto">Termos da busca</label>
          <input id="consulta-busca" type="search" value={consulta} onChange={(e) => setConsulta(e.target.value)} title={consulta || undefined}
            placeholder={semanticaPedida ? "Ex.: estratégias de enfrentamento do estresse policial" : 'Ex.: "saúde mental" policial NÃO bombeiro'} />
          <button type="submit" className="botao primario"><TextSearch aria-hidden /> Buscar</button>
        </div>
        <div className="barra-busca-opcoes">
          <label className="opcao-barra"><span>Onde</span>
            <select id="escopo-busca" className="entrada" aria-label="Onde buscar" value={escopo} title={escopo === "projeto" && projetoAtivo ? `Projeto ativo: ${projetoAtivo.titulo}` : undefined}
              onChange={(e) => { setEscopo(e.target.value); setDeslocamento(0); }}>
              <option value="biblioteca">Biblioteca inteira</option>
              <option value="projeto" disabled={!projetoAtivoId}>Projeto ativo{projetoAtivo ? ` (${projetoAtivo.nome_curto ?? projetoAtivo.titulo})` : ""}</option>
              {docs?.length ? <option value="documentos">{docs.length} documento(s) selecionado(s)</option> : null}
            </select>
          </label>
          <label className="opcao-barra"><span>Modalidade</span>
            <select id="mecanismo-busca" className="entrada" aria-label="Modalidade de busca" value={mec} onChange={(e) => setMec(e.target.value)} title="Trocar a modalidade não executa a busca: clique em Buscar ou tecle Enter.">
              {Object.entries(ROTULO_MECANISMO).map(([v, r]) => (
                <option key={v} value={v}>{r}{v !== "lexical" && semantica && !semantica.disponivel ? " (indisponível)" : ""}</option>
              ))}
            </select>
          </label>
          {semanticaPedida && (
            <label className="opcao-barra"><span>k (trechos candidatos)</span>
              <input id="k-busca" className="entrada numero-curto" inputMode="numeric" placeholder="200" aria-label="Trechos semânticos recuperados"
                title="Limite de trechos candidatos que a parte semântica recupera (1 a 2000) ANTES de agrupar por página. Não é a constante interna da fusão RRF (60). Padrão: 200."
                value={kTexto} onChange={(e) => setKTexto(e.target.value.replace(/\D/g, "").slice(0, 4))} />
            </label>
          )}
          {mec !== mecanismo && q && <span className="subtitulo" role="status">Modalidade alterada: clique em Buscar para aplicar.</span>}
          {mec === mecanismo && q && JSON.stringify(limparFiltros(filtrosEd, mec)) !== JSON.stringify(limparFiltros(filtros, mecanismo)) && <span className="subtitulo" role="status">Opções alteradas: clique em Buscar para aplicar.</span>}
        </div>
        <OpcoesRecuperacao f={filtrosEd} aoMudar={setFiltrosEd} mecanismo={mec} />
      </form>
      {semanticaPedida && semantica && !semantica.disponivel && (
        <div className="aviso atencao" role="note">Busca semântica indisponível ({semantica.motivo}). A busca lexical continua disponível. Veja Configurações → Desempenho e busca semântica.</div>
      )}
      {semanticaPedida && (
        <p className="subtitulo" role="note">
          A busca semântica devolve os trechos mais próximos da consulta segundo o modelo local, inclusive trechos pouco relevantes. Similaridade indica só a ordem de proximidade: não representa confiabilidade científica. Na híbrida, a expressão também é usada na busca lexical.
        </p>
      )}
      <details className="ajuda-sintaxe">
        <summary>Como escrever a busca</summary>
        <ul>
          <li><code>saúde mental</code>: páginas com as duas palavras, em qualquer ordem.</li>
          <li><code>"saúde mental"</code>: a frase exata, nessa ordem, mesmo que quebre de uma linha para outra.</li>
          <li><code>estresse OU ansiedade</code>: qualquer uma das palavras.</li>
          <li><code>policial NÃO bombeiro</code> ou <code>policial -bombeiro</code>: exclui páginas com a segunda palavra.</li>
          <li><code>psicol*</code>: palavras que começam com “psicol”.</li>
          <li><code>bem-estar</code>: palavras com hífen são buscadas como a sequência “bem estar”.</li>
        </ul>
      </details>

      {erro && <div className="aviso erro" role="alert">{erro}</div>}

      {cob && cob.nao_indexados.length > 0 && (
        <div className="aviso atencao" role="status">
          <AlertTriangle aria-hidden size={15} /> <strong>{cob.nao_indexados.length} de {cob.documentos_no_escopo} documento(s) ainda não estão pesquisáveis</strong>
          {" "}e não entram nos resultados. A ausência de resultados nesses documentos não significa que o termo não exista neles.
          <ul className="lista-compacta">
            {cob.nao_indexados.slice(0, 8).map((d) => (
              <li key={d.documento_id}>
                <a href={linkDocumento(d.documento_id)}>{d.titulo ?? d.documento_id}</a> — {ROTULOS_INDEXACAO[d.estado] ?? d.estado}
                {d.total_paginas ? ` (${d.paginas_processadas}/${d.total_paginas} páginas)` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}
      {cob && cob.paginas_sem_texto > 0 && (
        <p className="subtitulo">
          {cob.paginas_sem_texto} página(s) do escopo não têm camada de texto (por exemplo, páginas digitalizadas) e não podem ser pesquisadas nesta versão.
        </p>
      )}

      {carregando && <p className="subtitulo">Buscando…</p>}
      {resp && (
        <div style={carregando ? { opacity: 0.6 } : undefined}>
          {resp.total > 0 && ROTULO_MODO[resp.modo] && <p className="subtitulo">{ROTULO_MODO[resp.modo]}.</p>}
          {resp.mecanismo && (
            <div className="aviso" role="status">
              <strong>{ROTULO_MECANISMO[resp.mecanismo]}</strong>: {resp.limite_operacional}.
              {resp.parametros?.modelo && <> Modelo {resp.parametros.modelo} (revisão {resp.parametros.revisao_modelo?.slice(0, 10)}), k = {resp.parametros.k}{resp.parametros.fusao ? `, fusão ${resp.parametros.fusao.metodo} (k = ${resp.parametros.fusao.k})` : ""}.</>}
              {resp.cobertura_semantica && <> Cobertura semântica: {resp.cobertura_semantica.documentos_indexados} de {resp.cobertura_semantica.documentos_no_escopo} documento(s) do escopo indexados{resp.cobertura_semantica.documentos_indexados < resp.cobertura_semantica.documentos_no_escopo ? " (os demais não entram na parte semântica)" : ""}{resp.cobertura_semantica.trechos_divergentes_ignorados ? `; ${resp.cobertura_semantica.trechos_divergentes_ignorados} trecho(s) ignorado(s) porque o texto da página mudou depois da indexação` : ""}.</>}
              {" "}Esta busca rápida não fica registrada; para registro histórico, use uma estratégia na Investigação.
            </div>
          )}
          <ResumoRecuperacao filtragem={resp.filtragem} funcionais={resp.palavras_funcionais} aviso_operadores={resp.aviso_operadores} diagnostico={resp.diagnostico} mecanismo={resp.mecanismo} />
          <div className="totais-busca" aria-live="polite">
            {resp.total === 0 ? <span>Nenhuma página encontrada.</span> : (
              <>
                <span><strong>{resp.total_documentos}</strong> documento(s)</span>
                <span><strong>{resp.total_paginas}</strong> página(s)</span>
                {resp.total_ocorrencias != null && <span title="Soma das ocorrências de cada termo, contadas separadamente (não é o número de vezes que a consulta inteira aparece)."><strong>{resp.total_ocorrencias}</strong> ocorrência(s) dos termos{resp.contagem_parcial ? " (contagem parcial)" : ""}</span>}
              </>
            )}
          </div>
          {resp.total > 0 && (
            <div className="grupo-botoes" style={{ marginBottom: 8 }}>
              <label className="caixa"><input type="checkbox" checked={agrupar} onChange={(e) => mudarExibicao({ agrupar: e.target.checked })} /> Agrupar por documento</label>
              {!agrupar ? (
                <label className="caixa" htmlFor="ordem-busca">Ordenar
                  <select id="ordem-busca" className="entrada" style={{ width: "auto" }} value={ordem} onChange={(e) => mudarExibicao({ ordem: e.target.value })}>
                    <option value="relevancia">{resp.mecanismo === "semantico" ? "por proximidade (modelo)" : resp.mecanismo === "hibrido" ? "pela fusão (RRF)" : "por relevância"}</option>
                    <option value="pagina">por documento e página</option>
                  </select>
                </label>
              ) : <span className="subtitulo">Ordem: documentos conforme o seletor ao lado; páginas em ordem crescente dentro de cada documento.</span>}
              {agrupar && resp.grupos && (
                <>
                  <label className="caixa" htmlFor="ordem-grupos">Documentos
                    <select id="ordem-grupos" className="entrada" style={{ width: "auto" }} value={grupos} onChange={(e) => mudarExibicao({ grupos: e.target.value })}>
                      <option value="relevancia">por relevância</option>
                      <option value="titulo">por título</option>
                      <option value="ano">por ano</option>
                      {!resp.mecanismo && <option value="ocorrencias">por nº de ocorrências</option>}
                    </select>
                  </label>
                  <button className="botao discreto" onClick={() => salvarRecolhidos(new Set())}>Expandir todos</button>
                  <button className="botao discreto" onClick={() => salvarRecolhidos(new Set(resp.grupos!.map((g) => g.documento_id)))}>Recolher todos</button>
                </>
              )}
            </div>
          )}
          {agrupar && resp.grupos ? (
            <>
              {resp.grupos.map((g) => (
                <section key={g.documento_id} className="grupo-busca">
                  <header>
                    <button className="botao-icone" aria-expanded={!recolhidos.has(g.documento_id)} aria-label={recolhidos.has(g.documento_id) ? "Expandir" : "Recolher"}
                      onClick={() => { const n = new Set(recolhidos); if (n.has(g.documento_id)) n.delete(g.documento_id); else n.add(g.documento_id); salvarRecolhidos(n); }}>
                      {recolhidos.has(g.documento_id) ? <ChevronRight aria-hidden size={15} /> : <ChevronDown aria-hidden size={15} />}
                    </button>
                    <a className="resultado-titulo" href={linkDocumento(g.documento_id, g.paginas[0]?.pagina, resp.consulta)} title={g.titulo ?? undefined}>{g.titulo ?? "(sem título)"}</a>
                    <span className="subtitulo">{g.paginas_encontradas} página(s){g.ocorrencias != null ? ` · ${g.ocorrencias} ocorrência(s)` : ""}</span>
                  </header>
                  {!recolhidos.has(g.documento_id) && (
                    <>
                      <ol className="resultados-busca">
                        {g.paginas.map((r) => <LinhaResultado key={r.pagina} r={r} q={resp.consulta} mostrarTitulo={false} />)}
                      </ol>
                      {g.paginas_encontradas > g.paginas.length && <p className="subtitulo">Mostrando as primeiras {g.paginas.length} páginas; abra o documento para ver todas.</p>}
                    </>
                  )}
                </section>
              ))}
              {resp.total_documentos > POR_PAGINA && (
                <div className="grupo-botoes">
                  <button className="botao" disabled={deslocamento === 0} onClick={() => setDeslocamento(Math.max(0, deslocamento - POR_PAGINA))}>Anteriores</button>
                  <button className="botao" disabled={deslocamento + POR_PAGINA >= resp.total_documentos} onClick={() => setDeslocamento(deslocamento + POR_PAGINA)}>Próximos</button>
                </div>
              )}
            </>
          ) : (
            <>
              {resp.total > POR_PAGINA && <p className="subtitulo">Mostrando páginas {deslocamento + 1}–{Math.min(deslocamento + POR_PAGINA, resp.total)}.</p>}
              <ol className="resultados-busca">
                {resp.resultados.map((r) => <LinhaResultado key={`${r.documento_id}-${r.pagina}`} r={r} q={resp.consulta} mostrarTitulo />)}
              </ol>
              {resp.total > POR_PAGINA && (
                <div className="grupo-botoes">
                  <button className="botao" disabled={deslocamento === 0} onClick={() => setDeslocamento(Math.max(0, deslocamento - POR_PAGINA))}>Anteriores</button>
                  <button className="botao" disabled={deslocamento + POR_PAGINA >= resp.total} onClick={() => setDeslocamento(deslocamento + POR_PAGINA)}>Próximos</button>
                </div>
              )}
            </>
          )}
        </div>
      )}
      {!q.trim() && (
        <div className="estado-vazio"><TextSearch aria-hidden /><p>Digite termos acima para buscar no texto dos documentos.</p></div>
      )}
    </>
  );
}
