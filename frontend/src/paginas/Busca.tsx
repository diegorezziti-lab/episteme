import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, TextSearch } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { irPara, linkBusca, linkDocumento } from "../rotas";
import { ROTULOS_INDEXACAO, type RespostaBusca, type Segmento } from "../tipos";

const POR_PAGINA = 50;

export function Trecho({ segmentos }: { segmentos: Segmento[] }) {
  return (
    <span className="trecho">
      {segmentos.map((s, i) => (s.realce ? <mark key={i}>{s.texto}</mark> : <span key={i}>{s.texto}</span>))}
    </span>
  );
}

export function Busca({ q, escopo: escopoRota, docs }: { q: string; escopo?: string; docs?: string[] }) {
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
      documentos: escopo === "documentos" ? docs : null, deslocamento, limite: POR_PAGINA,
    }).then(
      (r) => { if (vivo) setResp(r); },
      (e) => { if (vivo) { setResp(null); setErro((e as Error).message); } },
    ).finally(() => { if (vivo) setCarregando(false); });
    return () => { vivo = false; };
  }, [q, escopo, projetoAtivoId, docs?.join(","), deslocamento, avisarErro]); // eslint-disable-line react-hooks/exhaustive-deps

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    if (consulta.trim()) irPara(linkBusca(consulta.trim(), escopo, escopo === "documentos" ? docs : undefined).slice(1));
  };

  const cob = resp?.cobertura;
  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Busca no texto</h1>
          <div className="subtitulo">
            Pesquisa por palavras no texto extraído dos PDFs. Não é busca semântica: encontra as palavras escritas, ignorando acentos e maiúsculas.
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
          <li><code>"saúde mental"</code>: a frase exata.</li>
          <li><code>estresse OU ansiedade</code>: qualquer uma das palavras.</li>
          <li><code>policial NÃO bombeiro</code> ou <code>policial -bombeiro</code>: exclui páginas com a segunda palavra.</li>
          <li><code>psicol*</code>: palavras que começam com “psicol”.</li>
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
      {resp && !carregando && (
        <>
          <p className="subtitulo" aria-live="polite">
            {resp.total === 0 ? "Nenhuma página encontrada." : `${resp.total} página(s) encontrada(s).`}
            {resp.total > POR_PAGINA ? ` Mostrando ${deslocamento + 1}–${Math.min(deslocamento + POR_PAGINA, resp.total)}.` : ""}
          </p>
          <ol className="resultados-busca">
            {resp.resultados.map((r) => (
              <li key={`${r.documento_id}-${r.pagina}`}>
                <a className="resultado-titulo" href={linkDocumento(r.documento_id, r.pagina, resp.consulta)}>
                  {r.titulo ?? "(sem título)"}
                </a>
                <span className="chip">pág. {r.pagina}{r.rotulo && r.rotulo !== String(r.pagina) ? ` (impressa: ${r.rotulo})` : ""}</span>
                {r.origem_texto !== "camada_texto" && <span className="chip">texto de OCR</span>}
                <div><Trecho segmentos={r.trecho} /></div>
              </li>
            ))}
          </ol>
          {resp.total > POR_PAGINA && (
            <div className="grupo-botoes">
              <button className="botao" disabled={deslocamento === 0} onClick={() => setDeslocamento(Math.max(0, deslocamento - POR_PAGINA))}>Anteriores</button>
              <button className="botao" disabled={deslocamento + POR_PAGINA >= resp.total} onClick={() => setDeslocamento(deslocamento + POR_PAGINA)}>Próximos</button>
            </div>
          )}
        </>
      )}
      {!q.trim() && (
        <div className="estado-vazio"><TextSearch aria-hidden /><p>Digite termos acima para buscar no texto dos documentos.</p></div>
      )}
    </>
  );
}
