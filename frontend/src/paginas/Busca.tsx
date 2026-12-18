import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, TextSearch } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { irPara, linkBusca, linkDocumento } from "../rotas";
import { ROTULOS_INDEXACAO, type RespostaBusca, type ResultadoBusca, type Segmento } from "../tipos";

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

/** Trechos ampliados de uma página ("Mais contexto"), lidos do texto normalizado do índice. */
function MaisContexto({ r, q }: { r: ResultadoBusca; q: string }) {
  const [trechos, setTrechos] = useState<Segmento[][] | null>(null);
  const [aberto, setAberto] = useState(false);
  const { avisarErro } = useEpisteme();
  const alternar = async () => {
    if (!aberto && trechos === null) {
      try {
        const d = await api.get<{ trechos: Segmento[][] }>(`/api/busca/contexto?documento_id=${encodeURIComponent(r.documento_id)}&pagina=${r.pagina}&q=${encodeURIComponent(q)}`);
        setTrechos(d.trechos);
      } catch (e) { avisarErro(e); return; }
    }
    setAberto((v) => !v);
  };
  return (
    <>
      <button className="link pequeno" aria-expanded={aberto} onClick={() => void alternar()}>{aberto ? "Menos contexto" : "Mais contexto"}</button>
      {aberto && trechos && (
        <div className="texto-pagina" style={{ marginTop: 4 }}>
          {trechos.length === 0 ? "Sem trecho disponível." : trechos.map((t, i) => <p key={i}>…<Trecho segmentos={t} />…</p>)}
        </div>
      )}
    </>
  );
}

function LinhaResultado({ r, q, mostrarTitulo }: { r: ResultadoBusca; q: string; mostrarTitulo: boolean }) {
  return (
    <li>
      {mostrarTitulo && <a className="resultado-titulo" href={linkDocumento(r.documento_id, r.pagina, q)}>{r.titulo ?? "(sem título)"}</a>}
      <a className="chip" href={linkDocumento(r.documento_id, r.pagina, q)}>pág. {r.pagina}{r.rotulo && r.rotulo !== String(r.pagina) ? ` (rótulo no arquivo: ${r.rotulo})` : ""}</a>
      {r.ocorrencias != null && <span className="chip">{r.ocorrencias} ocorrência(s)</span>}
      {r.sequencia_exata != null && r.sequencia_exata > 0 && <span className="chip acento" title="Além das palavras, a página contém a sequência exata digitada">contém a sequência exata</span>}
      {r.origem_texto !== "camada_texto" && <span className="chip">texto de OCR</span>}
      <div><Trecho segmentos={r.trecho} /></div>
      <MaisContexto r={r} q={q} />
    </li>
  );
}

export function Busca({ q, escopo: escopoRota, docs, agrupar = false, ordem = "relevancia" }: { q: string; escopo?: string; docs?: string[]; agrupar?: boolean; ordem?: string }) {
  const { avisarErro, projetos, projetoAtivoId } = useEpisteme();
  const [consulta, setConsulta] = useState(q);
  const escopoInicial = docs?.length ? "documentos" : escopoRota ?? (projetoAtivoId ? "projeto" : "biblioteca");
  const [escopo, setEscopo] = useState(escopoInicial);
  const [resp, setResp] = useState<RespostaBusca | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [deslocamento, setDeslocamento] = useState(0);
  const [carregando, setCarregando] = useState(false);
  const projetoAtivo = projetos.find((p) => p.id === projetoAtivoId);

  useEffect(() => { setConsulta(q); setEscopo(escopoInicial); setDeslocamento(0); }, [q, escopoRota, docs?.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!q.trim()) { setResp(null); return; }
    if (escopo === "projeto" && !projetoAtivoId) { setEscopo("biblioteca"); return; }
    let vivo = true;
    setCarregando(true);
    setErro(null);
    api.post<RespostaBusca>("/api/busca", {
      consulta: q, escopo, projeto_id: escopo === "projeto" ? projetoAtivoId : null,
      documentos: escopo === "documentos" ? docs : null, deslocamento, limite: POR_PAGINA, agrupar, ordem,
    }).then(
      (r) => { if (vivo) setResp(r); },
      (e) => { if (vivo) { setResp(null); setErro((e as Error).message); } },
    ).finally(() => { if (vivo) setCarregando(false); });
    return () => { vivo = false; };
  }, [q, escopo, projetoAtivoId, docs?.join(","), deslocamento, agrupar, ordem, avisarErro]); // eslint-disable-line react-hooks/exhaustive-deps

  // Opções de exibição ficam no endereço (preservadas ao voltar de um documento)
  const mudarExibicao = (o: { agrupar?: boolean; ordem?: string }) => {
    setDeslocamento(0);
    irPara(linkBusca(q, escopo, escopo === "documentos" ? docs : undefined, { agrupar, ordem, ...o }).slice(1));
  };

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    if (consulta.trim()) irPara(linkBusca(consulta.trim(), escopo, escopo === "documentos" ? docs : undefined, { agrupar, ordem }).slice(1));
  };

  const cob = resp?.cobertura;
  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Busca no texto</h1>
          <div className="subtitulo">
            Pesquisa no texto extraído dos PDFs. Não é busca semântica: encontra as palavras escritas, ignorando acentos e maiúsculas. Use aspas para a frase exata.
          </div>
        </div>
      </div>
      <form className="barra-busca" onSubmit={enviar}>
        <label htmlFor="consulta-busca" className="visualmente-oculto">Termos da busca</label>
        <input id="consulta-busca" type="search" value={consulta} onChange={(e) => setConsulta(e.target.value)} placeholder='Ex.: "saúde mental" policial NÃO bombeiro' />
        <label htmlFor="escopo-busca" className="visualmente-oculto">Onde buscar</label>
        <select id="escopo-busca" className="entrada" value={escopo} onChange={(e) => { setEscopo(e.target.value); setDeslocamento(0); }}>
          <option value="biblioteca">Biblioteca inteira</option>
          <option value="projeto" disabled={!projetoAtivoId}>Projeto ativo{projetoAtivo ? ` (${projetoAtivo.nome_curto ?? projetoAtivo.titulo})` : ""}</option>
          {docs?.length ? <option value="documentos">{docs.length} documento(s) selecionado(s)</option> : null}
        </select>
        <button type="submit" className="botao primario"><TextSearch aria-hidden /> Buscar</button>
      </form>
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
          <div className="totais-busca" aria-live="polite">
            {resp.total === 0 ? <span>Nenhuma página encontrada.</span> : (
              <>
                <span><strong>{resp.total_documentos}</strong> documento(s)</span>
                <span><strong>{resp.total_paginas}</strong> página(s)</span>
                <span><strong>{resp.total_ocorrencias}</strong> ocorrência(s){resp.contagem_parcial ? " (contagem parcial)" : ""}</span>
              </>
            )}
          </div>
          {resp.total > 0 && (
            <div className="grupo-botoes" style={{ marginBottom: 8 }}>
              <label className="caixa"><input type="checkbox" checked={agrupar} onChange={(e) => mudarExibicao({ agrupar: e.target.checked })} /> Agrupar por documento</label>
              <label className="caixa" htmlFor="ordem-busca">Ordenar
                <select id="ordem-busca" className="entrada" style={{ width: "auto" }} value={ordem} onChange={(e) => mudarExibicao({ ordem: e.target.value })} disabled={agrupar}>
                  <option value="relevancia">por relevância</option>
                  <option value="pagina">por documento e página</option>
                </select>
              </label>
              {agrupar && <span className="subtitulo">Documentos por relevância; páginas em ordem dentro de cada documento.</span>}
            </div>
          )}
          {agrupar && resp.grupos ? (
            <>
              {resp.grupos.map((g) => (
                <section key={g.documento_id} className="grupo-busca">
                  <header>
                    <a className="resultado-titulo" href={linkDocumento(g.documento_id, g.paginas[0]?.pagina, resp.consulta)}>{g.titulo ?? "(sem título)"}</a>
                    <span className="subtitulo">{g.paginas_encontradas} página(s) · {g.ocorrencias} ocorrência(s)</span>
                  </header>
                  <ol className="resultados-busca">
                    {g.paginas.map((r) => <LinhaResultado key={r.pagina} r={r} q={resp.consulta} mostrarTitulo={false} />)}
                  </ol>
                  {g.paginas_encontradas > g.paginas.length && <p className="subtitulo">Mostrando as primeiras {g.paginas.length} páginas; abra o documento para ver todas.</p>}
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
